# Video Generation Models Reference

**Serverless inference doesn't offer video generation models.** Checked against
[serverless models](https://docs.together.ai/docs/serverless/models#image-and-video-models) after
mintlify-docs#2109 (DX-1360). The former catalog was removed on 2026-12-18; see
[deprecations](https://docs.together.ai/docs/deprecations). To run a video model yourself, use
[dedicated container inference](https://docs.together.ai/docs/dedicated-containers-video).

## Former serverless video model IDs (removed 2026-12-18)

These IDs are not available on serverless and have no dedicated-endpoint replacement listed:

| Organization | Former API string |
|---|---|
| MiniMax | `minimax/hailuo-02`, `minimax/video-01-director`, `MiniMaxAI/MiniMax-H3` |
| ByteDance | `ByteDance/Seedance-2.5`, `ByteDance/Seedance-2.0`, `ByteDance/Seedance-1.0-pro`, `ByteDance/Seedance-1.0-lite` |
| Google | `google/veo-3.1`, `google/veo-3.1-lite` |
| Wan-AI | `Wan-AI/wan2.7-t2v`, `Wan-AI/wan2.7-i2v`, `Wan-AI/wan2.7-r2v`, `Wan-AI/wan2.7-videoedit` |
| Alibaba | `alibaba/happyhorse-1.1-t2v`, `alibaba/happyhorse-1.1-i2v`, `alibaba/happyhorse-1.1-r2v`, `alibaba/happyhorse-1.0-video-edit` |
| PixVerse | `pixverse/pixverse-v6`, `pixverse/pixverse-v5.6`, `pixverse/pixverse-v5` |
| Vidu | `vidu/vidu-q3`, `vidu/vidu-q3-turbo`, `vidu/vidu-q1` |
| Other | `black-forest-labs/FLUX-3`, `prunaai/p-video-animate`, `prunaai/p-video-replace` |

Do not retry these IDs. For video *understanding* via a vision chat model, see
`domains/chat-completions.md`.
