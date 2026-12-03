# Together AI: Fine-Tuning

Adapt a model on your data: LoRA (default), full fine-tuning, DPO preference tuning, VLM,
function-calling, and reasoning tuning, plus bring-your-own-model uploads. Billed by training
tokens. Serving the result is `domains/dedicated-model-inference.md`.

## Workflow

1. Pick the method that matches the behavior change; prefer LoRA unless there is a reason to pay
   for full fine-tuning.
2. Check the base model is supported: `client.fine_tuning.model_limits(model_name=...)` (or
   `tg fine-tuning model-limits MODEL`) returns capability flags (`supports_full_training`,
   `supports_vision`, `supports_tools`, `supports_reasoning`), sequence-length caps, and nested
   `lora_training` / `full_training` bounds, or an error if it cannot be fine-tuned. The Python
   SDK also fetches these limits inside `create`; call `model_limits` directly to validate
   hyperparameters before upload. The full list is on the
   [supported models](https://docs.together.ai/docs/fine-tuning/supported-models) page.
3. Validate the dataset format before uploading, so bad files fail before you spend tokens.
4. Upload the file and keep its ID, then create the job with method-specific parameters.
5. Poll job state and events until it is terminal; read checkpoints and per-step metrics.
6. Deploying the tuned model is a separate step; a finished job is not a served model.

## Rules

- Use the method-specific script; each method has its own data format and parameters.
- Parameterize dataset paths, model IDs, and suffixes instead of hardcoding a demo dataset.

## Open next

| File | Lines | Contains | Open when |
|---|---|---|---|
| [scripts/fine-tuning/finetune_workflow.py](scripts/fine-tuning/finetune_workflow.py) | 310 | LoRA or full: validate, upload, create, monitor | standard SFT |
| [scripts/fine-tuning/dpo_workflow.py](scripts/fine-tuning/dpo_workflow.py) | 353 | preference-pair data and DPO parameters, then an SDK deploy on dedicated model inference | DPO |
| [scripts/fine-tuning/function_calling_finetune.py](scripts/fine-tuning/function_calling_finetune.py) | 393 | tool-call training data and job | tuning tool use |
| [scripts/fine-tuning/reasoning_finetune.py](scripts/fine-tuning/reasoning_finetune.py) | 365 | reasoning-trace data and job | tuning reasoning |
| [scripts/fine-tuning/vlm_finetune.py](scripts/fine-tuning/vlm_finetune.py) | 312 | image-text data and VLM job | vision-language tuning |
| [references/fine-tuning/data-formats.md](references/fine-tuning/data-formats.md) | 368 | every dataset format (conversational, instruction, DPO, reasoning, tools, VLM), loss masking, sample weights, validation | preparing or debugging a dataset |
| [references/fine-tuning/supported-models.md](references/fine-tuning/supported-models.md) | 210 | `model_limits` query, models per method, recommended starting models, BYOM | choosing a base model or checking full-training support |
| [references/fine-tuning/deployment.md](references/fine-tuning/deployment.md) | 318 | deploying on dedicated model inference (CLI and SDK) or downloading weights, training parameters, monitoring, continued fine-tuning, pricing | tuning hyperparameters or deploying the result |

## Docs

- [Fine-tuning Overview](https://docs.together.ai/docs/fine-tuning/overview)
- [Fine-tuning Quickstart](https://docs.together.ai/docs/fine-tuning/quickstart)
- [Data Preparation](https://docs.together.ai/docs/fine-tuning/data-preparation)
- [Fine-tuning Models](https://docs.together.ai/docs/fine-tuning/supported-models)
- [Deploying a Fine-Tuned Model](https://docs.together.ai/docs/fine-tuning/deployment)
- [Get model limits](https://docs.together.ai/reference/get-fine-tunes-models-limits)
- [Fine-tuning API](https://docs.together.ai/reference/post-fine-tunes)
