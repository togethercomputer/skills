#!/usr/bin/env python3
"""
Together AI RAG Pipeline -- Retrieve, Rerank, Generate (SDK 3.x)

Answers questions over a document set without an embedding model, because Together
offers none: BM25 keyword search finds candidates, a chat model reranks them, and a
chat model answers from the best ones.

Keyword search misses passages that share no words with the query. To use a vector
store instead, replace KeywordIndex with any object that has the same search method.

Usage:
    python rag_pipeline.py

Requires:
    uv pip install "together>=3"
    export TOGETHER_API_KEY=your_key
    rerank_with_chat.py in the same directory
"""

import math
import re
from collections import Counter

from together import Together

from rerank_with_chat import rerank

client = Together()

CHAT_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash"

STOPWORDS = set(
    "a an and are as at be by do does for from how in is it of on or that the to what "
    "when where which who why with".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


class KeywordIndex:
    """In-memory BM25 index. For a large corpus, use your search engine or database."""

    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.documents = documents
        self.k1, self.b = k1, b
        self.term_counts = [Counter(tokenize(doc)) for doc in documents]
        self.lengths = [sum(counts.values()) for counts in self.term_counts]
        self.average_length = (sum(self.lengths) / len(documents) if documents else 0) or 1
        self.document_frequency = Counter(t for counts in self.term_counts for t in counts)

    def search(self, query: str, top_k: int = 20) -> list[str]:
        """Return up to top_k documents that share a term with the query, best first."""
        scored = []
        for doc, counts, length in zip(self.documents, self.term_counts, self.lengths):
            score = 0.0
            for term in set(tokenize(query)) & counts.keys():
                df = self.document_frequency[term]
                idf = math.log(1 + (len(self.documents) - df + 0.5) / (df + 0.5))
                tf = counts[term]
                norm = self.k1 * (1 - self.b + self.b * length / self.average_length)
                score += idf * tf * (self.k1 + 1) / (tf + norm)
            if score > 0:
                scored.append((score, doc))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]


def answer(index: KeywordIndex, query: str, top_k: int = 20, top_n: int = 3) -> str:
    """Retrieve top_k candidates, keep the top_n most relevant, and answer from them."""
    candidates = index.search(query, top_k=top_k)
    ranked = [r for r in rerank(query, candidates, top_n=top_n) if r["score"] > 0]
    print(f"Retrieved {len(candidates)}, kept {len(ranked)} after reranking")
    if not ranked:
        return "No relevant documents found."

    context = "\n\n".join(r["document"] for r in ranked)
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Answer the user's question using only the following context. "
                    "If the context doesn't contain enough information, say so.\n\n"
                    f"Context:\n{context}"
                ),
            },
            {"role": "user", "content": query},
        ],
        reasoning={"enabled": False},
        max_tokens=500,
    )
    return response.choices[0].message.content


if __name__ == "__main__":
    knowledge = [
        "Photosynthesis is the process by which green plants convert sunlight into "
        "chemical energy. It takes place primarily in the leaves using chlorophyll.",
        "Photosynthesis was named in 1893 by the botanist Charles Barnes.",
        "Plate tectonics explains earthquakes: stress builds where lithospheric plates "
        "meet, and the ground shakes when a fault slips and releases it.",
        "Earthquakes are measured with seismographs and reported on the moment "
        "magnitude scale.",
        "Animals sometimes behave oddly before earthquakes, but the causes are unclear.",
        "The human immune system has two main components: innate immunity (immediate, "
        "non-specific) and adaptive immunity (delayed, specific to pathogens).",
        "An autoimmune disease occurs when the immune system attacks the body's own cells.",
        "The water cycle describes how water evaporates from surfaces, rises into "
        "the atmosphere, cools and condenses into clouds, and falls as precipitation.",
    ]
    index = KeywordIndex(knowledge)

    for query in [
        "How does photosynthesis work?",
        "What causes earthquakes?",
        "How does the immune system fight disease?",
        "Who won the 1998 World Cup?",
    ]:
        print(f"\nQuery: {query}")
        print(f"Answer: {answer(index, query, top_n=1)}")
