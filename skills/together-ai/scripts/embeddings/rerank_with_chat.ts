#!/usr/bin/env -S npx tsx
/**
 * Together AI Reranking with a Chat Model
 *
 * Scores each document against a query with a serverless chat model and structured
 * outputs, then sorts by score. Use it to reorder results from any search. Together
 * offers no rerank models, so this replaces a call to /v1/rerank.
 *
 * Usage:
 *   npx tsx rerank_with_chat.ts
 *
 * Requires:
 *   npm install "together-ai@>=1"
 *   export TOGETHER_API_KEY=your_key
 */

import Together from "together-ai";

const client = new Together();

const RERANK_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash";

const SCORES_SCHEMA = {
  type: "object",
  properties: {
    scores: {
      type: "array",
      items: {
        type: "object",
        properties: {
          index: { type: "integer" },
          score: { type: "integer", minimum: 0, maximum: 10 },
        },
        required: ["index", "score"],
        additionalProperties: false,
      },
    },
  },
  required: ["scores"],
  additionalProperties: false,
};

interface RankedDocument {
  index: number;
  score: number;
  document: string;
}

/**
 * Return documents sorted by relevance. Scores are integers from 0 to 10. Tied documents
 * keep their input order, so pass them in the order your search returned them.
 */
async function rerank(
  query: string,
  documents: string[],
  topN: number = documents.length,
): Promise<RankedDocument[]> {
  if (documents.length === 0) return [];

  const numbered = documents.map((doc, i) => `[${i}] ${doc}`).join("\n");
  const response = await client.chat.completions.create({
    model: RERANK_MODEL,
    messages: [
      {
        role: "system",
        content:
          "Score how well each document answers the query, from 0 (irrelevant) to 10 " +
          "(answers it directly). Return exactly one score per document.",
      },
      { role: "user", content: `Query: ${query}\n\nDocuments:\n${numbered}` },
    ],
    response_format: {
      type: "json_schema",
      json_schema: { name: "scores", schema: SCORES_SCHEMA },
    },
    // Scoring needs no reasoning. Not every model honors this switch.
    reasoning: { enabled: false },
    temperature: 0,
  });

  const choice = response.choices[0];
  if (choice.finish_reason === "length") {
    throw new Error("The scores were cut off. Rerank fewer documents per call.");
  }

  // The schema fixes the shape of the reply, not which indexes it contains.
  const parsed = JSON.parse(choice.message!.content!) as {
    scores: { index: number; score: number }[];
  };
  const scores = new Map(parsed.scores.map((s) => [s.index, s.score]));
  if (scores.size !== documents.length || documents.some((_, i) => !scores.has(i))) {
    throw new Error(`Expected ${documents.length} scores, got indexes ${[...scores.keys()]}.`);
  }

  return documents
    .map((document, index) => ({ index, score: scores.get(index)!, document }))
    .sort((a, b) => b.score - a.score)
    .slice(0, topN);
}

async function main(): Promise<void> {
  const query = "What animals can I find near Peru?";
  const documents = [
    "The giant panda is a bear species endemic to China.",
    "The llama is a domesticated South American camelid.",
    "The wild Bactrian camel is endemic to Northwest China and southwestern Mongolia.",
    "The guanaco is a wild South American camelid closely related to the llama.",
  ];

  console.log(`Query: ${query}`);
  for (const result of await rerank(query, documents, 2)) {
    console.log(`  [${result.score}] ${result.document}`);
  }
}

main();
