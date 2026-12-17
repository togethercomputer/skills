# Together AI: Dedicated Containers

Run your own Docker image on Together GPUs. Sprocket is the worker SDK; Jig (`tg beta jig`)
builds and deploys. Clients call either the managed job queue or an HTTP endpoint. Choose this
only when the runtime is genuinely custom; a standard model belongs on
`domains/dedicated-model-inference.md`.

Serving patterns: (1) Sprocket queue (`--queue`) for long jobs with priorities and retries;
(2) Sprocket HTTP (`POST /generate` or `predict_path`) for short request/response calls;
(3) your own server (vLLM/SGLang) via an existing image. Autoscale on the metric that matches
the pattern. Traffic splitting (`model_name` / `traffic_weight`) is ALPHA.

## Workflow

1. Confirm a custom runtime is required; pick a serving pattern.
2. Implement a Sprocket worker (`setup` once, `predict` per request) or bring an existing image.
3. Configure image, hardware, replicas, autoscaling, and mounts in `pyproject.toml`.
4. Build and deploy with `tg beta jig deploy` (or `--image` for an existing image).
5. Call the queue or HTTP endpoint; tear down with `tg beta jig destroy` when done.

## Rules

- Deployment and model names are 4–31 chars: lowercase letters, digits, hyphens; start and end alnum.
- Prefer `[tool.jig.deploy.autoscaling]`, `[[tool.jig.deploy.volume_mounts]]`, and
  `[[tool.jig.deploy.model_mounts]]` (old top-level tables are deprecated).
- Queue jobs are async; poll status. Failed predictions put the exception in `info.error` (no retry).
- Scale-down waits five minutes after the metric calls for fewer replicas. HTTP scale-to-zero does
  not wake on traffic; only `QueueBacklogPerWorker` wakes from zero.
- Replicas bill per GPU-hour once ready (cold start not billed). Volumes and registry images are
  free up to 1 TB each.
- Sprocket ≥0.1.8 uses `TOGETHER_DCI_SERVICE_TOKEN_FILE` on-platform; store `TOGETHER_API_KEY` as a
  secret only if your code calls Together APIs.
- Parameterize deployment name, inputs, and resource sizing.

## Open next

| File | Lines | Contains | Open when |
|---|---|---|---|
| [scripts/dedicated-containers/sprocket_hello_world.py](scripts/dedicated-containers/sprocket_hello_world.py) | 83 | minimal Sprocket worker | writing a worker |
| [scripts/dedicated-containers/queue_client.py](scripts/dedicated-containers/queue_client.py) (.ts) | 108 | submit a job, poll, fetch the result | calling a queue deployment |
| [references/dedicated-containers/sprocket-sdk.md](references/dedicated-containers/sprocket-sdk.md) | 164 | Sprocket / AsyncSprocket, `run`, FileOutput, HTTP routes, env vars, multi-GPU | a worker API detail |
| [references/dedicated-containers/jig-cli.md](references/dedicated-containers/jig-cli.md) | 267 | `tg beta jig` commands; queue/SDK; secrets; volumes; pyproject schema; pricing; traffic split | deploying or configuring |

## Docs

- [Overview](https://docs.together.ai/docs/dedicated-containers/overview)
- [Quickstart](https://docs.together.ai/docs/dedicated-containers/quickstart)
- [Autoscaling](https://docs.together.ai/docs/dedicated-containers/autoscaling)
- [Pricing](https://docs.together.ai/docs/dedicated-containers/pricing)
- [Split traffic (ALPHA)](https://docs.together.ai/docs/dedicated-containers/split-traffic)
- [Jig configuration](https://docs.together.ai/reference/jig-configuration)
- [Sprocket SDK](https://docs.together.ai/reference/sprocket)
- [Jig CLI](https://docs.together.ai/reference/cli/jig)
- [Deployments API](https://docs.together.ai/reference/deployments-create)
