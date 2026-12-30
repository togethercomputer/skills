#!/usr/bin/env python3
"""
Together AI Reranking with a Chat Model (SDK 3.x)

Scores each document against a query with a serverless chat model and structured
outputs, then sorts by score. Use it to reorder results from any search. Together
offers no rerank models, so this replaces a call to /v1/rerank.

Usage:
    python rerank_with_chat.py

Requires:
    uv pip install "together>=3"
    export TOGETHER_API_KEY=your_key
"""

import json

from together import Together

client = Together()

RERANK_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash"

SCORES_SCHEMA = {
    "type": "object",
    "properties": {
        "scores": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "score": {"type": "integer", "minimum": 0, "maximum": 10},
                },
                "required": ["index", "score"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["scores"],
    "additionalProperties": False,
}


def rerank(
    query: str,
    documents: list[str],
    top_n: int | None = None,
    model: str = RERANK_MODEL,
) -> list[dict]:
    """Return documents sorted by relevance, each as {index, score, document}.

    Scores are integers from 0 to 10. Tied documents keep their input order, so pass
    them in the order your search returned them.
    """
    if not documents:
        return []

    numbered = "\n".join(f"[{i}] {doc}" for i, doc in enumerate(documents))
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Score how well each document answers the query, from 0 (irrelevant) "
                    "to 10 (answers it directly). Return exactly one score per document."
                ),
            },
            {"role": "user", "content": f"Query: {query}\n\nDocuments:\n{numbered}"},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "scores", "schema": SCORES_SCHEMA},
        },
        # Scoring needs no reasoning. Not every model honors this switch.
        reasoning={"enabled": False},
        temperature=0,
    )

    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise RuntimeError("The scores were cut off. Rerank fewer documents per call.")

    # The schema fixes the shape of the reply, not which indexes it contains.
    scores = {s["index"]: s["score"] for s in json.loads(choice.message.content)["scores"]}
    if set(scores) != set(range(len(documents))):
        raise RuntimeError(f"Expected {len(documents)} scores, got indexes {sorted(scores)}.")

    order = sorted(range(len(documents)), key=lambda i: scores[i], reverse=True)
    return [{"index": i, "score": scores[i], "document": documents[i]} for i in order[:top_n]]


if __name__ == "__main__":
    query = "What animals can I find near Peru?"
    documents = [
        "The giant panda is a bear species endemic to China.",
        "The llama is a domesticated South American camelid.",
        "The wild Bactrian camel is endemic to Northwest China and southwestern Mongolia.",
        "The guanaco is a wild South American camelid closely related to the llama.",
    ]

    print(f"Query: {query}")
    for result in rerank(query, documents, top_n=2):
        print(f"  [{result['score']:>2}] {result['document']}")
