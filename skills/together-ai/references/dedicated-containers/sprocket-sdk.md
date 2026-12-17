# Sprocket SDK Reference

Sprocket 0.1.8 worker framework for dedicated container inference.

## Contents

- [Installation](#installation)
- [Sprocket and AsyncSprocket](#sprocket-and-asyncsprocket)
- [`sprocket.run`](#sprocketrun)
- [FileOutput and I/O processor](#fileoutput-and-io-processor)
- [HTTP routes](#http-routes)
- [CLI and environment](#cli-and-environment)
- [Multi-GPU](#multi-gpu)

## Installation

```shell
uv add "sprocket>=0.1.8" --index https://pypi.together.ai/
```

Deployments from CLI ≥3.1.0 need Sprocket ≥0.1.8 (service-token auth, not a stored API key).

## Sprocket and AsyncSprocket

```python
import sprocket

class HelloWorld(sprocket.Sprocket):
    def setup(self) -> None:
        self.greeting = "Hello"

    def predict(self, args: dict) -> dict:
        name = args.get("name", "world")
        return {"message": f"{self.greeting}, {name}!"}

    def shutdown(self) -> None:
        pass

if __name__ == "__main__":
    sprocket.run(HelloWorld())
```

| Method | Description |
|--------|-------------|
| `setup` | Once at startup, before warmup and before accepting connections |
| `predict` | Per job/request; JSON `args` in, JSON-serializable dict out |
| `shutdown` | Optional; after SIGTERM and the current job finishes |

Class attrs: `warmup_inputs: list[dict] = []`, `processor = InputOutputProcessor`.

Queue failure: `predict` exception → status `failed`, exception string in `info.error` (no retry).
HTTP failure: `500 {"error": "<MESSAGE>"}`.

### AsyncSprocket

Same methods as coroutines. Use for long jobs or when `/health` must answer during predict.
Run blocking work with `await asyncio.to_thread(...)`.

| Behavior | `Sprocket` | `AsyncSprocket` |
|----------|------------|-----------------|
| Queue claim | 30 min, no renewal | 90 s, renew every 45 s |
| Predict time limit | None | `TERMINATION_GRACE_PERIOD_SECONDS − 1` (default 299 s) |
| Other requests during predict | Wait (including `/health`) | Served when predict awaits; predict route returns `503` busy |

Timeout: job fails with `TimeoutError` and the worker shuts down (on Python 3.10 the job fails but
the worker may keep running). `use_torchrun=True` requires a sync `Sprocket` subclass; the parent
still applies AsyncSprocket claim/timeout.

## `sprocket.run`

```python
def run(
    sprocket: Sprocket | Callable[[], Sprocket],
    name: str | None = None,
    use_torchrun: bool = False,
    predict_path: str | None = None,
    io_processor: type[InputOutputProcessor] | None = None,
    warmup_inputs: list | None = None,
) -> None: ...
```

| Parameter | Default | Notes |
|-----------|---------|-------|
| `sprocket` | required | Instance or zero-arg factory (factory keeps heavy imports out of torchrun parent) |
| `name` | `TOGETHER_DEPLOYMENT_NAME` | Override only off-platform |
| `use_torchrun` | `False` | Multi-GPU via `WORLD_SIZE` |
| `predict_path` | `SPROCKET_PREDICT_PATH` then `/generate` | Cannot be `/health` or `/metrics` |
| `io_processor` / `warmup_inputs` | worker attrs | Pass explicitly when using a factory + torchrun |

## FileOutput and I/O processor

```python
return {"video": sprocket.FileOutput("output.mp4")}
```

Uploads top-level `FileOutput` values after `predict` (up to 4 attempts on 5xx/network). URL form:
`https://api.together.ai/v1/storage/<REQUEST_ID>-<FILE_NAME>` — not public; fetch with a Together
API key. Nested `FileOutput` values are not uploaded.

`InputOutputProcessor`: override `process_input_file` / async `finalize`. Top-level `https://`
payload strings download to `inputs/<FILE_NAME>` before `predict`.

## HTTP routes

| Route | Method | Response |
|-------|--------|----------|
| `predict_path` (default `/generate`) | POST | 200 result; 503 busy; 500 on raise |
| `/health` | GET | 200 healthy / 503 unhealthy |
| `/metrics` | GET | `requests_inflight` |

One predict at a time. Sync `Sprocket` blocks all routes while predict runs.

## CLI and environment

| Arg | Default | Notes |
|-----|---------|-------|
| `--queue` | off | Also pull from the deployment queue |
| `--port` | 8000 | Must match deploy `port` |

| Variable | Notes |
|----------|-------|
| `TOGETHER_DEPLOYMENT_NAME` | Platform-injected queue name |
| `SPROCKET_PREDICT_PATH` | Default predict route |
| `TOGETHER_DCI_SERVICE_TOKEN_FILE` | Rotating service token (platform); preferred on-deploy |
| `TOGETHER_API_KEY` | Local / when service token file unset |
| `TOGETHER_API_BASE_URL` | Default `https://api.together.ai` |
| `TERMINATION_GRACE_PERIOD_SECONDS` | Default 300; AsyncSprocket predict limit = this − 1 |
| `WORLD_SIZE` | Processes for `use_torchrun` (default 1 if unset → single rank) |
| `RUN_AND_EXIT` | Warmup N times then exit (`jig build --warmup` sets 1) |

`VERSION` file → `X-Worker-Version` header; Jig writes the Git tag at HEAD (or `0.0.0-dev`).

## Multi-GPU

Set both `gpu_count` and `WORLD_SIZE` to the same N. Without `WORLD_SIZE`, Sprocket starts one rank.
Start with `python`, not `torchrun` (`use_torchrun=True` launches it). Rank 0 returns a non-empty
dict; other ranks return `None`.

```toml
[tool.jig.deploy]
gpu_type = "h100-80gb"
gpu_count = 2

[tool.jig.deploy.environment_variables]
WORLD_SIZE = "2"
```

```python
class MultiGPUModel(sprocket.Sprocket):
    def setup(self):
        import torch.distributed as dist
        dist.init_process_group()
        torch.cuda.set_device(dist.get_rank())
        self.model = load_model().to("cuda")

    def predict(self, args):
        output = self.model(args["input"])
        if dist.get_rank() == 0:
            save_output("result.mp4")
            return {"video": sprocket.FileOutput("result.mp4")}
        return None

sprocket.run(MultiGPUModel(), use_torchrun=True)
```
