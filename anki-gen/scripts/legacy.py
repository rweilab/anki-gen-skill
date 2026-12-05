#!/usr/bin/env python3
"""Read-only support for work directories created before v1.5.7.

The canonical path uses `intake.md`, `kcs.md`, and `review_actions.json`. These
adapters keep old `scope_gate.md`, `authoring_ledger.md`, and `review_actions.md`
readable without spreading legacy branches through the pipeline.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path


def scope_gate_text(out: Path) -> str:
    """Read an old scope file; a missing file is an empty string."""
    path = out / "scope_gate.md"
    try:
        return path.read_text()
    except OSError:
        return ""


def kc_map_path(out: Path) -> Path | None:
    """The KC map file: current kcs.md, then the old authoring_ledger.md."""
    for name in ("kcs.md", "authoring_ledger.md"):
        path = out / name
        if path.is_file() and path.stat().st_size > 0:
            return path
    return None


def kc_map_text(out: Path) -> str | None:
    path = kc_map_path(out)
    return path.read_text() if path else None


def _score1_actions_complete(text: str, valid_actions: set[str],
                             normalize_action: Callable[[object], str]) -> bool:
    """A resolved legacy score-1 block must name a valid action and target."""
    in_score1 = False
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in text.splitlines():
        if re.match(r"^##\s+", line):
            if in_score1 and current:
                blocks.append(current)
                current = []
            in_score1 = bool(re.match(r"^##\s+Score\s+1\b", line, re.I))
            continue
        if not in_score1:
            continue
        if re.match(r"^\s*-\s*\[[ xX]\]", line):
            if current:
                blocks.append(current)
            current = [line]
        elif current:
            current.append(line)
    if in_score1 and current:
        blocks.append(current)
    for block in blocks:
        body = "\n".join(block)
        action = re.search(r"(?mi)^\s*action:\s*(.+?)\s*$", body)
        target = re.search(r"(?mi)^\s*target:\s*(.+?)\s*$", body)
        if not action:
            return False
        if normalize_action(action.group(1)) not in valid_actions:
            return False
        if not target or not target.group(1).strip():
            return False
    return True


def review_actions_markdown_state(action: Path, feedback_paths: list[Path],
                                  cards_path: Path | None,
                                  valid_actions: set[str],
                                  normalize_action: Callable[[object], str]) -> dict:
    """Read a v1.5.6 review_actions.md; the canonical path writes JSON."""
    latest = max(p.stat().st_mtime for p in feedback_paths)
    text = action.read_text()
    match = re.search(r"(?mi)^status:\s*(\S+)", text)
    state = match.group(1).strip("`").lower() if match else "unset"
    if state != "resolved":
        return {"required": True, "state": state, "path": action, "legacy": True}
    if not _score1_actions_complete(text, valid_actions, normalize_action):
        return {"required": True, "state": "incomplete", "path": action,
                "legacy": True}
    if action.stat().st_mtime < latest:
        return {"required": True, "state": "stale", "path": action, "legacy": True}
    if cards_path is not None and cards_path.is_file():
        if action.stat().st_mtime < cards_path.stat().st_mtime:
            return {"required": True, "state": "stale", "path": action,
                    "legacy": True}
    return {"required": True, "state": "resolved", "path": action, "legacy": True}
