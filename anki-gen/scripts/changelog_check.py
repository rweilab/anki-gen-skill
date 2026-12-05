#!/usr/bin/env python3
"""Fail if VERSION and CHANGELOG's latest dated section disagree, a heading lacks
a date, or a bullet is wrapped.

Format: `## vX.Y[.Z] — YYYY-MM-DD — Title`; one line per bullet.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
version = (ROOT / "VERSION").read_text().strip()
text = (ROOT / "CHANGELOG.md").read_text()

HEADING = re.compile(
    r"^## v([0-9]+(?:\.[0-9]+)*) — (\d{4}-\d{2}-\d{2}) — .+$", re.M)
headings = HEADING.findall(text)
if not headings:
    print("changelog_check: no dated versioned sections", file=sys.stderr)
    raise SystemExit(1)

for n, line in enumerate(text.splitlines(), 1):
    if line.startswith("## v") and not HEADING.match(line):
        print(f"changelog_check: line {n} is not "
              f"`## vX.Y[.Z] — YYYY-MM-DD — Title`: {line}", file=sys.stderr)
        raise SystemExit(1)

if headings[0][0] != version:
    print(f"changelog_check: VERSION {version} != latest changelog "
          f"v{headings[0][0]}", file=sys.stderr)
    raise SystemExit(1)

section = text.split(f"## v{headings[0][0]}", 1)[1]
section = re.split(r"^## v[0-9]", section, maxsplit=1, flags=re.M)[0]
if not re.search(r"^- ", section, re.M):
    print(f"changelog_check: v{version} has no entry", file=sys.stderr)
    raise SystemExit(1)

in_fence = False
for n, line in enumerate(text.splitlines(), 1):
    if line.strip().startswith("```"):
        in_fence = not in_fence
        continue
    if in_fence:
        continue
    if line[:1].isspace() and line.strip() and not line.lstrip().startswith(("- ", "* ")):
        print(f"changelog_check: line {n} wraps a bullet; keep each bullet on one line",
              file=sys.stderr)
        raise SystemExit(1)

print(f"ok    changelog v{version}")
