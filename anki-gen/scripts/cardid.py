#!/usr/bin/env python3
"""One definition of a card's identity.

WHY THIS IS ITS OWN MODULE
--------------------------
A card's identity is used in three places that must agree exactly:

  * build_native.py   sets the note GUID from it
  * review_server.py  records it with every review score
  * triage.py         writes it into the review plan

When two of those derive the hash independently they agree by luck, not by
construction. Keeping the definition here means the heavier build-time imports
stay out of the way of callers that only need to agree on what a card *is*.

There is deliberately no tombstone filter here. A review score of 5 means the
card should not exist, and the way to make that true is to remove it from the
source of truth -- a hash list cannot do it, because the hash changes the moment
the card's text is edited, which is exactly what a re-scope does.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from schema_types import Card, FeedbackRow


def load_cards(path) -> list[Card]:
    """Read a deck in either form: one JSON array, or one card per line (JSONL).

    Both are supported because they answer different needs. JSONL is the better
    authoring form -- the review step edits cards one at a time, and in an array
    every edit is a read-modify-write of the whole file (expensive, and silent
    corruption on a near-miss), while one line per card makes a fix one line.
    The array is supported because it is what every deck written before JSONL
    uses, and what the schema documents.

    One loader, here, so the builder, the validator, triage and the review server
    cannot disagree about what a deck file is.
    """
    try:
        text = Path(path).read_text()
    except OSError as exc:
        raise ValueError(f"{path}: cannot read cards: {exc}") from exc
    if Path(path).suffix == ".jsonl":
        cards: list[Card] = []
        for line_no, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                card = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{path}:{line_no}: invalid JSONL: {exc.msg} "
                    f"(column {exc.colno}); one complete JSON object per line, "
                    "no trailing comma") from exc
            if not isinstance(card, dict):
                raise ValueError(
                    f"{path}:{line_no}: a JSONL card must be a JSON object, "
                    f"not {type(card).__name__}")
            cards.append(card)
    else:
        try:
            cards = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"{path}: invalid JSON: {exc.msg} (line {exc.lineno}, "
                f"column {exc.colno}); use one complete JSON array or switch to "
                "JSONL") from exc
        if not isinstance(cards, list):
            raise ValueError(f"{path}: cards must be a JSON array or JSONL")
    if not cards:
        raise ValueError(f"{path}: no cards found")
    if any(not isinstance(card, dict) for card in cards):
        raise ValueError(f"{path}: every card must be a JSON object")
    return cards


def card_hash(c: Card) -> str:
    """A card's content identity: md5(front|back).

    An explicit `hash` is ignored. The old authoring helper used to write one, and
    the review step edits text afterwards; trusting the stale field made a corrected
    card keep its old GUID, so `--merge-existing` skipped the fix as "already
    present". A stable explicit ID belongs to the deferred revision path, not to
    the current content-addressed one.
    """
    return hashlib.md5(
        f"{c.get('front', '')}|{c.get('back', '')}".encode()).hexdigest()


def card_source(c: Card) -> str:
    """The card's locator; `source_ref` is the legacy spelling."""
    return str(c.get("source") or c.get("source_ref") or "").strip()


def normalize_tag(value: object) -> str:
    """Canonical Anki tag: lowercase, spaces to `_`, `&` spelled out."""
    return str(value).strip().lower().replace(" ", "_").replace("&", "and")


def last_row_per_card(rows: list[FeedbackRow]) -> dict[str, FeedbackRow]:
    """Reduce an append-only feedback log to one row per card: the LAST one.

    The log is append-per-event and last-write-wins (see review_server.Store), so
    reading it raw is a trap -- a card clicked 5 while cycling and then left on 3
    still has that 5 sitting in the file. Any decision about a card (cut it, keep
    it, rewrite it) has to be made from its final row or it is made from a score
    the reviewer has since changed.

    Keyed by hash (the card's identity), falling back to the card number for rows
    written before the hash was carried.
    """
    out: dict[str, dict] = {}
    for r in rows:
        key = str(r.get("hash") or r.get("n") or r.get("i"))
        out[key] = r
    return out


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print("Usage: cardid.py <feedback.jsonl>")
        raise SystemExit(0)
    if len(sys.argv) != 2:
        print("Usage: cardid.py <feedback.jsonl>", file=sys.stderr)
        raise SystemExit(2)
    rows = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()
            if line.strip()]
    print(json.dumps(last_row_per_card(rows), indent=2))