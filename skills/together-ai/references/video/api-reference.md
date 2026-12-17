# Videos API Reference

**Serverless video generation is not available.** Docs pages for video generation were removed in
mintlify-docs#2109 (DX-1360). `POST /v2/videos` and `GET /v2/videos/{id}` remain in the OpenAPI
surface without reference pages while no serverless video models are listed.

## What to use instead

- Run a video model in your own container:
  [dedicated containers — video](https://docs.together.ai/docs/dedicated-containers-video)
- Video *understanding* via a vision chat model: `domains/chat-completions.md`
- Former model IDs: [references/video/models.md](references/video/models.md)

Do not call `client.videos.create(...)` against a serverless catalog ID, and do not poll a video
job that cannot complete on serverless.
