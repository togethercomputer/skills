# Images API Reference

**Serverless image generation is not available.** Docs pages for image generation were removed in
mintlify-docs#2109 (DX-1360). `POST /v1/images/generations` remains in the OpenAPI surface without
a reference page while no serverless image models are listed; OpenAI-compatible `images.generate`
is marked not supported.

## What to use instead

- Run an image model in your own container:
  [dedicated containers — image](https://docs.together.ai/docs/dedicated-containers-image)
- Image *input* to a chat / vision model: `domains/chat-completions.md`
- Former model IDs: [references/images/models.md](references/images/models.md)

Do not call `client.images.generate(...)` against a serverless catalog ID.
