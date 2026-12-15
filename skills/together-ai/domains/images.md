# Together AI: Images

**Together does not currently list serverless image-generation models.** Checked 2026-12-18
against [serverless models](https://docs.together.ai/docs/serverless/models) and
[recommended models](https://docs.together.ai/docs/inference/recommended-models): the Image
catalog section and the recommended image-generation table were removed. The models that were
there (FLUX, GPT Image, Flash Image, Seedream, Ideogram, and others) are on the
[deprecations page](https://docs.together.ai/docs/deprecations) with removal date 2026-12-18 and
no dedicated replacement listed. Motion goes to `domains/video.md`.

Calls to the old IDs fail with `Unable to access non-serverless model`, `model_not_available`, or
a related endpoint error. Retrying, or trying other image IDs from memory, will not help.

## What to do

1. Stop and tell the user that serverless image generation is not in the current catalog. Do not
   build a pipeline that cannot run, and do not loop on the errors above.
2. If the user already has a Together dedicated endpoint serving an image model, the scripts
   below show the `images.generate` request shape against that endpoint string.
3. Otherwise ask the user how to proceed. Do not pick a third-party image provider silently.
4. Vision (image *input* to a chat model) still works: `domains/chat-completions.md`.

## Rules (when an image endpoint exists)

- **Saved files must match their bytes.** `output_format` defaults to `"jpeg"`; pass
  `output_format="png"` when PNG is required, or save with the extension of the actual bytes. The
  scripts' `save_image_bytes` does this.
- **Some parameters are not SDK arguments.** The Python SDK rejects `aspect_ratio` and
  `prompt_upsampling` as keywords (`TypeError`); pass them in `extra_body={...}`.
- A 403 `third_party_data_sharing_blocked` means the organization must enable third-party data
  sharing for a partner-hosted model.
- Set `seed` when the user needs reproducible output.

## Open next

| File | Lines | Contains | Open when |
|---|---|---|---|
| [scripts/images/generate_image.py](scripts/images/generate_image.py) (.ts) | 164 | text-to-image, variations, base64 save, format-safe saving (defaults use retired FLUX IDs) | the user has an image endpoint |
| [scripts/images/kontext_editing.py](scripts/images/kontext_editing.py) | 198 | edit-by-aspect-ratio and generate-then-edit patterns (retired Kontext IDs) | editing on a dedicated image endpoint |
| [references/images/models.md](references/images/models.md) | 51 | 2026-12-18 removal note and former serverless image IDs | checking a retired ID or historical feature notes |
| [references/images/api-reference.md](references/images/api-reference.md) | 302 | parameters, reference images, steps and dimension guides, troubleshooting | a parameter or error not covered above |

## Docs

- [Images overview](https://docs.together.ai/docs/inference/images/overview)
- [Image parameters](https://docs.together.ai/docs/inference/images/parameters)
- [Reference images](https://docs.together.ai/docs/inference/images/reference-images)
- [Deprecations](https://docs.together.ai/docs/deprecations)
- [Images API](https://docs.together.ai/reference/post-images-generations)
