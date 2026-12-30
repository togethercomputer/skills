# Fine-tuning Supported Models
## Contents

- [Check a Model](#check-a-model)
- [Recommended Starting Models](#recommended-starting-models)
- [Supported Models](#supported-models)
- [LoRA Rank](#lora-rank)
- [Full Fine-tuning](#full-fine-tuning)
- [Function-calling Fine-tuning](#function-calling-fine-tuning)
- [Reasoning Fine-tuning](#reasoning-fine-tuning)
- [VLM Fine-tuning](#vlm-fine-tuning)
- [DPO/Preference Training](#dpopreference-training)
- [Deployability](#deployability)
- [BYOM (Bring Your Own Model)](#byom-bring-your-own-model)


## Check a Model

Base models are added and removed over time, and a job on a removed model fails. Check the model
before you upload data:

```shell
# One model: context lengths, LoRA rank, and supported methods, or an error if it can't be fine-tuned
tg fine-tuning model-limits Qwen/Qwen3.5-9B

# Every base model
curl -s https://api.together.ai/v1/fine-tunes/models/supported \
  -H "Authorization: Bearer $TOGETHER_API_KEY"
```

## Recommended Starting Models

| Task | Model | API ID |
|------|-------|--------|
| Default, including tool calling, reasoning, and vision | Qwen3.5 9B | `Qwen/Qwen3.5-9B` |
| Complex domains | Qwen3.5 27B | `Qwen/Qwen3.5-27B` |
| Data without reasoning traces, including DPO | Llama 3.1 8B | `meta-llama/Meta-Llama-3.1-8B-Instruct-Reference` |

## Supported Models

Every model supports LoRA with SFT and DPO. Context lengths are maximums in tokens.

<!-- BEGIN_DOCS_SYNC fine-tuning-models: generated from https://docs.together.ai/docs/fine-tuning/supported-models, do not edit -->
| API ID | Context (SFT) | Context (DPO) | Max LoRA rank | Full | Tools | Reasoning | Vision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B` | 32768 | 24576 | 128 | No | Yes | Yes | Yes |
| `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B` | 65536 | 32768 | 128 | No | Yes | Yes | No |
| `deepseek-ai/DeepSeek-V4-Flash-0731` | 131072 | 32768 | 128 | No | No | Yes | No |
| `deepseek-ai/DeepSeek-V3.1` | 65536 | 32768 | 16 | No | No | No | No |
| `deepseek-ai/DeepSeek-V4-Flash` | 131072 | 32768 | 128 | No | No | Yes | No |
| `zai-org/GLM-5.3` | 50688 | 25344 | 16 | No | Yes | Yes | No |
| `zai-org/GLM-5.2` | 50688 | 25344 | 16 | No | Yes | Yes | No |
| `zai-org/GLM-5.1` | 50688 | 25344 | 16 | No | Yes | Yes | No |
| `Qwen/Qwen3.8-27B` | 131072 | 65536 | 128 | Yes | Yes | Yes | Yes |
| `Qwen/Qwen3.6-35B-A3B` | 65536 | 32768 | 128 | No | Yes | Yes | No |
| `Qwen/Qwen3.5-9B` | 65536 | 49152 | 128 | Yes | Yes | Yes | Yes |
| `Qwen/Qwen3.5-4B` | 131072 | 65536 | 128 | Yes | Yes | Yes | Yes |
| `Qwen/Qwen3.6-27B` | 131072 | 65536 | 128 | Yes | Yes | Yes | Yes |
| `Qwen/Qwen3.5-397B-A17B` | 32768 | 16384 | 128 | No | Yes | Yes | No |
| `Qwen/Qwen3.5-122B-A10B` | 65536 | 32768 | 128 | No | Yes | Yes | No |
| `Qwen/Qwen3.5-35B-A3B` | 65536 | 32768 | 128 | No | Yes | Yes | No |
| `Qwen/Qwen3.5-27B` | 131072 | 65536 | 128 | Yes | Yes | Yes | Yes |
| `moonshotai/Kimi-K2.7-Code` | 32768 | 16384 | 16 | No | Yes | No | No |
| `moonshotai/Kimi-K2.6` | 32768 | 16384 | 16 | No | Yes | No | No |
| `google/gemma-4-31B-it` | 49152 | 24576 | 128 | Yes | Yes | Yes | No |
| `google/gemma-4-31B-it-VLM` | 24576 | 12288 | 128 | Yes | Yes | Yes | Yes |
| `google/gemma-4-26B-A4B-it` | 49152 | 24576 | 128 | No | Yes | Yes | No |
| `openai/gpt-oss-20b` | 131072 | 65536 | 128 | No | Yes | Yes | No |
| `openai/gpt-oss-120b` | 65536 | 32768 | 128 | No | Yes | Yes | No |
| `meta-llama/Llama-4-Scout-17B-16E-Instruct` | 65536 | 12288 | 128 | No | Yes | No | No |
| `meta-llama/Llama-4-Scout-17B-16E-Instruct-VLM` | 32768 | 32768 | 128 | No | Yes | No | Yes |
| `meta-llama/Llama-4-Maverick-17B-128E-Instruct` | 16384 | 24576 | 128 | No | Yes | No | No |
| `meta-llama/Llama-4-Maverick-17B-128E-Instruct-VLM` | 16384 | 16384 | 128 | No | Yes | No | Yes |
| `meta-llama/Llama-3.3-70B-Instruct-Reference` | 24576 | 12288 | 128 | Yes | Yes | No | No |
| `meta-llama/Meta-Llama-3.1-8B-Instruct-Reference` | 131072 | 65536 | 128 | Yes | Yes | No | No |
| `mistralai/Mixtral-8x7B-Instruct-v0.1` | 32768 | 16384 | 128 | Yes | No | No | No |
<!-- END_DOCS_SYNC fine-tuning-models -->

## LoRA Rank

If you don't set `lora_r`, the job uses the model's default rank: 16 for models with a maximum rank
of 16, and 64 for the rest. Setting `lora_r` above the maximum returns an error.

## Full Fine-tuning

Models marked Yes under Full also accept `lora=False`. The rest are LoRA only.

## Function-calling Fine-tuning

Use a model marked Yes under Tools. `openai/gpt-oss-120b`, `openai/gpt-oss-20b`,
`meta-llama/Llama-3.3-70B-Instruct-Reference`, and
`meta-llama/Meta-Llama-3.1-8B-Instruct-Reference` accept only one tool call per assistant message.
A dataset with parallel tool calls fails on them, so split the calls into sequential messages or
choose another model.

## Reasoning Fine-tuning

Use a model marked Yes under Reasoning. Always train these models on data with reasoning traces,
because training without them can degrade the model's reasoning. If your data has no traces, choose a
model marked No.

## VLM Fine-tuning

Use a model marked Yes under Vision. Gemma 4 31B and both Llama 4 models have a separate `-VLM` ID for
image data, and the ID without the suffix is text only.

## DPO/Preference Training

Every model supports DPO. Additional parameters:
- `training_method`: `"dpo"`
- `dpo_beta`: 0.05-0.9 (default 0.1)

## Deployability

Some models can be fine-tuned but not deployed on dedicated model inference. Before training, run
`tg models configs MODEL` and confirm that it lists at least one config. IDs that end in `-Reference`
or `-VLM` return "not found" there, so pass the `de2_parent_model` value that the
`/v1/fine-tunes/models/supported` response gives for the model.

## BYOM (Bring Your Own Model)

Fine-tune any CausalLM model from HuggingFace Hub:

```python
job = client.fine_tuning.create(
    model="Qwen/Qwen3.5-9B",             # Base template (infrastructure config)
    from_hf_model="my-org/my-custom-model",  # Your actual model
    training_file=file_id,
    hf_api_token="hf_xxx",               # Optional, for private repos
)
```

Important: The `model` parameter (base template) should have a similar architecture, size, and
sequence length to the `from_hf_model` for best results.

