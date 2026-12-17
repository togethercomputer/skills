# Image Generation Models Reference

**Serverless inference doesn't offer image generation models.** Checked against
[serverless models](https://docs.together.ai/docs/serverless/models#image-and-video-models) after
mintlify-docs#2109 (DX-1360). The former catalog was removed on 2026-12-18; see
[deprecations](https://docs.together.ai/docs/deprecations). To run an image model yourself, use
[dedicated container inference](https://docs.together.ai/docs/dedicated-containers-image).

## Former serverless image model IDs (removed 2026-12-18)

These IDs are not available on serverless and have no dedicated-endpoint replacement listed:

| Organization | Former API string |
|---|---|
| OpenAI | `openai/gpt-image-2`, `openai/gpt-image-1.5` |
| Google | `google/flash-image-2.5`, `google/gemini-3-pro-image`, `google/flash-image-3.1`, `google/flash-image-3.1-lite` |
| Black Forest Labs | `black-forest-labs/FLUX.2-pro`, `FLUX.2-dev`, `FLUX.2-flex`, `FLUX.2-max`, `FLUX.1.1-pro`, `FLUX.1-kontext-pro`, `FLUX.1-kontext-max` |
| ByteDance | `ByteDance/Seedream-5.0-lite`, `ByteDance-Seed/Seedream-4.0`, `ByteDance-Seed/Seedream-3.0` |
| Qwen | `Qwen/Qwen-Image`, `Qwen/Qwen-Image-2.0`, `Qwen/Qwen-Image-2.0-Pro` |
| Wan-AI | `Wan-AI/Wan2.6-image` |
| Ideogram | `ideogram/ideogram-4.0`, `ideogram/ideogram-3.0` |
| Other | `prunaai/p-image-ideogram`, `RunDiffusion/Juggernaut-pro-flux`, `Rundiffusion/Juggernaut-Lightning-Flux`, `stabilityai/stable-diffusion-xl-base-1.0` |

Do not retry these IDs. For image *input* to a chat model, see `domains/chat-completions.md`.
