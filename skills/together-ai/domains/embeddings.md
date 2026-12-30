# Together AI: Embeddings, Reranking, and RAG

**Together has no embedding or rerank models to call or deploy.** Reranking and RAG still work with
chat models. Checked 2026-12-29:

- `POST /v1/embeddings` and `POST /v1/rerank` return 404 `Model not found` for the models they used
  to serve, including `BAAI/bge-base-en-v1.5`, `intfloat/multilingual-e5-large-instruct`, and
  `mixedbread-ai/mxbai-rerank-large-v2`.
- The catalog of models you can deploy (`client.models.list_supported()`) has only chat,
  transcription, and audio models.
- v1 dedicated endpoints can't be created or restarted.

Do not retry the 404 or try other embedding or rerank IDs. If a docs page or older example says to
deploy one of these models on a dedicated endpoint, that no longer works.

## What to do

| The user wants | Do this |
|---|---|
| Reranking | Score the documents with a chat model: `scripts/embeddings/rerank_with_chat.py` |
| RAG or question answering over documents | Retrieve without embeddings, rerank, then answer: `scripts/embeddings/rag_pipeline.py` |
| Embeddings, vector search, or semantic similarity | Tell the user Together doesn't offer embedding models, then ask which option below they want. Do not pick a provider silently |
| To call a v1 dedicated endpoint that is already running an embedding or rerank model | It keeps serving. See `references/embeddings/api-reference.md` |

Options when the user needs embeddings:

- Another embedding provider, with reranking and generation on Together.
- Their own embedding model in a container on dedicated container inference
  (`domains/dedicated-containers.md`). Access requires contacting sales, and the container is called
  through its own endpoint, not `/v1/embeddings`.
- No embeddings: keyword search plus reranking, or the whole text in the prompt when it fits the
  chat model's context window.

## Rules

- Rerank only the top results from a search (tens of documents, not the corpus). The model reads
  every document in the request, and you pay for those tokens.
- Shorten long documents to the relevant passage before reranking.
- Check that the reply has one score per document. A JSON schema fixes the shape of the reply, not
  which indexes it contains.
- Turn reasoning off for scoring, on a model that honors the switch
  (`references/chat-completions/reasoning-models.md`).
- Scores are the model's judgment on a 0 to 10 scale. Use them to order documents within one
  request, not to compare across queries.
- With embeddings from any provider, use the same model for indexing and querying.

## Open next

| File | Lines | Contains | Open when |
|---|---|---|---|
| [scripts/embeddings/rerank_with_chat.py](scripts/embeddings/rerank_with_chat.py) (.ts) | 106 | `rerank()` with a chat model and `json_schema` output | reordering search results |
| [scripts/embeddings/rag_pipeline.py](scripts/embeddings/rag_pipeline.py) | 124 | BM25 keyword search, rerank, then a grounded answer; imports `rerank_with_chat.py` | answering questions over documents |
| [references/embeddings/api-reference.md](references/embeddings/api-reference.md) | 95 | `/v1/embeddings` and `/v1/rerank` request and response fields | the user has a running v1 endpoint |

## Docs

- [Rerank](https://docs.together.ai/docs/inference/embeddings/rerank)
- [Structured outputs](https://docs.together.ai/docs/inference/chat/structured-outputs)
- [Migrate from v1 dedicated endpoints](https://docs.together.ai/docs/dedicated-endpoints/migrate-from-v1)
- [Deprecations](https://docs.together.ai/docs/deprecations)
