"""Tests for sync_docs_tables.py and update_line_counts.py.

Usage:
    python -m unittest discover -s scripts
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import sync_docs_tables as sync
from update_line_counts import refresh

FT_PAGE = """
## LoRA fine-tuning

| API ID | Context (SFT) | Context (DPO) | Max LoRA rank |
| --- | --- | --- | --- |
| `a/One` | 10 | 5 | 64 |
| `b/Two` | 20 | 8 | 16 |

## Full fine-tuning

| API ID |
| --- |
| `a/One` |
"""
CAPABILITY_PAGE = "## Supported models\n\n| API ID |\n| --- |\n| `b/Two` |\n"
SERVERLESS_PAGE = """
## Chat models

| API model string |
| :-- |
| a/Live |
"""
DEPRECATIONS_PAGE = r"""
## Scheduled deprecations

| Removal date | Model | Recommended replacement | Supported by on-demand dedicated endpoints |
| :-- | :-- | :-- | :-- |
| 2030-02-01 | `a/Later` | | No |
| 2030-02-01 | `a/Relisted` | | No |
| 2029-12-01 | `a/Gone` | `a/Live` | No |

### Inference

| Removal date | Model | Supported by on-demand dedicated endpoints |
| :-- | :-- | :-- |
| 2029-12-02 | `a/Gone` | No |
| 2029-06-01 | `a/Dedicated` | Yes |
| 2028-01-01 | `a/Relisted` | No |
| 2028-01-01 | `a/Live` | No |

### Fine-tuning

| Removal date | Model | Suggested replacement |
| :-- | :-- | :-- |
| 2029-06-01 | `b/Old` | `b/Two` |
"""


class DocsCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.skill = self.root / "skill"
        for page, text in {
            sync.FT_MODELS: FT_PAGE,
            sync.FT_TOOLS: CAPABILITY_PAGE,
            sync.FT_REASONING: CAPABILITY_PAGE,
            sync.FT_VISION: CAPABILITY_PAGE,
            sync.SERVERLESS: SERVERLESS_PAGE,
            sync.DEPRECATIONS: DEPRECATIONS_PAGE,
        }.items():
            self.write_page(page, text)
        self.docs = sync.Docs(self.root)

    def write_page(self, page: str, text: str) -> None:
        self.write(self.root / f"{page}.mdx", text)

    @staticmethod
    def write(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class ParseTables(unittest.TestCase):
    def test_reads_escapes_links_and_block_quotes(self) -> None:
        text = (
            "## **Prices**\n\n> | Model | Price |\n> | :-- | --: |\n"
            "> | [**One**](/one) | \\$1.00 |\n> | a \\| b | - |\n"
        )
        (table,) = sync.parse_tables(text)
        self.assertEqual(table.heading, "Prices")
        self.assertEqual(table.rows, [{"Model": "One", "Price": "$1.00"}, {"Model": "a | b", "Price": "-"}])

    def test_skips_code_fences(self) -> None:
        self.assertEqual(sync.parse_tables("```\n# x\n| A |\n| --- |\n| 1 |\n```\n"), [])

    def test_rejects_a_misaligned_row(self) -> None:
        with self.assertRaises(sync.SyncError):
            sync.parse_tables("| A | B |\n| --- | --- |\n| 1 |\n")


class BuildTables(DocsCase):
    def test_fine_tuning_capabilities(self) -> None:
        rows = sync.fine_tuning_table(self.docs).splitlines()[2:]
        self.assertEqual(
            rows,
            ["| `a/One` | 10 | 5 | 64 | Yes | No | No | No |", "| `b/Two` | 20 | 8 | 16 | No | Yes | Yes | Yes |"],
        )

    def test_capability_page_must_match_the_model_list(self) -> None:
        self.write_page(sync.FT_VISION, CAPABILITY_PAGE.replace("b/Two", "b/Three"))
        with self.assertRaisesRegex(sync.SyncError, "b/Three"):
            sync.fine_tuning_table(self.docs)

    def test_missing_column_fails(self) -> None:
        with self.assertRaisesRegex(sync.SyncError, "Organization"):
            sync.chat_table(self.docs)

    def test_prices(self) -> None:
        self.assertEqual(sync.price_pair("$0.30", "$1.20"), "0.30 / 1.20")
        self.assertEqual(sync.price_pair("Free", "Free"), "free")


class ReplaceBlock(unittest.TestCase):
    block = sync.Block("t", "f.md", "docs/x", lambda docs: "")

    def page(self, rows: int) -> str:
        table = sync.markdown_table(["A"], [["1"]] * rows)
        return f"before\n<!-- BEGIN_DOCS_SYNC t -->\n{table}\n<!-- END_DOCS_SYNC t -->\nafter\n"

    def test_keeps_surrounding_text_and_is_stable(self) -> None:
        table = sync.markdown_table(["A"], [["2"]] * 4)
        once = sync.replace_block(self.page(4), self.block, table)
        self.assertTrue(once.startswith("before\n<!-- BEGIN") and once.endswith("-->\nafter\n"))
        self.assertIn("| 2 |", once)
        self.assertEqual(sync.replace_block(once, self.block, table), once)

    def test_refuses_to_lose_most_rows(self) -> None:
        with self.assertRaisesRegex(sync.SyncError, "10 rows to 4"):
            sync.replace_block(self.page(10), self.block, sync.markdown_table(["A"], [["1"]] * 4))
        sync.replace_block(self.page(10), self.block, sync.markdown_table(["A"], [["1"]] * 5))

    def test_missing_markers_fail(self) -> None:
        with self.assertRaises(sync.SyncError):
            sync.replace_block("no markers", self.block, "")


class FindRetired(DocsCase):
    def find(self, path: str, text: str) -> dict[str, dict[str, sync.Retired]]:
        self.write(self.skill / path, text)
        return sync.find_retired(self.docs, self.skill, "2030-01-01")

    def test_reports_a_removed_model_with_its_replacement(self) -> None:
        found = self.find("scripts/chat/x.py", 'model="a/Gone"')
        self.assertEqual(found["serverless"]["a/Gone"].replacement, "a/Live")
        self.assertEqual(found["serverless"]["a/Gone"].files, ["scripts/chat/x.py"])

    def test_ignores_models_that_still_work(self) -> None:
        self.assertEqual(self.find("domains/chat.md", "a/Live a/Later a/Relisted"), {})

    def test_ignores_longer_ids_urls_and_removal_notes(self) -> None:
        text = "a/Gone-v2 a/Gone.5 hf.co/a/Gone\n| `a/Gone` | 2029-12-01 |\n`a/Gone` was removed.\n"
        self.assertEqual(self.find("domains/chat.md", text), {})
        self.assertIn("serverless", self.find("domains/chat.md", "Use a/Gone."))

    def test_dedicated_files_can_use_models_that_left_serverless(self) -> None:
        self.assertEqual(self.find("domains/dedicated-model-inference.md", "a/Dedicated"), {})
        self.assertIn("serverless", self.find("domains/chat.md", "a/Dedicated"))

    def test_fine_tuning_files_use_the_fine_tuning_list(self) -> None:
        found = self.find("scripts/fine-tuning/x.py", "b/Old a/Gone")
        self.assertEqual(list(found), ["fine-tuning"])
        self.assertEqual(list(found["fine-tuning"]), ["b/Old"])


class LineCounts(unittest.TestCase):
    def test_only_updates_stale_counts(self) -> None:
        guide = "| [a](a) | 100 | x |\n| [b](b) | 100 | x |\n| [c](c) | 100 | x |\n"
        counts = {"a": 109, "b": 150}
        self.assertEqual(
            refresh(guide, counts.get),
            "| [a](a) | 100 | x |\n| [b](b) | 150 | x |\n| [c](c) | 100 | x |\n",
        )


if __name__ == "__main__":
    unittest.main()
