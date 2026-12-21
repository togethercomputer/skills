# Together AI: Dedicated Model Inference

Dedicated model inference (DMI) serves a model on reserved single-tenant GPUs. It bills per
minute per running replica (by hardware, not by token), has no hard rate limits, and uses the
same inference API as serverless models.

The resource model has six parts: **Project → Model → Config → Endpoint → Deployment → Replica**.

- **Endpoint** — stable inference name; routes traffic across its deployments by weight.
- **Deployment** — binds one model + one config to an endpoint with an autoscaling policy;
  runs the replicas.
- **Config** — immutable published revision describing how the model runs (engine, GPU type
  and count, optimization profile). The model determines the available configs.
- **Replica** — one model instance on its own dedicated hardware.

Inference goes to `https://api-inference.together.ai/v1` with the **endpoint string**
(`<project_slug>/<endpoint_name>`) as the `model` parameter. The Together SDK 3.x sends chat
completions there by default; if you set `base_url`, drop the `/v1`. Management goes through the
Together CLI (`tg endpoints ...` and `tg models ...` — install with
`uv tool install "together[cli]>=3"`; `tg` and `together` are interchangeable), the
`client.endpoints` and `client.models` SDK namespaces, or the `/v2` REST API at
`https://api.together.ai`.

> **The legacy v1 dedicated endpoints API is retired.** The old flow (`model=` + `hardware=`,
> hardware IDs like `1x_nvidia_h100_80gb_sxm`) no longer accepts new endpoints:
> `POST /v1/endpoints`, and in SDK/CLI 2.x `client.endpoints.create(model=..., hardware=...)` and
> `tg endpoints create`, return `endpoints_v1_create_access_disabled` (HTTP 403). SDK/CLI 3.x
> removed those v1 calls and reuse the names `client.endpoints` and `tg endpoints` for the flow
> this guide describes. A stopped/paused v1 endpoint can't be
> restarted. Already-running v1 endpoints keep serving until further notice; everything new —
> and any redeploy of a stopped v1 endpoint — uses the v2 flow this guide describes.

Hand-offs: the request shape for inference is the same as serverless, so
`domains/chat-completions.md` covers calling the model; training is `domains/fine-tuning.md`;
your own Docker runtime is `domains/dedicated-containers.md`; raw nodes are `domains/gpu-clusters.md`.

## Workflow

1. Pick a model: `tg models public` (or upload custom weights first).
2. Pick a config/precision: read the model's `deploymentProfiles` (they carry `quantization`
   like `BF16`/`FP8`, `gpuCount`, and the exact `model`+`config` resource names). `tg models
   configs <id>` is often empty for catalog architectures — see
   [models-and-configs.md](references/dedicated-model-inference/models-and-configs.md). `deploy` auto-picks only when the
   model has a single profile.
3. Deploy: `tg endpoints deploy <model> --endpoint <name>` — creates the
   endpoint, attaches a deployment, and routes 100% of traffic in one step. For a public
   catalog model with one profile, pass its **name** (`Qwen/Qwen2.5-7B-Instruct`); the catalog
   `ml_`/`arch_` ID is owned by a platform project and won't resolve as a `deploy`/`ab`
   positional in your project. If the model has **multiple profiles** (e.g. BF16 + FP8), a
   bare-name deploy errors — pass the chosen profile's full resolved `model` resource path as
   the positional plus its `--config` (see models-and-configs.md).
4. Poll until `status.state` is `DEPLOYMENT_STATE_READY`. The CLI `get` now accepts an
   endpoint **or** deployment ID: `tg endpoints get dep_... --json | jq -r '.status.state'`
   is the scripted polling loop; the SDK equivalent is
   `client.endpoints.deployments.retrieve(dep_id, project_id=..., endpoint_id=...)`.
   First-time provisioning commonly takes up to ~20 minutes.
5. Send requests to `https://api-inference.together.ai/v1` with the endpoint string as `model`.
6. Scale, reconfigure, or set traffic weights with `tg endpoints update <dep_id>`
   (`--min/--max-replicas`, `--scaling-metric`/`--scaling-target`, `--traffic-weight`); split traffic or
   experiment as needed.
7. Clean up: `tg endpoints update <dep_id> --min-replicas 0 --max-replicas 0` to stop
   billing, or `tg endpoints rm <ep_id> --force` to tear everything down (it scales
   deployments to zero itself).

## Rules

- **Billing runs while replicas run.** Per minute, per replica, by hardware. Idle shutdown is off
  unless you set an inactivity timeout: `--inactive-timeout N` on `deploy` or `update`
  (`inactive_timeout` in the Python SDK). It stops the deployment after N minutes without
  requests. Otherwise scale to zero (`min_replicas: 0, max_replicas: 0`) or delete when the user
  is done; a forgotten deployment bills until someone stops it. A deployment with an inactivity
  timeout cannot take part in a rollout.
- **The idle timeout is `0` (off) or `30` to `1440` minutes.** The API has nothing shorter than 30
  and rejects other values with HTTP 400 `inactive_timeout (N minutes) must be within [30, 1440]
  minutes (0 disables)`. When a task asks for less than 30, set `30`, say that it is the minimum,
  and verify the shutdown at that value. Do not stop to ask. The clock starts when the deployment
  first reaches `READY` and resets on every inference request and on every change to the
  timeout, so to verify, send no requests and poll until `status.state` is
  `DEPLOYMENT_STATE_STOPPED`. No autoscaling window gives a shorter idle stop: the SDK and API
  still accept `autoscaling.scale_to_zero_window`, but it does not stop an idle deployment.
- **A `READY` deployment serves nothing until it's in the endpoint's traffic split.** The CLI's
  `deploy` routes automatically; otherwise set a weight with `tg endpoints update <dep_id>
  --traffic-weight N` (upserts one entry) or replace the split via SDK
  `endpoints.update(traffic_split=[...])`. HTTP 400 `endpoint_not_configured` on a READY
  deployment means it is missing from the split or has weight 0.
- **`endpoint_not_ready` on an inference request depends on the status code.** HTTP 409 means no
  deployment on the endpoint is ready to serve yet: retry with a short backoff. It can continue
  briefly after a deployment reports `READY`, so keep retrying for a short while before treating
  it as a failure. HTTP 400 means every deployment on the endpoint is stopped: restart one by
  raising both replica bounds to `1` or more.
- **Management IDs vs endpoint string.** Management calls take IDs (`ep_`, `dep_`, `cr_`, `ml_`,
  `abx_`, `exp_`); inference takes the endpoint string `<project_slug>/<endpoint_name>`.
- **The SDK needs a project ID** — pass `project_id=` per call, or set `TOGETHER_PROJECT_ID` (or
  `Together(project_id=...)`) once. With a project API key, `client.whoami().project.id` returns it.
  The SDK also takes models/configs as resource names (`projects/{p}/models/{ml}`,
  `projects/{p}/configs/{cr}`), while the CLI takes bare IDs. Use the config's own `projectId`
  (often a platform project) when building its resource name.
- **Traffic weights are relative capacity, not percentages.** Share = weight × ready replicas.
  Prefer shifting traffic by changing replica counts; keep weights stable.
- **Scale-to-zero is all-or-nothing:** `min_replicas: 0` with a positive `max_replicas` is
  rejected. `0/0` stops; on a running deployment the floor is otherwise `1`.
- **Autoscaling metric names are their own catalog** (`gpu_utilization`, `inflight_requests`,
  `ttft`, ...) — raw Prometheus series names are rejected in scaling policies. Charts live in
  the dashboard (`https://api.together.ai/endpoints`); raw series can be scraped from the
  org-scoped Prometheus-compatible metrics endpoint (beta — see api-reference.md).
- **Deletion order matters:** stop the deployment (wait for `STOPPED`), delete it, then
  delete the endpoint. The CLI's `rm` smart-deletes by ID prefix and auto-detaches from the
  split. Deleting still requires a stopped deployment, but `rm` now scales down for you:
  `rm dep_...` on a running deployment sets `0/0` and asks you to retry once `STOPPED`, and
  `rm ep_... --force` scales the endpoint's deployments to zero itself as part of teardown.
- **To see which deployment/replica served a request, read the inference response headers.**
  The response *body*'s `model` field only echoes the endpoint string — identical for
  every deployment. The routing headers distinguish them: `x-cluster` is the per-deployment
  cluster ID and `worker_url` (inside the `x-i-router-log-event` header) is the replica pod.
  See [traffic-routing.md](references/dedicated-model-inference/traffic-routing.md) (Observing routing).
- **To count what each deployment received, read the router metrics.** Take the organization ID
  from `tg whoami` (or `organization.id` in `GET /v3/whoami`), query
  `https://o11y-de2-metrics.cloud.together.ai/organizations/$ORG_ID/metrics` with the API key as a
  bearer token, `grep` the `router_inference_requests_rate5m` lines for a `deployment_id` and your
  inference path, add the values, and multiply by 300 for the count over the last 5 minutes (an
  estimate that reads about 5% high after a short burst). This is how you confirm a
  shadow target receives mirrored copies: it serves no live traffic, so every inference request
  in its series is a copy. The analytics API returns organization-wide totals today, so it cannot
  give per-endpoint or per-deployment counts. See traffic-routing.md (Confirm mirrored volume).
- **To replace a deployment on live traffic**, create the new deployment on the same
  endpoint, wait for `READY`, then shift traffic gradually with `--traffic-weight` (and
  replica counts), watching the dashboard between steps. Take the old deployment out with
  `--traffic-weight 0`, then scale it down and delete it.
- **These names need SDK and CLI 3.x.** On 2.x the same calls live under `client.beta.*` and
  `tg beta`, and the top-level `client.endpoints` and `tg endpoints` are the retired v1 API.
  Upgrade with `uv pip install --upgrade "together>=3"` and `uv tool install --force "together[cli]>=3"`.
- **HIPAA-eligible deployments need a signed BAA and org enablement.** Pass `--placement.hipaa`
  on `tg endpoints deploy` (or set `placement.inline.compliancePolicy.hipaa` / attach a placement
  profile that requires HIPAA-eligible clusters). The deployment then runs only on
  HIPAA-eligible clusters and applies zero data retention to every request it serves, regardless
  of org privacy settings. HIPAA is per deployment and immutable after create — turn it on for
  every deployment that receives the endpoint's traffic (including A/B, shadow, and rollout
  legs), or non-HIPAA legs can place on non-HIPAA clusters and follow org retention. Autoscaling
  only grows onto HIPAA-eligible capacity, so `maxReplicas` is a soft ceiling when that capacity
  is short. With `required` regions and no HIPAA-eligible cluster for the hardware, the
  deployment fails with `Cannot place replicas: …`. Without org enablement the create returns
  HTTP 403 `HIPAA deployments are not enabled for this organization`. Pick regions from
  instance-type `compliance` entries where `policy.hipaa` is true (see models-and-configs.md).

## Finishing and teardown

These come from runs that did the hard part and then failed at the end.

- **Do not finish while anything is pending.** If a deployment is still provisioning, a load test
  or probe is still running, or teardown is unconfirmed, keep polling in the foreground (bounded,
  up to about 25 minutes for provisioning). Do not schedule a later check and end the turn. If you
  must stop, list exactly what is still running and the command that checks it.
- **Teardown is a loop, not one call** (deletion order is in Rules above). A 409 while deleting
  means a deployment is still stopping: poll until `STOPPED`, then retry the delete. You are done
  only when `tg endpoints ls` no longer shows the endpoint.
- **Measure, do not assume.** Record wall-clock timestamps when a test starts and ends, and report
  the measured duration, not the planned one. For autoscaling, align latency samples to the
  scale-up and scale-down times in the endpoint's events feed (`tg endpoints events EP_ID
  --json`, or api-reference.md, Events Feed),
  not to when you expected scaling to happen. Report an observed split from counted `x-cluster`
  headers, as described in Rules.

## Open next

The workflow and rules above cover a standard deploy, scale, split, and teardown. Open a reference
only for the detail named in its row, and read just that section; each starts with `## Contents`.

| File | Lines | Contains | Open when |
|---|---|---|---|
| [scripts/dedicated-model-inference/deploy_model.py](scripts/dedicated-model-inference/deploy_model.py) | 298 | SDK path: deploy, poll to READY, infer on the dedicated base URL, scale, clean up | scripting the lifecycle in Python |
| [scripts/dedicated-model-inference/upload_custom_model.py](scripts/dedicated-model-inference/upload_custom_model.py) | 158 | upload custom weights or a LoRA adapter, then deploy | serving your own weights |
| [references/dedicated-model-inference/cli-reference.md](references/dedicated-model-inference/cli-reference.md) | 308 | every `tg endpoints` and `models` command and flag: deploy, get, update, rm, `ab`, `shadow`; what the CLI cannot do | a CLI flag or subcommand |
| [references/dedicated-model-inference/api-reference.md](references/dedicated-model-inference/api-reference.md) | 585 | SDK and REST for endpoints and deployments: states, placement (incl. HIPAA `compliancePolicy`), autoscaling and scaling metrics, stop/restart, routing, deletion, the metrics endpoint (`_rate5m` names, organization ID, request counts per endpoint or deployment), Events Feed, HIPAA troubleshooting | SDK calls, metrics, or the events feed |
| [references/dedicated-model-inference/traffic-routing.md](references/dedicated-model-inference/traffic-routing.md) | 354 | how weights route, stickiness, observing routing via headers, gradual cutover, A/B tests, shadow experiments, confirming mirrored volume from metrics | traffic splits, A/B, or shadow |
| [references/dedicated-model-inference/models-and-configs.md](references/dedicated-model-inference/models-and-configs.md) | 368 | choosing a model, deployment profiles, configs, hardware pricing, instance-type region `headroom` and HIPAA `compliance` headroom, model and LoRA upload, upload troubleshooting | picking a profile, checking capacity, or uploading weights |

## Docs

- [Dedicated Model Inference overview](https://docs.together.ai/docs/dedicated-endpoints/overview)
- [Quickstart](https://docs.together.ai/docs/dedicated-endpoints/quickstart)
- [Concepts](https://docs.together.ai/docs/dedicated-endpoints/concepts)
- [Manage endpoints and deployments (HIPAA-eligible)](https://docs.together.ai/docs/dedicated-endpoints/manage#create-a-hipaa-eligible-deployment)
- [CLI reference: endpoints](https://docs.together.ai/reference/cli/endpoints)
- [CLI reference: models](https://docs.together.ai/reference/cli/models)
- [SDK v3 migration](https://docs.together.ai/docs/sdk-v3-migration-guide)
- [Migrate from v1](https://docs.together.ai/docs/dedicated-endpoints/migrate-from-v1)
