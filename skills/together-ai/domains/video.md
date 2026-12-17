# Together AI: Video

**Serverless inference doesn't offer video generation models.** That covers text-to-video,
image-to-video, and keyframe workflows. The
[deprecations page](https://docs.together.ai/docs/deprecations) lists the models that were
available (removal date 2026-12-18). Still images go to `domains/images.md`.

Calls to old video model IDs fail with `Unable to access non-serverless model`,
`model_not_available`, or a related endpoint error. Retrying, or trying other video IDs from
memory, will not help.

## What to do

1. Tell the user that serverless inference has no video generation models. Do not write
   `client.videos.create(...)` against a serverless model ID, and do not start an async video job
   that cannot complete on serverless.
2. If the user wants to run a video generation model themselves, they can deploy it in their own
   container with dedicated container inference: `domains/dedicated-containers.md`. See the
   [Wan dedicated-container example](https://docs.together.ai/docs/dedicated-containers-video).
   A deployment bills while it runs, so create one only when asked.
3. Otherwise ask the user how to proceed. Do not pick another provider silently.
4. Video *understanding* (passing a video URL into a vision chat model) still works:
   `domains/chat-completions.md`.

## Open next

| File | Lines | Contains | Open when |
|---|---|---|---|
| [references/video/models.md](references/video/models.md) | 25 | empty serverless catalog note and former video model IDs | checking a retired ID |
| [references/video/api-reference.md](references/video/api-reference.md) | 15 | note that `/v2/videos` has no serverless models | someone asks about the old videos API |

## Docs

- [Image and video models](https://docs.together.ai/docs/serverless/models#image-and-video-models)
- [Deprecations](https://docs.together.ai/docs/deprecations)
- [Dedicated container inference](https://docs.together.ai/docs/dedicated-container-inference)
- [Video generation in a dedicated container](https://docs.together.ai/docs/dedicated-containers-video)
