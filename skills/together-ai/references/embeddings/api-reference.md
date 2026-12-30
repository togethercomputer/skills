# Embeddings and Rerank API Reference

These APIs work only with a v1 dedicated endpoint that is already running an embedding or rerank
model. No such model can be called or deployed otherwise (checked 2026-12-29), and a stopped v1
endpoint can't be restarted. For everything else, see `domains/embeddings.md`.

## Contents

- [Find a running endpoint](#find-a-running-endpoint)
- [Create embeddings](#create-embeddings)
- [Rerank documents](#rerank-documents)

## Find a running endpoint

```bash
curl -s "https://api.together.ai/v1/endpoints?type=dedicated&mine=true" \
  -H "Authorization: Bearer $TOGETHER_API_KEY"
```

Use an entry whose `state` is `STARTED`, and pass its `name` as `model` below. If there is none, stop
here.

## Create embeddings

`POST https://api.together.ai/v1/embeddings`

```python
from together import Together

client = Together()

response = client.embeddings.create(
    model="your-endpoint-name",
    input=["First document", "Second document"],
)
vectors = [item.embedding for item in response.data]
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `model` | string | Yes | Name of the running endpoint |
| `input` | string or string[] | Yes | Text or texts to embed |

```json
{
  "object": "list",
  "model": "your-endpoint-name",
  "data": [
    {"object": "embedding", "embedding": [0.0023, -0.0142, 0.0381], "index": 0}
  ]
}
```

## Rerank documents

`POST https://api.together.ai/v1/rerank`

```python
from together import Together

client = Together()

documents = ["First document", "Second document"]
response = client.rerank.create(
    model="your-endpoint-name",
    query="Search query",
    documents=documents,
    top_n=2,
)
for result in response.results:
    print(result.relevance_score, documents[result.index])
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `model` | string | Yes | Name of the running endpoint |
| `query` | string | Yes | Search query |
| `documents` | string[] or object[] | Yes | Documents to rerank |
| `top_n` | integer | No | Return only the top N results |
| `return_documents` | boolean | No | Include each document in the response |
| `rank_fields` | string[] | No | Fields to rank by when documents are JSON objects |

```json
{
  "object": "rerank",
  "id": "rerank-abc123",
  "model": "your-endpoint-name",
  "results": [
    {"index": 0, "relevance_score": 0.9823, "document": {"text": "First document"}}
  ],
  "usage": {"prompt_tokens": 150, "total_tokens": 150}
}
```

`document` is present only when `return_documents` is `true`.
