# Jig CLI Reference

Together CLI 3.6.0 surface for dedicated container inference.

## Contents

- [Installation](#installation)
- [Build and deploy commands](#build-and-deploy-commands)
- [Queue commands and API](#queue-commands-and-api)
- [Secrets](#secrets)
- [Volumes](#volumes)
- [Configuration (pyproject.toml)](#configuration)
- [Pricing](#pricing)
- [Traffic split (ALPHA)](#traffic-split-alpha)
- [Revisions](#revisions)
- [Full example](#full-example)

## Installation

```shell
uv tool install "together[cli]>=3.1.0"
tg login
```

Every command is a subcommand of `tg beta jig`. Use `--config <path>` for a non-default config
(`--config` → `jig.toml` → `pyproject.toml`).

| Variable | Default | Description |
|----------|---------|-------------|
| `TOGETHER_API_KEY` | Required for CLI | Your Together API key |
| `TOGETHER_DEBUG` | `""` | Enable debug logging (`"1"` or `"true"`) |

## Build and deploy commands

| Command | Notes |
|---------|-------|
| `tg beta jig init` | Starter `pyproject.toml` |
| `tg beta jig dockerfile` | Generate Dockerfile from config |
| `tg beta jig build [--tag] [--warmup]` | Build locally. `--tag` defaults to `latest` |
| `tg beta jig push [--tag]` | Push to `registry.together.xyz` |
| `tg beta jig deploy [--tag] [--warmup] [--build-only] [--image] [--detach]` | Build, push, create/update. Pins by digest. `--image` skips build (pin with `@sha256:…`). `--detach` skips the ready wait |
| `tg beta jig status` / `list` / `logs` / `endpoint` / `destroy` | Inspect, stream logs, print URL, delete |

CLI ≥3.4.0: a new Git commit alone does not change the built image digest when the copied content
is unchanged. `copy` cannot include `"."`. `auto_include_git` needs a clean tree. Images are
linux/amd64 only.

## Queue commands and API

```shell
tg beta jig submit --payload '{"prompt": "..."}' --watch   # priority always 1
tg beta jig job-status --request-id <id>
tg beta jig queue-status
```

### Python (SDK 3.x)

```python
from together import Together
client = Together()

job = client.beta.jig.queue.submit(model="my-deployment", payload={"prompt": "Hello"}, priority=1)
status = client.beta.jig.queue.retrieve(request_id=job.request_id, model="my-deployment")
client.beta.jig.queue.cancel(model="my-deployment", request_id=job.request_id)  # pending only; else 409
cleared = client.beta.jig.queue.clear(model="my-deployment")  # canceled_count
metrics = client.beta.jig.queue.metrics(model="my-deployment")  # messages_waiting, messages_running, total_jobs
```

### cURL

```shell
curl -X POST "https://api.together.ai/v1/queue/submit" \
  -H "Authorization: Bearer $TOGETHER_API_KEY" -H "Content-Type: application/json" \
  -d '{"model": "my-deployment", "payload": {"prompt": "Hello"}, "priority": 1}'

curl "https://api.together.ai/v1/queue/status?model=my-deployment&request_id=req_abc123" \
  -H "Authorization: Bearer $TOGETHER_API_KEY"
```

### Status fields

| Field | Description |
|-------|-------------|
| `status` | `pending`, `running`, `done`, `failed`, `canceled` |
| `outputs` | Model output when `done` |
| `info` | Metadata. On `failed`, `info.error` holds the exception string |
| `retries` | Claim-expiry retries only (max 3). Predict exceptions are not retried |

## Secrets

Secrets become env vars named as set; Together stores them as `<DEPLOYMENT>-<NAME>`.

```shell
tg beta jig secrets set --name HF_TOKEN --value hf_xxxxx --ttl 14d   # TTL 1d–14d, default 14d
tg beta jig secrets list
tg beta jig secrets unset --name HF_TOKEN    # drop from .jig.json only
tg beta jig secrets delete --name HF_TOKEN   # delete stored secret + .jig.json
```

## Volumes

```shell
tg beta jig volumes create --name my-weights --source ./model_weights/
# S3: --source s3://bucket/prefix --aws-oidc-role-arn <ARN> [--watch]
tg beta jig volumes update --name my-weights --source ./model_weights/
tg beta jig volumes describe|list|delete ...
```

Statuses: `ready`, `pending`, `syncing`, `failed`. Deploy fails if a mounted version is not `ready`.

## Configuration

Lookup: `--config` → `jig.toml` → `pyproject.toml` with `[tool.jig]`. In non-`pyproject.toml`
files, omit the `tool.jig.` prefix (`[deploy]`, `[deploy.autoscaling]`, …).

### Deployment name

`[tool.jig] name`: 4–31 chars, `[a-z0-9-]`, starts and ends with a letter or digit. Fallback:
`[project] name`, then folder name.

### `[tool.jig.image]`

| Key | Default | Notes |
|-----|---------|-------|
| `python_version` | `"3.11"` | Base/runtime Python |
| `system_packages` | `[]` | APT packages |
| `environment` | `{}` | Build+runtime `ENV` |
| `run` | `[]` | Build-time `RUN` lines |
| `cmd` | `"python app.py"` | Container `CMD`. Add `--queue` for queue mode |
| `copy` | `[]` | Files into `/app` (`"."` rejected) |
| `auto_include_git` | `false` | Requires clean git tree |
| `dockerfile_path` | `"Dockerfile"` | Own Dockerfile or managed marker |

CUDA: base image is CPU-only. Install GPU torch via `run`, not a CPU wheel in dependencies.

### `[tool.jig.deploy]`

| Key | Default | Notes |
|-----|---------|-------|
| `gpu_type` | `"h100-80gb"` | `h100-80gb`, `h100-40gb-mig`, `h200-140gb`, `b200-192gb`, `none` |
| `gpu_count` | `1` | Max 8; use `0` with `gpu_type = "none"` |
| `cpu` | `1` | ≥0.1; ≤16 per GPU (32 on `b200-192gb`) |
| `memory` | `8` | GiB; ≤256 per GPU |
| `storage` | `100` | GiB ephemeral; ≤200 per GPU (API default 30) |
| `min_replicas` / `max_replicas` | `1` / `1` | Set min < max and add autoscaling to scale |
| `port` | `8000` | |
| `health_check_path` | `"/health"` | Or `"/grpc.health.v1.Health"` |
| `termination_grace_period_seconds` | `300` | |
| `environment_variables` | `{}` | Cannot share names with secrets |
| `command` | `[]` | Replaces ENTRYPOINT |
| `image` | None | Existing image; skips build |
| `placement_group` / `regions` | None | CLI ≥3.3.0 |
| `autoscaling` | `{}` | See below; empty `{}` turns autoscaling off |
| `volume_mounts` / `model_mounts` | `[]` | Nested under deploy (see below) |

CPU-only replicas get one-GPU resource caps. Org allowlists often include only `h100-80gb` / `none`.

### `[tool.jig.deploy.autoscaling]`

| Key | Notes |
|-----|-------|
| `metric` | `QueueBacklogPerWorker`, `HTTPTotalRequests`, `HTTPAvgRequestDuration`, `CustomMetric` |
| `target` | Defaults: 1.01 / 100 / 500 ms / 500 |
| `time_interval_minutes` | Default `10` (HTTP metrics) |
| `custom_metric_name` | Required for `CustomMetric` |
| `model` | Jig always sets to the deployment name for queue metric |

Scale-down only after the metric calls for fewer replicas for **five minutes**. Scale-to-zero:
`QueueBacklogPerWorker` wakes on a pending job; HTTP/`CustomMetric` do not (endpoint returns 503).

Deprecated: `[tool.jig.autoscaling]` (use nested deploy table).

### Mounts

```toml
[[tool.jig.deploy.volume_mounts]]
name = "my-weights"
mount_path = "/models"
version = 0   # Jig default 0, not latest; at most one volume, read-only

[[tool.jig.deploy.model_mounts]]
model = "ml_…@rv_…"   # revision optional → latest validated
mount_path = "/models"
# At most one; cannot combine with volume_mounts
```

Deprecated: top-level `[[tool.jig.volume_mounts]]` / `[[tool.jig.model_mounts]]`.

Ignored legacy keys: `[tool.jig] dockerfile` → `dockerfile_path`; `model_name` / `[deploy] name` →
`[tool.jig] name`.

## Pricing

On-demand per GPU-hour: `h100-80gb` / `h100-40gb-mig` $5.49; `h200-140gb` $5.99; `b200-192gb`
$9.29. Multi-GPU replicas bill each GPU. Billing starts when a replica is ready (cold start free)
and continues through shutdown grace. Scale-to-zero accrues no GPU-hours. Volumes and registry
images free up to 1 TB each.

## Traffic split (ALPHA)

Needs the alpha request-routing endpoint (contact sales). SDK ≥3.4.0:

```python
client.beta.jig.update("chat-v2", model_name="chat", traffic_weight=0)
client.beta.jig.update("chat", traffic_weight=90)
client.beta.jig.update("chat-v2", traffic_weight=10)
```

`traffic_weight` is an integer 0–10000 (default 100); shares are relative. Set `model_name` and
weight together or a weight-100 join starts serving immediately. `jig deploy` does not send either
field. Pin a deployment with the `together-deployment` request header. All-zero weights → unpinned
requests get 503.

## Revisions

SDK (Jig has no revision CLI): `list_revisions`, `retrieve_revision`, `rollback(id,
revision_identifier=…)`. Platform keeps latest 300 revision events and full config of latest 50.
Next `jig deploy` overwrites a rolled-back config unless the file matches.

## Full example

```toml
[project]
name = "video-generator"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["diffusers", "sprocket>=0.1.8", "torch"]

[[tool.uv.index]]
name = "together-pypi"
url = "https://pypi.together.ai/"

[tool.uv.sources]
sprocket = { index = "together-pypi" }

[tool.jig]
name = "video-generator"

[tool.jig.image]
python_version = "3.11"
system_packages = ["ffmpeg", "libgl1"]
cmd = "python app.py --queue"
copy = ["app.py"]

[tool.jig.deploy]
gpu_type = "h100-80gb"
gpu_count = 1
cpu = 8
memory = 64
storage = 200
min_replicas = 1
max_replicas = 10
port = 8000
health_check_path = "/health"

[tool.jig.deploy.environment_variables]
MODEL_PATH = "/models"

[[tool.jig.deploy.volume_mounts]]
name = "video-weights"
mount_path = "/models"
version = 2

[tool.jig.deploy.autoscaling]
metric = "QueueBacklogPerWorker"
target = 1.01
```
