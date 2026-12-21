# Video Generation Models Reference

## Serverless status

As of 2026-12-18 the [serverless catalog](https://docs.together.ai/docs/serverless/models) has no
Video models section, and
[recommended models](https://docs.together.ai/docs/inference/recommended-models) no longer lists
text-to-video or image-to-video picks. Treat the runtime response and the
[deprecations page](https://docs.together.ai/docs/deprecations) as the source of truth. Do not
retry retired IDs from memory.

The Videos API (`videos.create` / `videos.retrieve`) still documents the async job shape for any
model that remains reachable. Parameter details live in [api-reference.md](api-reference.md).

## Former serverless video models (removed 2026-12-18)

These IDs were removed from the serverless catalog with removal date 2026-12-18 and no dedicated
replacement listed on the deprecations page:

| Organization | Model | API String |
|-------------|-------|-----------|
| MiniMax | Hailuo 02 | `minimax/hailuo-02` |
| MiniMax | Video 01 Director | `minimax/video-01-director` |
| MiniMax | MiniMax H3 | `MiniMaxAI/MiniMax-H3` |
| ByteDance | Seedance 1.0 Pro | `ByteDance/Seedance-1.0-pro` |
| ByteDance | Seedance 1.0 Lite | `ByteDance/Seedance-1.0-lite` |
| ByteDance | Seedance 2.5 | `ByteDance/Seedance-2.5` |
| ByteDance | Seedance 2.0 | `ByteDance/Seedance-2.0` |
| PixVerse | PixVerse v5 | `pixverse/pixverse-v5` |
| PixVerse | PixVerse v5.6 | `pixverse/pixverse-v5.6` |
| PixVerse | PixVerse v6 | `pixverse/pixverse-v6` |
| Vidu | Vidu Q1 | `vidu/vidu-q1` |
| Vidu | Vidu Q3 | `vidu/vidu-q3` |
| Vidu | Vidu Q3 Turbo | `vidu/vidu-q3-turbo` |
| Google | Veo 3.1 | `google/veo-3.1` |
| Google | Veo 3.1 Lite | `google/veo-3.1-lite` |
| Black Forest Labs | FLUX 3 | `black-forest-labs/FLUX-3` |
| Wan-AI | Wan 2.7 T2V | `Wan-AI/wan2.7-t2v` |
| Wan-AI | Wan 2.7 I2V | `Wan-AI/wan2.7-i2v` |
| Wan-AI | Wan 2.7 R2V | `Wan-AI/wan2.7-r2v` |
| Wan-AI | Wan 2.7 Video Edit | `Wan-AI/wan2.7-videoedit` |
| Alibaba | HappyHorse 1.1 T2V | `alibaba/happyhorse-1.1-t2v` |
| Alibaba | HappyHorse 1.1 I2V | `alibaba/happyhorse-1.1-i2v` |
| Alibaba | HappyHorse 1.1 R2V | `alibaba/happyhorse-1.1-r2v` |
| Alibaba | HappyHorse 1.0 T2V | `alibaba/happyhorse-1.0-t2v` |
| Alibaba | HappyHorse 1.0 I2V | `alibaba/happyhorse-1.0-i2v` |
| Alibaba | HappyHorse 1.0 R2V | `alibaba/happyhorse-1.0-r2v` |
| HappyHorse | HappyHorse 1.0 T2V | `HappyHorse/HappyHorse-1.0-T2V` |
