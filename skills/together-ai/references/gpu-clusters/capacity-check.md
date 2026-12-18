# GPU Cluster Capacity Check

Use this path when the user asks where GPUs are available, whether an N-GPU cluster fits in a
region, which GPU type or region has room, or wants to be told when capacity frees up. It covers
short asks too, such as "any B200s open?" or "can we get 64 H100s next week?".

## Contents

- [How the endpoint works](#how-the-endpoint-works)
- [Response fields](#response-fields)
- [Prerequisites](#prerequisites)
- [Workflow](#workflow)
- [Commands](#commands)
- [What counts as a fit](#what-counts-as-a-fit)
- [Polling for longer than a session](#polling-for-longer-than-a-session)
- [Reporting](#reporting)
- [Gotchas](#gotchas)

## How the endpoint works

- `GET /v1/compute/regions` returns each region's `name` and `supported_instance_types`. It says
  what a region supports, not what is free.
- `GET /v1/compute/clusters/capacity/check` returns **one object per call** for a `project_id`
  (required) and these optional query parameters:

| Parameter | Meaning |
|---|---|
| `region` | A region `name` from the regions response. Omit to check all regions. |
| `instance_type` | A GPU type from `supported_instance_types`, such as `H100_SXM`. Omit to check all types. |
| `num_gpus` | GPUs the cluster needs. |
| `shared_volume_size_gib` | Shared storage the cluster needs, in GiB. |
| `capacity_pool_id` | Limit the check to one reserved capacity pool. |
| `provision_at` | Start of the window, RFC 3339. Omit for now. |
| `decommission_at` | End of the window, RFC 3339. |
| `duration_days` | Window length in days, counted from `provision_at` or from now. |
| `instance_cluster_id` | An existing cluster you plan to scale up (a resize check). |

Omitting `region` or `instance_type` merges everything into one best-case answer, which does not
say *where* the capacity is. A per-region, per-type view needs one call per pair from the regions
response. [scripts/gpu-clusters/check_capacity.py](scripts/gpu-clusters/check_capacity.py) makes
those calls with a small thread pool, retries 429 and 5xx, and records an error per cell so one
failure does not abort the sweep.

For a single pair, one request is enough. Neither the SDK nor `tg` has a command for this endpoint,
so call REST (or the SDK's generic `client.get`):

```shell
curl --fail-with-body --silent --show-error --get \
  "https://api.together.ai/v1/compute/clusters/capacity/check" \
  -H "Authorization: Bearer $TOGETHER_API_KEY" \
  -d project_id="$TOGETHER_PROJECT_ID" \
  -d region=us-central-8 -d instance_type=H100_SXM -d num_gpus=8
```

## Response fields

| Field | Read it as |
|---|---|
| `has_capacity`, `gpu_capacity` | On-demand: whether the request fits, and the largest single cluster possible. |
| `shared_storage_capacity` | Largest shared volume available to a single cluster, in GiB. |
| `has_capacity_pool_capacity`, `capacity_pool_ids`, `capacity_pool_gpu_capacity`, `capacity_pool_shared_storage_capacity` | Whether the request fits in one of the organization's **reserved** capacity pools, which pools, and the most GPUs and storage in a single pool. |
| `preemptible_eligible`, `preemptible_gpu_capacity` | Whether preemptible GPUs are offered there, and the most a cluster can **add on top of** its other GPUs. |

On-demand, reserved pool, and preemptible are three different commercial answers. Report them
separately, because blending them overstates availability.

## Prerequisites

- `TOGETHER_API_KEY` should be a **project** API key. The script reads the project ID from
  `GET /v3/whoami` and stops if the key's `type` is not `project_api_key`. To skip that call, set
  `TOGETHER_PROJECT_ID` or pass `--project-id`.
- The shell must reach `api.together.ai`. If the first call fails with a network error, the session
  probably has no route to it. Do not retry through other tools. Ask the user to run the script on
  their machine and paste the JSON.
- Python standard library only. No `together` install is needed.

## Workflow

1. **Pin down the spec** from the request: GPU types, regions, GPU count, storage, time window, and
   whether reserved pools or preemptible GPUs count. Fill obvious defaults (all regions, all types,
   now, open-ended) without asking. Ask only when the GPU count is ambiguous and it matters.
2. **Normalize names against the live regions response.** Users say "H100s" or "us-central". The
   API wants exact strings such as `H100_SXM` or `us-central-8`. Run `regions` first when unsure.
   The script warns on an unknown name and lists the valid ones.
3. **Run the right mode** from [Commands](#commands).
4. **Report** in the order under [Reporting](#reporting).

## Commands

Run from the skill directory. Every command is read-only.

```shell
# Regions and the GPU types each supports
python3 scripts/gpu-clusters/check_capacity.py regions

# Full matrix: largest on-demand cluster per GPU type and region
python3 scripts/gpu-clusters/check_capacity.py sweep --format table

# Does a 64-GPU H100 cluster with 10 TiB of storage fit anywhere for 14 days from Jan 5?
python3 scripts/gpu-clusters/check_capacity.py sweep --sku H100_SXM --num-gpus 64 \
  --storage-gib 10240 --provision-at 2027-01-05T00:00:00Z --duration-days 14 --format json

# Count reserved pools and preemptible GPUs as acceptable
python3 scripts/gpu-clusters/check_capacity.py sweep --sku B200_SXM --num-gpus 32 \
  --include-pools --include-preemptible

# Resize check for an existing cluster
python3 scripts/gpu-clusters/check_capacity.py sweep --cluster-id <CLUSTER_ID> --num-gpus 16 \
  --region us-central-8 --sku H100_SXM

# Poll every 5 minutes for up to 2 hours. Exits 0 when something fits, 2 on timeout.
python3 scripts/gpu-clusters/check_capacity.py watch --sku B300_SXM --num-gpus 64 \
  --interval 300 --max-duration 7200
```

| Flag | Notes |
|---|---|
| `--region`, `--sku` | Repeatable or comma-separated. Default is all. `--instance-type` is an alias for `--sku`. |
| `--format` | `table` (default), `json`, or `csv`. |
| `--out FILE` | Also writes the results to a file, for a CSV snapshot or for diffing two runs. |
| `--workers` | Parallel requests, default 4. Keep it low: a full sweep is one call per region and type pair, and no rate limit is published. |
| `--interval`, `--max-duration`, `--keep-going` | `watch` only. Seconds between sweeps (minimum 30), seconds before giving up, and whether to keep polling after the first fit. |

Exit codes: `0` success or target met, `1` auth or usage error, `2` `watch` timed out, `3` every
check returned an error.

## What counts as a fit

A cell fits when `has_capacity` is true and `gpu_capacity` is at least `--num-gpus` (at least 1
when no count is given). `--include-pools` also accepts a fit inside a reserved pool.
`--include-preemptible` accepts on-demand (or pool) GPUs **plus** preemptible add-on GPUs that
together reach the target. When that is the only way the request fits, say so, because the
preemptible part of the cluster can be reclaimed. In JSON output, the `fits` array lists the
qualifying `TYPE@region` pairs.

## Polling for longer than a session

`watch` suits minutes to a couple of hours in a live session. A background process usually does not
outlive the session that started it, so for "tell me when B200s open up" over hours or days, use
whatever scheduler is available (a scheduled task or cron). Run a single `sweep` with the same spec
on each tick and report only when `fits` is non-empty or has changed since the last run. Hourly is
usually enough. Keep the interval at 5 minutes or more either way, because capacity does not move
faster than that.

## Reporting

Lead with the direct answer (fits or not, and where). Follow with a compact table of the relevant
cells, then alternatives: other regions for the same GPU type, other types in the same region,
pools or preemptible GPUs if not already counted, or a shorter window. Always include the check
timestamp, and say that the result is a point-in-time reading and not a reservation.

Example shape, with illustrative numbers and regions. Always use what the API returns.

> **64× H100_SXM fits in us-central-8 and us-east-2** (checked 2026-12-17T19:20Z, on-demand only).
>
> | GPU type | Region | Fits | On-demand GPUs | Storage GiB | Preemptible GPUs |
> |---|---|---|---|---|---|
> | H100_SXM | us-central-8 | yes | 128 | 51200 | 64 |
> | H100_SXM | us-east-2 | yes | 72 | 20480 | n/a |
> | H100_SXM | eu-west-1 | no | 16 | 8192 | n/a |
>
> Not a reservation. Capacity can move before you create the cluster.

Show only the rows relevant to the question. Offer the full matrix (or a CSV through `--out`)
without dumping it unasked.

## Gotchas

- `decommission_at` and `duration_days` cannot be combined. With neither, the window is open-ended
  and the check reports the least capacity available at any point after `provision_at`.
- With no `num_gpus`, `has_capacity` says little. Read `gpu_capacity`.
- A fit does not hold the capacity. A create request sent afterward can still return
  `409 Out of stock`, so check right before creating and be ready with the next region.
- An `ERR` row is usually an unsupported combination or a transient error. Mention it, and do not
  report it as "no capacity".
- HTTP 400 means a name or ID is wrong (`Instance type '...' isn't valid`, `invalid region`). Fix
  the input from the regions response. Do not retry it.
- Never print or echo the API key.
