# Chat Model Catalog

Snapshot of the serverless catalog. Every model in the use-case, chat, and vision tables
answered a live request on 2026-12-29, but newer models may be missing. Serverless availability
changes often, and a model that drops off returns 404 `Model not found`, `Unable to access
non-serverless model`, or 400 `endpoint_not_configured`. To confirm a chat model, send one request
with `max_tokens=1`; check the
[deprecations page](https://docs.together.ai/docs/deprecations) for retired models and their
replacements. `client.models.list()` and `tg models public` cannot confirm serverless
availability.

Removed from serverless since October 2026 (the deprecations page says which ones still run on
dedicated endpoints):

| Removed | Date | Use instead |
|---------|------|-------------|
| `deepseek-ai/DeepSeek-V4-Pro-0813` | 2026-12-09 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` |
| `openai/gpt-oss-120b` | 2026-12-09 | `zai-org/GLM-5.3-Flash` |
| `thinkingmachines/Inkling` | 2026-12-09 | `thinkingmachines/Inkling-2-Small` |
| `together/Tev1-4B-experimental` | 2026-12-09 | - |
| `MiniMaxAI/MiniMax-M3` | 2026-11-07 | `MiniMaxAI/MiniMax-M3.1-Flash` |
| `Qwen/Qwen3.8-2.4T-A95B` | 2026-11-04 | `moonshotai/Kimi-K3` |
| `meta-llama/Llama-3.3-70B-Instruct-Turbo` | 2026-10-22 | `zai-org/GLM-5.3-Flash`, or `Qwen/Qwen3.5-9B` with reasoning off for short outputs |
| `deepseek-ai/DeepSeek-V4-Flash-0731` | 2026-10-22 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` |

Qwen3.6 Plus, Qwen3.7 Plus, Qwen3.7 Max, and Qwen3.8 Flash return 403
`third_party_data_sharing_blocked` unless the organization enables third-party data sharing. They
only accept `stream=True`, and all four leave serverless on 2027-01-04 with no replacement, so do
not start new work on them.

Source pages: [Serverless models](https://docs.together.ai/docs/serverless/models) and
[Recommended models](https://docs.together.ai/docs/inference/recommended-models).

## Recommended Models by Use Case

| Use Case | Model | API String | Alternatives |
|----------|-------|-----------|-------------|
| Chat | Kimi K3 | `moonshotai/Kimi-K3` | `zai-org/GLM-5.3` |
| Reasoning | Kimi K3 | `moonshotai/Kimi-K3` | `deepseek-ai/DeepSeek-V4.1-Flash-1017`, `zai-org/GLM-5.3` |
| Coding agents | GLM-5.3 | `zai-org/GLM-5.3` | `moonshotai/Kimi-K3`, `deepseek-ai/DeepSeek-V4.1-Flash-1017` |
| Small and fast | Qwen3.5 9B | `Qwen/Qwen3.5-9B` | - |
| Mid-size general | DeepSeek V4.1 Flash 1017 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | `zai-org/GLM-5.3-Flash` |
| Function calling | GLM-5.3 Flash | `zai-org/GLM-5.3-Flash` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` |

No chat model gets a batch discount, so pick a batch model by use case from this table.

Kimi K3 thinks by default (`reasoning_effort="max"`) and returns its trace on
`reasoning_content`; give it generous `max_tokens`, or pass `reasoning={"enabled": False}` for
quick turns.

## Full Serverless Chat Catalog

Prices are USD per 1M tokens (input / output). Tools and JSON mean function calling and
structured outputs are supported.

| Organization | Model | API String | Context | Price in / out | Tools | JSON |
|-------------|-------|-----------|---------|---------------|-------|------|
| Moonshot | Kimi K3 | `moonshotai/Kimi-K3` | 1,048,576 | 3.00 / 15.00 | Yes | Yes |
| Z.ai | GLM-5.3 | `zai-org/GLM-5.3` | 1,048,575 | 1.26 / 3.96 | Yes | Yes |
| Z.ai | GLM-5.3 Flash | `zai-org/GLM-5.3-Flash` | 1,048,575 | 0.15 / 0.50 | Yes | Yes |
| Z.ai | GLM-5.2 | `zai-org/GLM-5.2` | 1,048,575 | 1.40 / 4.40 | Yes | Yes |
| DeepSeek | DeepSeek V4.1 Flash | `deepseek-ai/DeepSeek-V4.1-Flash` | 1,000,000 | 0.30 / 1.20 | Yes | Yes |
| DeepSeek | DeepSeek V4.1 Flash 1017 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1,000,000 | 0.30 / 1.20 | Yes | Yes |
| Thinking Machines | Inkling 2 Small | `thinkingmachines/Inkling-2-Small` | 1,048,576 | 0.30 / 1.00 | Yes | Yes |
| MiniMax | MiniMax M3.1 Flash | `MiniMaxAI/MiniMax-M3.1-Flash` | 1,048,576 | 0.15 / 0.60 | Yes | Yes |
| Qwen | Qwen3.5 9B | `Qwen/Qwen3.5-9B` | 262,144 | 0.17 / 0.25 | Yes | Yes |
| Qwen | Qwen3.7 Max | `Qwen/Qwen3.7-Max` | - | 1.50 / 4.50 | - | - |
| Qwen | Qwen3.7 Plus | `Qwen/Qwen3.7-Plus` | 1,000,000 | 0.32 / 1.28 | - | - |
| Qwen | Qwen3.6 Plus | `Qwen/Qwen3.6-Plus` | 1,000,000 | 0.50 / 3.00 | - | - |
| Qwen | Qwen3.8 Flash | `Qwen/Qwen3.8-Flash` | 1,000,000 | 0.09 / 0.282 | - | - |
| Meta | Muse Glimmer 30B | `meta-models/Muse-Glimmer-30B` | 131,072 | 0.35 / 1.50 | - | - |
| Prism ML | Ternary Bonsai 27B | `Prism-ML/Ternary-Bonsai-27B` | 262,144 | free | - | - |

## Vision Models (serverless)

| Organization | Model | API String | Context |
|-------------|-------|-----------|---------|
| Qwen | Qwen3.5 9B | `Qwen/Qwen3.5-9B` | 262,144 |
| Moonshot | Kimi K3 | `moonshotai/Kimi-K3` | 1,048,576 |
| NVIDIA | Nemotron 3.5 Super VL | `nvidia/NVIDIA-Nemotron-3.5-Super-VL` | 262,144 |

Start with `Qwen/Qwen3.5-9B` unless the task needs a larger model.

Checked 2026-11-18 by sending each model an image and reading its answer. `MiniMaxAI/MiniMax-M3`
left the serverless list and is gone from this table. `MiniMaxAI/MiniMax-M3.1-Flash`,
`moonshotai/Kimi-K3.1-Pro`, and `thinkingmachines/Inkling-2-Small` also answered image requests.
`Qwen/Qwen4-Max` only streams and was not tested.

## Moderation Models

No moderation model is served serverless, and none is listed in the dedicated deployment catalog
(checked 2026-10-07).
