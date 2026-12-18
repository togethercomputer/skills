# GPU Cluster Capacity

Answers "where can this cluster run right now, or in a given window?" before a create or resize,
and keeps polling until the answer is yes when asked. Every check is read-only and free.

## Contents

- [How the API works](#how-the-api-works)
- [Prerequisites](#prerequisites)
- [Workflow](#workflow)
- [Commands](#commands)
- [What counts as a fit](#what-counts-as-a-fit)
- [Polling over longer horizons](#polling-over-longer-horizons)
- [Reporting](#reporting)
- [Gotchas](#gotchas)

## How the API works

- `GET /v1/compute/regions` returns each region's `name` and `supported_instance_types` (the
  SKUs). It lists what a region supports, not what is free.
- `GET /v1/compute/clusters/capacity/check`
  ([reference](https://docs.together.ai/reference/clusters-check-capacity)) returns **one aggregate
  object per call** for `project_id` (required) plus optional `region`, `instance_type`,
  `num_gpus`, `shared_volume_size_gib`, `capacity_pool_id`, `provision_at` and either
  `decommission_at` or `duration_days`, and `instance_cluster_id` (for a resize).
- Omitting `region` or `instance_type` returns one blended answer that does not say *where*. A
  per-region, per-SKU view needs one call per pair from the regions list, which is what
  `scripts/gpu-clusters/check_capacity.py` does.
- There is no SDK method or `tg` command for it (checked on SDK 3.7.0); call the REST API.

| Field | Read it as |
|---|---|
| `has_capacity`, `gpu_capacity` | On-demand: does it fit, and the largest single cluster possible |
| `shared_storage_capacity` | Largest shared volume, in GiB |
| `has_capacity_pool_capacity`, `capacity_pool_ids`, `capacity_pool_gpu_capacity` | Fits in one of the organization's **reserved** capacity pools |
| `preemptible_eligible`, `preemptible_gpu_capacity` | Preemptible GPUs a cluster could **add on top** of its other GPUs |

Keep these three buckets separate when reporting. On-demand, reserved pool, and preemptible are
different commercial answers, and blending them overstates availability.

## Prerequisites

- `TOGETHER_API_KEY` must be a **project** API key (whoami `type` is `project_api_key`). The
  script rejects org keys; tell the user to create a key under the project's API keys settings.
- The project ID comes from `GET /v3/whoami`, or set `TOGETHER_PROJECT_ID` or `--project-id` to
  skip that call. `regions` needs neither.
- The shell must reach `api.together.ai`. Sandboxed sessions often cannot. If the first call fails
  with a network error, do not retry with other tools: ask the user to run the script and paste
  the JSON.

## Workflow

1. **Pin down the spec:** SKU(s), region(s), GPU count, storage, time window, and whether reserved
   pools or preemptible GPUs count. Default the rest (all regions, all SKUs, now, open-ended,
   1024 GiB of storage; see [Gotchas](#gotchas)).
   Ask only when the GPU count is ambiguous and decides the answer.
2. **Normalize names against the regions list.** Users say "H100s" or "us-central"; the API wants
   exact strings such as `H100_SXM` and `us-central-8`. Run `regions` first when unsure. The
   script warns on unknown names and lists the valid ones.
3. **Run `sweep`** (one reading) or **`watch`** (poll until it fits).
4. **Report** as described under [Reporting](#reporting).

## Commands

Run from the skill directory.

```bash
# What regions and SKUs exist
python3 scripts/gpu-clusters/check_capacity.py regions

# Full matrix: largest on-demand cluster per SKU x region, with room for a 1 TiB volume
python3 scripts/gpu-clusters/check_capacity.py sweep --storage-gib 1024 --format table

# Does 64x H100 with 10 TiB of storage fit anywhere for 14 days from Jan 5?
python3 scripts/gpu-clusters/check_capacity.py sweep --sku H100_SXM --num-gpus 64 --storage-gib 10240 \
  --provision-at 2027-01-05T00:00:00Z --duration-days 14 --format json

# Count reserved pools and preemptible GPUs as acceptable
python3 scripts/gpu-clusters/check_capacity.py sweep --sku B200_SXM --num-gpus 32 --include-pools --include-preemptible

# Resize check for an existing cluster
python3 scripts/gpu-clusters/check_capacity.py sweep --cluster-id <CLUSTER_ID> --num-gpus 16 \
  --region us-central-8 --sku H100_SXM

# Poll every 5 minutes for up to 2 hours; exits 0 the moment something fits, 2 on timeout
python3 scripts/gpu-clusters/check_capacity.py watch --sku B300_SXM --num-gpus 64 --interval 300 --max-duration 7200
```

- `--region` and `--sku` are repeatable or comma-separated.
- `--format table|json|csv`; `--out FILE` also writes the results (JSON for table and json, CSV
  for csv), useful for a snapshot or for diffing runs.
- `--workers` defaults to 4. Keep it low: a full sweep is regions × SKUs calls, and there is no
  published rate limit.
- Exit codes: 0 ok or target met, 1 auth or usage error, 2 `watch` timed out, 3 every check
  errored.

## What counts as a fit

A row fits when `has_capacity` is true and `gpu_capacity >= num_gpus` (at least 1 if no count is
given). `--include-pools` also accepts a fit inside a reserved pool. `--include-preemptible`
accepts on-demand (or pool) GPUs **plus** preemptible add-on GPUs reaching the target; when that is
the only way it fits, say so, because part of the cluster can be reclaimed. The JSON `fits` array
lists the qualifying `SKU@region` pairs.

## Polling over longer horizons

`watch` is for minutes to a couple of hours in a live session. For "tell me when B200s open up"
over hours or days, a background process will not survive the session ending. Set up a scheduled
task that runs one `sweep` with the same spec on a cadence (hourly is usually enough) and reports
only when `fits` is non-empty or has changed since the last run. Keep the interval at 5 minutes or
more either way: capacity does not move faster, and tight loops only burn API calls.

## Reporting

Report in this order: the direct answer (fits or not, and where), a compact table of the relevant
cells, then alternatives (other regions for the same SKU, other SKUs in the same region, pools or
preemptible if not already counted, or a shorter window). Always include the check timestamp.

Illustrative numbers and region names; always use what the API returns:

> **64x H100_SXM fits in us-central-8 and us-east-2** (checked 2026-12-17T19:20Z, on-demand only).
>
> | SKU | Region | Fits | On-demand GPUs | Storage GiB | Preempt GPUs |
> |---|---|---|---|---|---|
> | H100_SXM | us-central-8 | yes | 128 | 51200 | 64 |
> | H100_SXM | us-east-2 | yes | 72 | 20480 | - |
> | H100_SXM | eu-west-1 | no | 16 | 8192 | - |
>
> Not a reservation: capacity can move before you create the cluster.

Show only the rows relevant to the question; offer the full matrix (or a CSV via `--out`) rather
than dumping it.

## Gotchas

- A capacity reading is not a reservation. A create can still return `409 Out of stock`.
- **Pass `--storage-gib` with the planned volume size** (1 TiB is 1024). Every cluster needs a
  shared volume, and without a size a region can report a GPU fit while it has no room for a new
  volume: on 2026-12-18 a B200 region reported 704 GPUs with 0 GiB storage and dropped to 0 GPUs
  once 1024 GiB was requested. The table marks such rows. Skip it only when attaching an existing
  volume, or for a resize (`--cluster-id`).
- SKU names carry a suffix: `H100_SXM`, `B200_SXM`, not `H100` or `B200`. A bare name matches
  nothing, and the script exits 1 listing the valid names.
- `decommission_at` and `duration_days` are mutually exclusive; neither means open-ended.
- With no `num_gpus`, `has_capacity` says little; read `gpu_capacity`.
- A per-cell `ERR` row is usually an unsupported combination or a transient error. Mention it; do
  not hide it or treat it as "no capacity".
- Capacity is not price. For rates, use the pricing table in
  [pricing-and-discovery.md](pricing-and-discovery.md).
- Never print or echo the API key.
