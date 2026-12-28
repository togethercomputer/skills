# Dedicated Model Inference — Models, Configs, Pricing, and Uploads

## Contents

- [Choose a model](#choose-a-model)
- [Deployment profiles](#deployment-profiles)
- [Configs](#configs)
- [Pricing and hardware](#pricing-and-hardware)
- [Upload a custom model](#upload-a-custom-model)
- [Upload a LoRA adapter](#upload-a-lora-adapter)
- [Download and delete models](#download-and-delete-models)
- [Upload troubleshooting](#upload-troubleshooting)

## Choose a model

List the platform-supported catalog (public base models deployable for DMI):

```bash
tg models public --product dedicated
tg models public --modality text --search qwen
```

```python
models = client.models.list_supported(product="PRODUCT_DEDICATED")
for m in models.data:
    print(m.id, m.name)

model = client.models.retrieve_supported("arch_abc123")
```

Catalog entries are architectures (`arch_...`) with a catalog-controlled Hugging Face `name`
(e.g. `Qwen/...`), a `displayName`, a `displayType` badge (`chat`, `language`, `code`,
`image`, `embedding`, `rerank`, `moderation`, `audio`, `video`, `transcribe`), and
`deploymentProfiles`.

Models in **your project** (uploads, fine-tunes) are listed separately:

```bash
tg models list
```

```python
models = client.models.list(project_id=project_id)
```

A **completed fine-tune is already a private model in your project — no upload step.** Deploy
it directly by its model object ID (the `ml_...` value: `model_object_id` from `tg fine-tuning
retrieve`, or `status.api_model_object_id` in the Python SDK — *not* the old
`x_model_output_name`, which isn't a deployable identifier):
`tg endpoints deploy <ml_id> --endpoint <name>`. Deploying a fine-tune on the legacy v1
API is retired — in SDK/CLI 2.x, `client.endpoints.create(model=..., hardware=...)` /
`tg endpoints create` return `endpoints_v1_create_access_disabled` (HTTP 403), and 3.x removed
them; use this v2 path instead.

Not every model is deployable, and a fine-tuned model deploys only if its base architecture is
supported. Don't hardcode model names — list the catalog and use real IDs.

## Deployment profiles

Each supported-model entry carries `deploymentProfiles`: certified model-and-config pairs
Together publishes. Each profile gives you `model` and `config` **resource names you can pass
straight into a deployment create**, plus `gpuType`, `gpuCount`, `parallelism` (free-form:
`TP8`, `TP4`, `EP`, `PD` — not always a tensor-parallel degree), and `quantization`.

```json
{
  "profileId": "cfg_a",
  "config": "projects/proj_cfg/configs/cr_certified",
  "model": "projects/proj_weights/models/ml_weight/revisions/rv_snap",
  "parallelism": "TP8",
  "gpuType": "H100",
  "gpuCount": 8,
  "quantization": "FP8"
}
```

Note the owning projects in these resource names are platform projects — copy the strings
verbatim rather than substituting your own project ID.

**A model usually has more than one profile** — the same weights published at different
`quantization` (e.g. `BF16` vs `FP8`), `gpuCount`, or `parallelism`. `deploymentProfiles` is
the authoritative list of what's deployable and the **only** place `quantization` is exposed;
`tg models configs <arch_id>` frequently returns an empty list for catalog architectures,
so don't rely on it to enumerate a public model's options — read the profiles instead. Filter
the profiles to the precision/hardware you want, then take that profile's `model` and `config`
strings.

### Deploying a specific profile (precision matters)

When a model has exactly one profile, `tg endpoints deploy <model-name> --endpoint <name>`
resolves it automatically. When it has several, a bare-name deploy **fails** rather than
guessing:

```text
Multiple model revisions/configs found for Qwen/Qwen3.5-9B: ...
Error: Choose one and rerun with the additional flags: --model <model-id> --config <config-id>
```

Disambiguate by passing the chosen profile's **full resolved `model` resource path** as the
positional (not the bare `Qwen/...` name — that stays ambiguous even with `--config`) together
with its `--config`:

```bash
# Deploy the BF16 profile specifically
tg endpoints deploy \
  "projects/proj_weights/models/ml_weight/revisions/rv_snap" \
  --endpoint my-endpoint \
  --config cr_certified
```

From the SDK, `deployments.create` already takes the profile's `model` and `config` resource
names directly (see [api-reference.md](api-reference.md)), so there's no ambiguity to resolve —
just pass the strings from the profile you picked.

## Configs

A config describes how a model runs: inference engine, hardware selectors, optimization
profile. Together publishes configs per model; you pick one when creating a deployment. The
CLI's `deploy` auto-picks when the model has exactly one config, and errors asking you to
disambiguate when there are several (see [Deploying a specific
profile](#deploying-a-specific-profile-precision-matters)).

```bash
tg models configs ml_CbJNwQC2ZqCU2iFT3mrCh
```

For a **public catalog architecture** this list is often empty — its deployable configs live in
the model's `deploymentProfiles` instead (above). `tg models configs` is most useful for
models in your own project (uploads, fine-tunes).

```python
configs = client.models.configs.list(
    project_id=project_id,
    reference_model=f"projects/{project_id}/models/{model_id}",
)
```

To return only configs that match specific hardware or serving settings, pass selectors as
query parameters on the [list configs API](https://docs.together.ai/reference/dmi/configs-list)
(AND semantics — every selector must match):

```bash
curl -s -G -H "Authorization: Bearer $TOGETHER_API_KEY" \
  "https://api.together.ai/v2/projects/$PROJECT_ID/configs" \
  --data-urlencode "reference_model=projects/$BASE_MODEL_PROJECT_ID/models/ml_..." \
  --data-urlencode "accelerator_type=nvidia-b200-180gb" \
  --data-urlencode "optimization=throughput"
```

Set `reference_model` to the model's resource name (`referenceModel` on list responses). For
`accelerator_type`, pass the GPU type (the part of an instance type name after the GPU count):
`1xnvidia-b200-180gb` → `nvidia-b200-180gb`. No match returns an empty `data` list. Most models
do not publish a `throughput` or `latency` config.

Responses include the config `id` (`cr_...`), `referenceModel`, the owning `projectId` (use it
when building the config resource name), and `selectors`:

| Selector | Description | Example |
| --- | --- | --- |
| `accelerator_type` | GPU SKU the config targets. | `nvidia-h100-80gb` |
| `accelerator_count` | GPUs per replica. | `1`, `2`, `4`, `8` |
| `optimization` | Serving profile. | `balanced`, `throughput`, `latency` |
| `topology` | Model layout across GPUs. | `aggregated` |
| `speculator_enabled` | Whether the config uses speculative decoding. | `true`, `false` |
| `speculative_decoding_type` | Speculative decoding method when `speculator_enabled` is `true`. | `draft`, `mtp`, `lookahead`, `dflash` |
| `draft_model_id` | Draft model ID when the config uses one. | `ml_...` |

Picking a config:

- **Single-GPU, balanced** — good default; lowest per-replica cost.
- **Multi-GPU** — higher throughput / lower latency for large models or heavy traffic, at a
  proportionally higher per-replica price.
- **Latency-optimized** — when time to first token matters most.

Key properties:

- **Configs are immutable.** New revisions get new `cr_...` IDs; a deployment pins the
  revision you selected, so hardware and engine never change underneath it. List responses
  show only a config's current revision — list again before each new deployment instead of
  reusing a saved `cr_...` ID.
- **Hardware is fixed for a deployment's life.** To change hardware, create a new deployment
  with a different config and shift traffic over with weights and replica counts (see
  [traffic-routing.md](traffic-routing.md)).
- **Speculative decoding** is declared by the config (`draftModel` in the response when
  enabled); the deployment's speculator is derived and pinned at create — you can't set it
  yourself. Speculative decoding raises average throughput but can add occasional tail-latency
  spikes; latency-strict workloads should pick a latency-profile config.

## Pricing and hardware

DMI bills **per minute, per running replica, by hardware** — model and token volume don't
affect cost. A replica stops billing as soon as it scales down; a stopped deployment costs
nothing.

Pricing is per hour per single GPU, and multi-GPU configs cost proportionally more (a
four-GPU config costs four times the single-GPU rate). For current rates per hardware type
(H100, H200, B200, ...), check the
[pricing page](https://docs.together.ai/docs/dedicated-endpoints/pricing) or query
`/v2/public/inference-instance-types` (see [Instance types and
capacity](#instance-types-and-capacity)) — don't quote rates from memory.

Cost levers:

- `min_replicas` sets the cost floor (always running); `max_replicas` sets the ceiling.
- **Stop when idle** — scale to `0/0` (or delete), or set `--inactive-timeout` (30–1440
  minutes) so the deployment stops itself after that long without requests. Idle shutdown is
  off by default: without it, a deployment runs and bills until you stop it. The first request
  after a restart pays a cold start.
- **On-demand** (per-minute, no commitment) vs **reserved** (committed term, lower effective
  rate, guaranteed hardware — contact Together sales).

### Instance types and capacity

A config's `accelerator_type` + `accelerator_count` selectors map to a deployable **instance
type** (e.g. `1xnvidia-h100-80gb`) — the unit of hardware you pay for while replicas run.
Check per-hour price and per-region capacity before deploying:

```bash
curl -s -H "Authorization: Bearer $TOGETHER_API_KEY" \
  https://api.together.ai/v2/public/inference-instance-types
```

Each instance type lists its `regions`, and each region reports `headroom` — a best-effort
hint of how many more replicas currently fit. A headroom of N with `RELATION_GTE` means at
least N units are free (the true number may be higher). Use it to pick a region with capacity
before you deploy.

DMI vs serverless rule of thumb: DMI wins when a replica stays busy most of the day (fixed
cost spread over high throughput, plus reserved capacity and predictable latency); serverless
wins for low or bursty traffic where a dedicated replica would idle.

## Upload a custom model

Serve your own fine-tuned weights. Requirements:

- **Source**: your local machine (CLI upload), Hugging Face Hub, or an S3 presigned URL.
- **Architecture**: a fine-tuned variant of a base model Together supports for dedicated
  inference — uploads cannot introduce new architectures.
- **Type**: text generation.
- **Format**: standard Hugging Face repo layout compatible with `from_pretrained`
  (`config.json`, `*.safetensors`, `tokenizer.json`, ...).
- **S3 archives**: a single `.zip` / `.tar.gz` with the files at the **archive root** (no
  nested top-level directory); presigned URL valid for at least 100 minutes.
  From inside the model dir: `tar -czvf ../model.tar.gz .`

Meeting these is necessary but not sufficient: an unsupported base model, layer type, or
adapter rank is rejected with an error identifying the problem at create or upload time.

Uploaded models are **Private** by default (visible only to your project); Internal makes a
model visible to your whole organization, Public to anyone.

### Step 1 — Register the model record

Every custom model references a supported base model via `base_model_id`. **Name it bare**
(`gemma-4-31b-it`), not org-prefixed (`google/gemma-4-31b-it`) — the platform prepends your
project slug, an org prefix produces a doubled slug, and a doubled name can't be renamed
(delete and re-upload is the only fix).

```bash
tg models create gemma-4-31b-it --base-model ml_CbJNwQC2ZqCU2iFT3mrCh
```

```python
model = client.models.create(
    project_id=project_id,
    name="gemma-4-31b-it",
    base_model_id="ml_CbJNwQC2ZqCU2iFT3mrCh",
    type="model",  # "adapter" for a LoRA adapter; fixed at create time
)
```

Save the returned `id` (`ml_...`).

### Step 2 — Upload the weights

Local directory (CLI handles the multipart upload):

```bash
tg models upload ml_abc123 ./path/to/model-dir
```

Remote (server-side streaming from Hugging Face or presigned S3 URL; `--token` for gated or
private HF repos):

```bash
tg models remote-uploads create ml_abc123 \
  --from https://huggingface.co/your-org/your-repo --token hf_your_token
```

```python
job = client.models.remote_uploads.create(
    project_id=project_id,
    model_id="ml_abc123",
    remote_url="https://huggingface.co/your-org/your-repo",
    token="hf_your_token",
)
```

### Step 3 — Poll until succeeded

```bash
tg models remote-uploads retrieve job_abc123
tg models ls-files ml_abc123     # confirm files landed
```

Poll `status` until `REMOTE_UPLOAD_STATUS_SUCCEEDED`.

### Step 4 — Deploy

Same as any model — list your project's configs for it and deploy:

```bash
tg endpoints deploy ml_abc123 --endpoint my-custom-model --config cr_abc123
```

## Upload a LoRA adapter

Same flow as a custom model, except the record is created with `--type adapter`
(`type="adapter"` in the SDK). The type is fixed at create time; upload commands take no type.
Adapter-specific requirements:

- The adapter directory must contain `adapter_config.json` and `adapter_model.safetensors`.
- The adapter must target a supported base model (set via `base_model_id` on the record).
- Adapter versioning isn't supported — re-upload under a new name.

```bash
tg models create my-stsb-lora --type adapter --base-model ml_CbJNwQC2ZqCU2iFT3mrCh

# Local
tg models upload ml_abc123 ./path/to/adapter-dir

# Remote
tg models remote-uploads create ml_abc123 \
  --from https://huggingface.co/your-org/your-adapter --token hf_your_token

# Poll / verify
tg models remote-uploads retrieve job_abc123
tg models ls-files ml_abc123
```

Deploy the adapter's `ml_...` ID with a config for its base model and one of two flags. The CLI
rejects an adapter without one of them:
`tg endpoints deploy <adapter_ml_id> --endpoint <name> --merge` serves the adapter merged into its
base model on a new deployment, and `--attach-adapter` attaches it to a base-model deployment on
the endpoint whose config serves adapters, creating that deployment if there is none
([Upload a LoRA adapter](https://docs.together.ai/docs/dedicated-endpoints/adapter)).

From the SDK or API, attach an adapter to a running deployment with
`client.endpoints.adapters.create(project_id=..., endpoint_id=...,
deployment_id=..., adapter_model_id=...)`, with `list`, `retrieve`, `update` (pin a revision),
and `delete` alongside; those three take the attachment ID (`dad_...`) alone. Pass `force=True` to evict the oldest adapter when the deployment is at
adapter capacity. Deployment profiles report an `adapter_mode` (`ADAPTER_MODE_FIXED`,
`ADAPTER_MODE_DYNAMIC`, or `ADAPTER_MODE_DISABLED`), and `list_supported(adapter_mode=...)`
filters on it; check it before attaching. Attachment status reports `adapter_valid` and
`adapter_valid_reason` ([Add a deployment adapter](https://docs.together.ai/reference/dmi/adapters-add)).

## Download and delete models

Download a model's or adapter's files back to your machine, or delete the record:

```bash
# Download files (--format hf lays them out as a HuggingFace snapshot)
tg models download ml_abc123 ./local-dir [--revision rv_...] [--format hf]

# Delete the model record (does not delete uploaded files)
tg models rm ml_abc123
```

Note the delete command is `rm` (the earlier `delete` name is gone), and `update` can no
longer change a record's base model.

## Upload troubleshooting

- **"Model not found" during upload** — create the record first (`models create`) and pass
  the returned `ml_...` ID to the upload.
- **`base_model_id is required`** — every custom model/adapter must reference a supported
  base model; get the ID from `tg models public`.
- **"Model name already exists"** — names are unique; pick a new one (no versioning).
- **Missing required files** — adapters need both `adapter_config.json` and
  `adapter_model.safetensors` at the source root.
- **Job stuck in `Processing`** — the source usually can't be reached: expired presigned URL,
  or HF token lacking repo access.
- **`401`/`403`** — check `TOGETHER_API_KEY`, HF token permissions, and presigned URL expiry.
- **Doubled slug in the catalog** (`your-project/google/gemma...`) — the record was created
  with an org-prefixed name; delete and re-create with the bare name.
