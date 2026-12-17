# Together AI: Images

**Serverless inference doesn't offer image generation or editing models.** That covers
text-to-image, image editing (Kontext), and reference-image workflows. The
[deprecations page](https://docs.together.ai/docs/deprecations) lists the models that were
available (removal date 2026-12-18). Motion goes to `domains/video.md`.

Calls to old image model IDs fail with `Unable to access non-serverless model`,
`model_not_available`, or a related endpoint error. OpenAI-compatible `images.generate` is not
supported on serverless. Retrying, or trying other image IDs from memory, will not help.

## What to do

1. Tell the user that serverless inference has no image generation models. Do not write
   `client.images.generate(...)` against a serverless model ID.
2. If the user wants to run an image generation model themselves, they can deploy it in their own
   container with dedicated container inference: `domains/dedicated-containers.md`. See the
   [FLUX.2 dedicated-container example](https://docs.together.ai/docs/dedicated-containers-image).
   A deployment bills while it runs, so create one only when asked.
3. Otherwise ask the user how to proceed. Do not pick another provider silently.
4. Vision (image *input* to a chat model) still works: `domains/chat-completions.md`.

## Open next

| File | Lines | Contains | Open when |
|---|---|---|---|
| [references/images/models.md](references/images/models.md) | 24 | empty serverless catalog note and former image model IDs | checking a retired ID |
| [references/images/api-reference.md](references/images/api-reference.md) | 15 | note that `/v1/images/generations` has no serverless models | someone asks about the old images API |

## Docs

- [Image and video models](https://docs.together.ai/docs/serverless/models#image-and-video-models)
- [Deprecations](https://docs.together.ai/docs/deprecations)
- [Dedicated container inference](https://docs.together.ai/docs/dedicated-container-inference)
- [Image generation in a dedicated container](https://docs.together.ai/docs/dedicated-containers-image)
