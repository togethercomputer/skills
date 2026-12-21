# Image Generation Models Reference
## Contents

- [Serverless status](#serverless-status)
- [Former serverless image models (removed 2026-12-18)](#former-serverless-image-models-removed-2026-12-18)

## Serverless status

As of 2026-12-18 the [serverless catalog](https://docs.together.ai/docs/serverless/models) has no
Image models section, and
[recommended models](https://docs.together.ai/docs/inference/recommended-models) no longer lists
text-to-image or image-to-image picks. Treat the runtime response and the
[deprecations page](https://docs.together.ai/docs/deprecations) as the source of truth. Do not
retry retired IDs from memory.

The Images API (`images.generate`) still exists for dedicated endpoints that serve an image
model. Parameter and editing details live in [api-reference.md](api-reference.md).

## Former serverless image models (removed 2026-12-18)

These IDs were removed from the serverless catalog with removal date 2026-12-18 and no dedicated
replacement listed on the deprecations page:

| Organization | Model | API String |
|-------------|-------|-----------|
| OpenAI | GPT Image 2 | `openai/gpt-image-2` |
| OpenAI | GPT Image 1.5 | `openai/gpt-image-1.5` |
| Google | Flash Image 2.5 | `google/flash-image-2.5` |
| Google | Gemini 3 Pro Image | `google/gemini-3-pro-image` |
| Google | Gemini 3.1 Flash Image | `google/flash-image-3.1` |
| Google | Gemini 3.1 Flash-Lite Image | `google/flash-image-3.1-lite` |
| Black Forest Labs | FLUX.2 [pro] | `black-forest-labs/FLUX.2-pro` |
| Black Forest Labs | FLUX.2 [dev] | `black-forest-labs/FLUX.2-dev` |
| Black Forest Labs | FLUX.2 [flex] | `black-forest-labs/FLUX.2-flex` |
| Black Forest Labs | FLUX.2 [max] | `black-forest-labs/FLUX.2-max` |
| Black Forest Labs | FLUX1.1 [pro] | `black-forest-labs/FLUX.1.1-pro` |
| Black Forest Labs | FLUX.1 Kontext [pro] | `black-forest-labs/FLUX.1-kontext-pro` |
| Black Forest Labs | FLUX.1 Kontext [max] | `black-forest-labs/FLUX.1-kontext-max` |
| ByteDance | Seedream 5.0 Lite | `ByteDance/Seedream-5.0-lite` |
| ByteDance | Seedream 4.0 | `ByteDance-Seed/Seedream-4.0` |
| ByteDance | Seedream 3.0 | `ByteDance-Seed/Seedream-3.0` |
| Qwen | Qwen Image 2.0 Pro | `Qwen/Qwen-Image-2.0-Pro` |
| Qwen | Qwen Image 2.0 | `Qwen/Qwen-Image-2.0` |
| Qwen | Qwen Image | `Qwen/Qwen-Image` |
| Wan-AI | Wan 2.6 Image | `Wan-AI/Wan2.6-image` |
| Ideogram | Ideogram 4.0 | `ideogram/ideogram-4.0` |
| Ideogram | Ideogram 3.0 | `ideogram/ideogram-3.0` |
| Pruna AI | P-Image-Ideogram | `prunaai/p-image-ideogram` |
| RunDiffusion | Juggernaut Pro Flux | `RunDiffusion/Juggernaut-pro-flux` |
| RunDiffusion | Juggernaut Lightning Flux | `Rundiffusion/Juggernaut-Lightning-Flux` |
| Stability AI | SD XL | `stabilityai/stable-diffusion-xl-base-1.0` |
