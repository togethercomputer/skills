#!/usr/bin/env python3
"""Refresh the line counts in each domain guide's "Open next" table.

Usage:
    python scripts/update_line_counts.py

Only rewrites a count that is more than 10% off, because agents use it to judge a file's size and
exact numbers would make unrelated PRs edit, and conflict on, the same table rows.
quality_check.py warns at 25%.
"""
from __future__ import annotations

import re

from quality_check import MENU_ROW_RE, iter_skills

DRIFT_LIMIT = 0.10


def refresh(text: str, line_count) -> str:
    """Update stale counts in one guide. line_count maps a path to its lines, or None if missing."""

    def update(match: re.Match[str]) -> str:
        stated, actual = int(match.group(2)), line_count(match.group(1))
        if actual is None or abs(actual - stated) <= DRIFT_LIMIT * max(actual, 1):
            return match.group(0)
        start, end = (position - match.start() for position in match.span(2))
        return match.group(0)[:start] + str(actual) + match.group(0)[end:]

    return MENU_ROW_RE.sub(update, text)


def main() -> int:
    for skill_dir in iter_skills():

        def line_count(path: str) -> int | None:
            target = skill_dir / path
            return target.read_text(encoding="utf-8").count("\n") if target.exists() else None

        for guide in sorted((skill_dir / "domains").glob("*.md")):
            old = guide.read_text(encoding="utf-8")
            new = refresh(old, line_count)
            if new != old:
                guide.write_text(new, encoding="utf-8")
                print(f"Updated line counts in {guide.relative_to(skill_dir)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
