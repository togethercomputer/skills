# Together AI: Image and Video Generation

**Serverless inference doesn't offer image or video generation models.** That covers
text-to-image, image editing, text-to-video, and image-to-video. The
[deprecations page](https://docs.together.ai/docs/deprecations) lists the models that were
available.

Hand-offs: image input to a chat model (vision) is `domains/chat-completions.md`. Speech is
`domains/audio.md`.

## What to do

1. Tell the user that serverless inference has no image or video generation models. Do not write
   `client.images.generate(...)` or `client.videos.create(...)` against a serverless model ID, and
   do not try image or video model IDs from memory. Retrying will not help.
2. If the user wants to run an image or video generation model themselves, they can deploy it in
   their own container with dedicated container inference: `domains/dedicated-containers.md`.
   A deployment bills while it runs, so create one only when asked.
3. Otherwise ask the user how to proceed. Do not pick another provider silently.

## Docs

- [Serverless models](https://docs.together.ai/docs/serverless/models#image-and-video-models)
- [Deprecations](https://docs.together.ai/docs/deprecations)
- [Dedicated container inference](https://docs.together.ai/docs/dedicated-container-inference)
- [Image generation in a dedicated container](https://docs.together.ai/docs/dedicated-containers-image)
- [Video generation in a dedicated container](https://docs.together.ai/docs/dedicated-containers-video)
