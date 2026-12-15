# Together AI: Video

**Together does not currently list serverless video-generation models.** Checked 2026-12-18
against [serverless models](https://docs.together.ai/docs/serverless/models) and
[recommended models](https://docs.together.ai/docs/inference/recommended-models): the Video
catalog section and the recommended video-generation table were removed. Former IDs (Seedance,
Veo, Hailuo, Wan 2.7, PixVerse, Vidu, HappyHorse, FLUX 3, and others) are on the
[deprecations page](https://docs.together.ai/docs/deprecations) with removal date 2026-12-18 and
no dedicated replacement listed. Still images go to `domains/images.md`.

Calls to the old IDs fail with `Unable to access non-serverless model`, `model_not_available`, or
a related endpoint error. Retrying other video IDs from memory will not help.

## What to do

1. Stop and tell the user that serverless video generation is not in the current catalog. Do not
   build a pipeline that cannot run.
2. If the user already has a Together dedicated endpoint or a still-working video model ID, the
   scripts below show the async `videos.create` → poll → download shape.
3. Otherwise ask the user how to proceed. Do not pick another video provider silently.

## Rules (when a video job can run)

- Every request is an **async job**: create, poll to a terminal state, then download. Do not treat
  video like a synchronous image call, and do not end the task while a job you submitted is still
  `queued` or `in_progress`.
- Keyframe and reference-image support are model-specific; check before promising them.
- Set dimensions and duration explicitly rather than relying on defaults.
- HTTP 402 `insufficient balance` is an account problem; switching models will not help.

## Open next

| File | Lines | Contains | Open when |
|---|---|---|---|
| [scripts/video/generate_video.py](scripts/video/generate_video.py) (.ts) | 130 | text-to-video, polling loop, download (defaults use retired model IDs) | the user has a working video model |
| [scripts/video/image_to_video.py](scripts/video/image_to_video.py) | 162 | first/last keyframe control (retired model defaults) | animating an image on a working model |
| [references/video/models.md](references/video/models.md) | 48 | 2026-12-18 removal note and former serverless video IDs | checking a retired ID |
| [references/video/api-reference.md](references/video/api-reference.md) | 328 | create and status fields, job statuses, polling pattern, troubleshooting | a parameter or failure not covered above |

## Docs

- [Videos Overview](https://docs.together.ai/docs/inference/videos/overview)
- [Deprecations](https://docs.together.ai/docs/deprecations)
- [Create Video API](https://docs.together.ai/reference/create-videos)
