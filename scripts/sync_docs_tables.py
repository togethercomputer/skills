#!/usr/bin/env python3
"""Rebuild the skill's model tables from the Together AI docs, and list retired model IDs.

Usage:
    python scripts/sync_docs_tables.py                       # Read docs.together.ai
    python scripts/sync_docs_tables.py --docs-dir ../docs    # Read a docs repo checkout
    python scripts/sync_docs_tables.py --check               # Report drift, write nothing
    python scripts/sync_docs_tables.py --report report.md    # Also save the report as Markdown

Each generated table sits between BEGIN_DOCS_SYNC and END_DOCS_SYNC comments. Everything
outside those comments is hand-written and left alone. To add a table, put a pair of markers in
the reference file and add a Block to BLOCKS.

The retired-model list is a report, not an edit: replacing a model can change an example's
behavior, so a person picks the replacement.

Exit codes: 0 when everything is in sync or was written, 1 when a table couldn't be built, or
when --check finds a table out of date.
"""
from __future__ import annotations

import argparse
import datetime
import re
import sys
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "together-ai"
DOCS_URL = "https://docs.together.ai"

SERVERLESS = "docs/serverless/models"
RECOMMENDED = "docs/inference/recommended-models"
DEPRECATIONS = "docs/deprecations"
FT_MODELS = "docs/fine-tuning/supported-models"
FT_TOOLS = "docs/fine-tuning/function-calling"
FT_REASONING = "docs/fine-tuning/reasoning"
FT_VISION = "docs/fine-tuning/vision"

FENCE_RE = re.compile(r"^(```|~~~)")
HEADING_RE = re.compile(r"^#{2,}\s+(.*)$")
SEPARATOR_RE = re.compile(r"^:?-+:?$")
MODEL_ID_RE = re.compile(r"^[\w.-]+/[\w.-]+$")
# A line that dates or describes a removal names the retired model on purpose.
REMOVAL_NOTE_RE = re.compile(
    r"\b(removed|retired?s?|deprecated|no longer|left (the )?serverless)\b|\b20\d\d-\d\d-\d\d\b",
    re.IGNORECASE,
)


class SyncError(Exception):
    """The docs or the skill don't have the shape this script expects."""


# --- Reading the docs -------------------------------------------------------


@dataclass
class Table:
    heading: str
    columns: list[str]
    rows: list[dict[str, str]]


def clean_cell(cell: str) -> str:
    """Reduce a Markdown cell to its text: no bold, code, link, or escape syntax."""
    cell = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell.strip())
    cell = cell.replace("**", "").replace("`", "")
    return re.sub(r"\\([^\w\s])", r"\1", cell).strip()


def split_row(line: str) -> list[str]:
    return [clean_cell(cell) for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def parse_tables(text: str) -> list[Table]:
    """Find every pipe table with the heading above it, skipping code fences.

    Published pages render an accordion as a block quote, so a leading ">" is dropped.
    """
    tables: list[Table] = []
    heading = ""
    in_fence = False
    current: Table | None = None
    previous = ""
    for raw in text.splitlines():
        line = re.sub(r"^\s*(>\s?)?", "", raw).rstrip()
        if FENCE_RE.match(line):
            in_fence = not in_fence
        if in_fence or not line.startswith("|"):
            current = None
            if not in_fence and (match := HEADING_RE.match(line)):
                heading = clean_cell(match.group(1))
            previous = line
            continue
        cells = split_row(line)
        if current is not None:
            if len(cells) != len(current.columns):
                raise SyncError(f'a row under "{heading}" has {len(cells)} cells, expected {len(current.columns)}')
            current.rows.append(dict(zip(current.columns, cells)))
        elif previous.startswith("|") and all(SEPARATOR_RE.match(cell) for cell in cells):
            current = Table(heading, split_row(previous), [])
            tables.append(current)
        previous = line
    return tables


class Docs:
    """Pages from a docs repo checkout, or from the published site."""

    def __init__(self, docs_dir: Path | None = None) -> None:
        self.docs_dir = docs_dir
        self._tables: dict[str, list[Table]] = {}

    def _read(self, page: str) -> str:
        try:
            if self.docs_dir is not None:
                return (self.docs_dir / f"{page}.mdx").read_text(encoding="utf-8")
            request = urllib.request.Request(
                f"{DOCS_URL}/{page}.md", headers={"User-Agent": "sync-docs-tables"}
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8")
        except OSError as exc:
            raise SyncError(f"can't read {page}: {exc}") from exc

    def tables(self, page: str) -> list[Table]:
        if page not in self._tables:
            self._tables[page] = parse_tables(self._read(page))
        return self._tables[page]

    def rows(self, page: str, heading: str, *columns: str) -> list[dict[str, str]]:
        """Rows of the first table under a heading. Fails if the table or a column is gone."""
        for table in self.tables(page):
            if table.heading == heading:
                if missing := [column for column in columns if column not in table.columns]:
                    raise SyncError(f'{page}, "{heading}": no column named {", ".join(missing)}')
                if not table.rows:
                    raise SyncError(f'{page}, "{heading}": the table is empty')
                return table.rows
        raise SyncError(f'{page}: no table under "{heading}"')


# --- Building the skill's tables --------------------------------------------


def markdown_table(columns: list[str], rows: list[list[str]]) -> str:
    lines = [columns, ["---"] * len(columns), *rows]
    return "\n".join("| " + " | ".join(cells) + " |" for cells in lines)


def code(model_id: str) -> str:
    if not MODEL_ID_RE.match(model_id):
        raise SyncError(f'"{model_id}" is not a model ID')
    return f"`{model_id}`"


def tokens(value: str) -> str:
    return f"{int(value):,}" if value.isdigit() else value or "-"


def price_pair(price_in: str, price_out: str) -> str:
    prices = [price.lstrip("$").lower() or "-" for price in (price_in, price_out)]
    return "free" if prices == ["free", "free"] else " / ".join(prices)


def recommended_table(docs: Docs) -> str:
    columns = ("Use case", "Recommended model", "Model string", "Alternatives")
    rows = []
    for row in docs.rows(RECOMMENDED, "Chat & text", *columns):
        use_case, model, model_id, alternatives = (row[column] for column in columns)
        others = [code(other.strip()) for other in alternatives.split(",") if other.strip() not in ("", "-")]
        rows.append([use_case, model, code(model_id), ", ".join(others) or "-"])
    return markdown_table(["Use Case", "Model", "API String", "Alternatives"], rows)


def chat_table(docs: Docs) -> str:
    price_in, price_out = "Input pricing (per 1M tokens)", "Output pricing (per 1M tokens)"
    rows = [
        [
            row["Organization"],
            row["Model name"],
            code(row["API model string"]),
            tokens(row["Context length"]),
            price_pair(row[price_in], row[price_out]),
            row["Function calling"] or "-",
            row["Structured outputs"] or "-",
        ]
        for row in docs.rows(
            SERVERLESS, "Chat models", "Organization", "Model name", "API model string",
            "Context length", price_in, price_out, "Function calling", "Structured outputs",
        )
    ]
    return markdown_table(
        ["Organization", "Model", "API String", "Context", "Price in / out", "Tools", "JSON"], rows
    )


def vision_table(docs: Docs) -> str:
    columns = ("Organization", "Model name", "API model string", "Context length")
    rows = [
        [row["Organization"], row["Model name"], code(row["API model string"]), tokens(row["Context length"])]
        for row in docs.rows(SERVERLESS, "Vision models", *columns)
    ]
    return markdown_table(["Organization", "Model", "API String", "Context"], rows)


def fine_tuning_table(docs: Docs) -> str:
    lora = docs.rows(
        FT_MODELS, "LoRA fine-tuning", "API ID", "Context (SFT)", "Context (DPO)", "Max LoRA rank"
    )
    known = {row["API ID"] for row in lora}

    def ids(page: str, heading: str) -> set[str]:
        found = {row["API ID"] for row in docs.rows(page, heading, "API ID")}
        # A partly updated docs page would silently turn a capability off.
        if unknown := sorted(found - known):
            raise SyncError(f'{page}, "{heading}" lists models missing from {FT_MODELS}: {", ".join(unknown)}')
        return found

    capabilities = [
        ids(FT_MODELS, "Full fine-tuning"),
        ids(FT_TOOLS, "Supported models"),
        ids(FT_REASONING, "Supported models"),
        ids(FT_VISION, "Supported models"),
    ]
    rows = [
        [
            code(row["API ID"]), row["Context (SFT)"], row["Context (DPO)"], row["Max LoRA rank"],
            *("Yes" if row["API ID"] in capability else "No" for capability in capabilities),
        ]
        for row in lora
    ]
    return markdown_table(
        ["API ID", "Context (SFT)", "Context (DPO)", "Max LoRA rank", "Full", "Tools", "Reasoning", "Vision"],
        rows,
    )


@dataclass(frozen=True)
class Block:
    name: str
    path: str  # relative to SKILL_DIR
    source: str
    build: Callable[[Docs], str]


BLOCKS = [
    Block("chat-recommended", "references/chat-completions/models.md", RECOMMENDED, recommended_table),
    Block("chat-catalog", "references/chat-completions/models.md", SERVERLESS, chat_table),
    Block("vision-catalog", "references/chat-completions/models.md", SERVERLESS, vision_table),
    Block("fine-tuning-models", "references/fine-tuning/supported-models.md", FT_MODELS, fine_tuning_table),
]


def replace_block(text: str, block: Block, table: str) -> str:
    """Put a table between the block's markers. Refuses to drop more than half the rows."""
    pattern = re.compile(
        rf"<!-- BEGIN_DOCS_SYNC {re.escape(block.name)}\b.*?-->\n(.*?)<!-- END_DOCS_SYNC {re.escape(block.name)} -->",
        re.DOTALL,
    )
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise SyncError(f"{block.path}: expected one pair of {block.name} markers, found {len(matches)}")
    old_rows = max(matches[0].group(1).count("\n|") - 1, 0)
    new_rows = table.count("\n") - 1
    if new_rows * 2 < old_rows:
        raise SyncError(f"{block.name} would drop from {old_rows} rows to {new_rows}. Check {block.source}")
    begin = f"<!-- BEGIN_DOCS_SYNC {block.name}: generated from {DOCS_URL}/{block.source}, do not edit -->"
    generated = f"{begin}\n{table}\n<!-- END_DOCS_SYNC {block.name} -->"
    return text[: matches[0].start()] + generated + text[matches[0].end():]


# --- Finding retired models -------------------------------------------------


@dataclass
class Retired:
    date: str
    replacement: str = ""
    on_dedicated: bool = False
    files: list[str] = field(default_factory=list)


def removed_models(docs: Docs, heading: str, today: str) -> dict[str, Retired]:
    """Models whose removal date has passed, from one deprecations table."""
    # A model can come back after a removal. If it's scheduled to be removed again, it still works.
    scheduled = {
        row["Model"]
        for row in docs.rows(DEPRECATIONS, "Scheduled deprecations", "Removal date", "Model")
        if row["Removal date"] > today
    }
    removed: dict[str, Retired] = {}
    for row in docs.rows(DEPRECATIONS, heading, "Removal date", "Model"):
        if row["Removal date"] > today or row["Model"] in scheduled or not MODEL_ID_RE.match(row["Model"]):
            continue
        replacement = row.get("Recommended replacement") or row.get("Suggested replacement") or ""
        dedicated = row.get("Supported by on-demand dedicated endpoints", "").startswith("Yes")
        # Rows are newest first, so the first one describes the latest removal.
        removed.setdefault(row["Model"], Retired(row["Removal date"], replacement, dedicated))
    return removed


def find_retired(docs: Docs, skill_dir: Path, today: str) -> dict[str, dict[str, Retired]]:
    """Retired models that skill files still use, keyed by service and then model ID.

    Fine-tuning files are checked against the fine-tuning lists and everything else against
    serverless. Dedicated files may use a model that left serverless but still runs there.
    """
    removed = {
        "fine-tuning": removed_models(docs, "Fine-tuning", today),
        "serverless": {
            **removed_models(docs, "Inference", today),
            # Scheduled rows come last because only they name a replacement.
            **removed_models(docs, "Scheduled deprecations", today),
        },
    }
    available = {
        "fine-tuning": {row["API ID"] for row in docs.rows(FT_MODELS, "LoRA fine-tuning", "API ID")},
        "serverless": {
            row[column]
            for table in docs.tables(SERVERLESS)
            for column in ("API model string", "Model string for API")
            if column in table.columns
            for row in table.rows
        },
    }
    found: dict[str, dict[str, Retired]] = {}
    for path in sorted(skill_dir.rglob("*")):
        if path.suffix not in (".md", ".py", ".ts"):
            continue
        relative = path.relative_to(skill_dir).as_posix()
        service = "fine-tuning" if "fine-tuning" in relative else "serverless"
        text = "\n".join(
            line for line in path.read_text(encoding="utf-8").splitlines() if not REMOVAL_NOTE_RE.search(line)
        )
        for model_id, model in removed[service].items():
            if model_id in available[service] or (model.on_dedicated and "dedicated-" in relative):
                continue
            if model_id in text and re.search(rf"(?<![\w./-]){re.escape(model_id)}(?![\w/-]|\.\w)", text):
                found.setdefault(service, {}).setdefault(model_id, model).files.append(relative)
    return found


def retired_report(found: dict[str, dict[str, Retired]]) -> str:
    if not found:
        return "No skill file uses a retired model."
    sections = []
    for service, models in found.items():
        rows = [
            [code(model_id), model.date, code(model.replacement) if model.replacement else "-",
             ", ".join(f"`{name}`" for name in model.files)]
            for model_id, model in sorted(models.items(), key=lambda item: item[1].date, reverse=True)
        ]
        sections.append(
            f"Removed from {service}, still used in the skill:\n\n"
            + markdown_table(["Model", "Removed", "Replacement in the docs", "Files"], rows)
        )
    return "\n\n".join(sections)


# --- Command line -----------------------------------------------------------


def sync(docs: Docs, skill_dir: Path, write: bool) -> tuple[list[str], list[str]]:
    """Rebuild every block. Returns the names of changed blocks, and errors.

    One broken source doesn't stop the other tables from updating.
    """
    changed: list[str] = []
    errors: list[str] = []
    for block in BLOCKS:
        path = skill_dir / block.path
        try:
            old = path.read_text(encoding="utf-8")
            new = replace_block(old, block, block.build(docs))
        except (SyncError, OSError) as exc:
            errors.append(f"{block.name}: {exc}")
            continue
        if new != old:
            changed.append(block.name)
            if write:
                path.write_text(new, encoding="utf-8")
    return changed, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--docs-dir", type=Path, help="docs repo checkout to read instead of docs.together.ai")
    parser.add_argument("--check", action="store_true", help="report drift without writing files")
    parser.add_argument("--report", type=Path, help="file to save the report to, as Markdown")
    args = parser.parse_args()

    docs = Docs(args.docs_dir)
    changed, errors = sync(docs, SKILL_DIR, write=not args.check)
    try:
        retired = retired_report(find_retired(docs, SKILL_DIR, datetime.date.today().isoformat()))
    except SyncError as exc:
        errors.append(f"retired models: {exc}")
        retired = "The check for retired models failed."

    verb = "Out of date" if args.check else "Updated"
    lines = [f"{verb}: {', '.join(changed)}" if changed else "Every table matches the docs."]
    lines += [f"Error in {error}" for error in errors]
    report = "\n".join(lines) + "\n\n" + retired + "\n"
    print(report, end="")
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    return 1 if errors or (args.check and changed) else 0


if __name__ == "__main__":
    sys.exit(main())
