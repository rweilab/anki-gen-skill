#!/usr/bin/env python3
"""Static checks on cards.jsonl, before anything is built.

Run this every time. Every failure below was a real bug that shipped unnoticed:
the deck still imported fine, it just looked broken on screen.

  1. control-char corruption   LaTeX written in a non-raw Python string
  2. LaTeX delimiter imbalance braces/\\( )/\\[ ] not closed
  3. rendered-output leaks     stray $, literal **, markdown tables/lists
  4. concept fronts            computation demands and yes/no recognition (concept only)
  5. empty / stub cards
  6. exact duplicate cards
  7. concept glossary          symbol card without a definitions section (concept warning)
  8. missing provenance        no `source`, or a source with no locator
  9. KC map structure          missing/unknown kc, unresolved requires, evidence quote
 10. concept KC budget        type required, family budget, fact index, single-card families
 11. same-decision surplus    two cards test one decision and give the same answer (concept)
 12. cloze answer leak        a deletion's answer also appears in the front (concept)

`check_structure` is the base layer for every deck; `check_cards` adds the
concept layer. Practice decks call `check_structure` only.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cardid import card_source, load_cards, normalize_tag   # noqa: E402
from render import (DERIVED_SOURCES, MATH_RE, OPTION_MARK, SECTION_LABELS,
                    to_html)  # noqa: E402
from schema_types import Card, KC  # noqa: E402

# Scoped to FRONTS. A back legitimately says "set them equal and solve" as a method
# step, or "convert before you compute". Rejecting those was a false positive that
# trained us to ignore the check.
FORBIDDEN_FRONT = re.compile(
    r"\b(solve|calculate|compute|evaluate|prove|show that|derive)\b"
    r"|find the value|determine the value|what is the value of|what is the result of",
    re.I,
)

CTRL = re.compile(r"[\x07\x08\x09\x0b\x0c\x0d][A-Za-z]")
FRONT_REF = re.compile(
    r"\b(the|this|that)\s+(slide|circuit|figure|diagram|graph|example)|"
    r"slide's example|shown\s+(above|below)", re.I)
SYM = re.compile(r"\\?[A-Za-z]_\{?[A-Za-z0-9]+\}?|\\[A-Za-z]+")


def _tag_key(value) -> str:
    return normalize_tag(value)


def _norm_answer(text: str) -> str:
    """A comparable answer string: no markdown, math delimiters, or punctuation noise.

    Deliberately not a stemmer or a fuzzy matcher. The surplus gate compares exact
    normalized answers; paraphrases belong to the ROI/debloat candidate list.
    """
    text = str(text or "").replace("**", " ").replace("$", " ")
    text = re.sub(r"[-_/]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip().casefold()
    return text.strip(" .,:;!?\"'`()[]{}")


# ---------------------------------------------------------------------------
# IMPLICIT COMPUTATION DEMAND
#
# FORBIDDEN_FRONT only catches explicit verbs ("compute X"). The real failure is
# a front that supplies given data and asks for a value OUT -- "What are the atom
# percents?", "What is the correct Q_v?" -- which is unanswerable without doing
# the calculation. That phrasing contains no forbidden verb, so it slipped through
# and produced a deck of unanswerable cards.
#
# Heuristic: a front that carries physical quantities (units, numbers) AND asks
# for a value is a computation prompt.
# ---------------------------------------------------------------------------
QUANTITY = re.compile(
    r"\b(percents?|per\s?cents?|densit(?:y|ies)|values?|numbers?|answers?|results?|"
    r"mole fractions?|Q_v)\b"
    r"|\b(?:at|wt)\s*%|\bat\.%|wt\.%", re.I)
ASKS_VALUE = re.compile(
    # Gerunds like "solving for Q_v" or "working out N" describe the *situation*
    # rather than demanding an output, so they are not value demands on their own.
    r"(what (is|are) the|what would (it|they) be|find the|"
    r"determine the|calculate the|state the (value|numbers?)|"
    r"what value|come out to|should (?:it|they|copper|chromium|the))\b", re.I)
# physical quantities as given data: a number carrying a unit, or an assigned symbol
GIVEN_DATA = re.compile(
    r"\d+(?:\.\d+)?\s*(?:g/cm\^?3|g/m\^?3|g/mol|kg|g\b|eV|nm|°C|K\b|%)"
    r"|\d+\s*×\s*10\^"
    r"|(?:ρ|\\rho|A|Q_v)\s*=",
    re.I)


# comparative questions ("which has the lowest/highest") are recall from a printed
# table; a bare "what percent/value does X have" is a request for a computed number.
COMPARATIVE = re.compile(r"\b(lowest|highest|most|least|largest|smallest|greater|"
                         r"less|above|below|more|fewer|first|last)\b", re.I)

# SCOPE LIMIT -- read before trusting a clean run.
# These two branches catch the explicit shape: given data + a request for a value.
# They do NOT catch every implicit computation prompt. Known miss:
#   "What percent ionic character do MgO and CH4 have?"   -> not flagged, but it
#   demands a number off the Pauling formula and should be reframed.
# A third branch was tried and reverted: keying on "what + quantity, no comparative"
# also fired on recallable table cards ("what are the APF values for SC, BCC, FCC and
# HCP?"), so it traded real recall cards for theoretical coverage.
#
# Consequence: a clean validate_cards run does NOT mean every card is answerable from
# memory. Per-card human review against the recallability test is a required pipeline
# step, not a formality. See "The recallability test" in SKILL.md.


def is_computation_prompt(front: str) -> str | None:
    """Return a reason string if the front demands a computed value, else None.

    High-precision heuristic. Catches the explicit given-data-plus-value-out shape;
    blind to computation demands phrased without given data.
    """
    match = FORBIDDEN_FRONT.search(front)
    if match:
        return f"explicit computation verb {match.group(0)!r}"
    f = re.sub(r"\$[^$]+\$", " MATH ", front)      # math payload is given data, not phrasing
    if GIVEN_DATA.search(f) and ASKS_VALUE.search(f) and QUANTITY.search(front):
        return "supplies given data and asks for a value out"
    if ASKS_VALUE.search(f) and QUANTITY.search(front) and re.search(r"\b\d+\b", f):
        return "asks for a numeric result"
    return None


# Anki closers at the first `}}`; the validator already rejects braces inside a
# deletion, so a simple non-greedy match is enough here. The optional group is
# the `::hint` form.
CLOZE_DELETION = re.compile(r"\{\{c\d+::(.*?)(?:::(.*?))?\}\}", re.S)


def _norm_cloze(text: str) -> str:
    """Strip cloze markup, then normalize the remaining prose."""
    text = re.sub(r"\{\{c\d+::", " ", str(text or ""))
    text = text.replace("}}", " ")
    return _norm_answer(text)


def cloze_leaks(front: str) -> list[str]:
    """Deletion texts that also appear outside their own blank.

    A blank whose answer is already visible tests reading, not recall. Fail open:
    a front the regex cannot parse yields no findings, never an exception.
    """
    text = str(front or "")
    out = []
    for match in CLOZE_DELETION.finditer(text):
        answer = _norm_cloze(match.group(1))
        if not answer:
            continue
        rest = text[:match.start()] + " " + text[match.end():]
        rest = CLOZE_DELETION.sub(" ", rest)
        rest = _norm_answer(rest)
        if answer and re.search(rf"(?<!\w){re.escape(answer)}(?!\w)", rest):
            out.append(match.group(1).strip())
    return out

# Symbols whose meaning the exam expects you to be able to state.
STRUCT_GLOSSARY = re.compile(
    r"\*\*(?:glossary|symbols|legend|notation)\b"
    r"|\$[^$]+\$(?:\s*(?:,|and)\s*\$[^$]+\$)*\s+(?:is|are|denotes|means)\b"
    r"|\blet\s+\$[^$]+\$(?:\s*(?:,|and)\s*\$[^$]+\$)*\s+be\b"
    r"|\$[^$]+\$\s*=\s*[^$\n]*\b[a-z]{2,}\b"
    r"|^\s*(?:[-*]\s*)?\$?\\?[A-Za-z][A-Za-z0-9_]*\$?\s*(?:=|—|:)\s+.*\b[a-z]{2,}\b",
    re.I | re.M)

TIER_ZERO = re.compile(r"tier\s*[- ]?zero|tier\s*0", re.I)
# The warning is for a comparison/ranking DEMAND, not for a superlative inside
# ordinary recall ("highest-priority task", "most recently pushed").
CMP = re.compile(
    r'^\s*(?:\*\*)?(?:which|what|rank)\b[^?\n]{0,120}\b(lowest|highest|rank|among)\b',
    re.I)
FORMULA = re.compile(r"\$[^$]+\$|\b(?:formula|equation)\b", re.I)
CODE_SPAN = re.compile(r"`[^`]*`", re.S)
MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]+\)")
YES_NO_FRONT = re.compile(
    r"^\s*(?:\*\*)?(?:is|are|does|do|can|could|will|would|should|has|have|was|were|did)\b",
    re.I)
POINTER = re.compile(
    r"\b(?:see|refer to|check)\b[^.?!\n]{0,40}\bcard\b"
    r"|\b(?:the|this|that)\s+(?:next|previous|above|below|earlier|later)\s+card\b",
    re.I)

MATH_SPAN = re.compile(r"\$[^$]+\$", re.S)
# Structural HTML in the source is almost always a copy of built fields. Keep
# this a warning: a deck whose subject is HTML/CSS may intentionally show tags,
# and the renderer already escapes them.
SOURCE_HTML = re.compile(
    r"</?(?:p|b|i|ul|ol|li|div|span|br|img)\b[^>]*>", re.I)
HTML_CODE = re.compile(r"<code>.*?</code>", re.I | re.S)
BARE_SUB = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-zρ]|[A-Z][A-Z]?)_"
    r"(?:[A-Za-z0-9]{1,16}|\{[A-Za-z0-9]{1,16}\})")
HTML_BR = re.compile(r"<br\s*/?>", re.I)
TRUNCATED_END = re.compile(
    r"(?:[,;:(\[{\-–—/]|\b(?:and|or|of|to|with|for|in|on|by|from|as|at|the))\s*$",
    re.I)
GENERIC_FRONT = re.compile(
    r"(?:why|what|how|when|where|which|who|what is (?:this|it)|"
    r"why is (?:this|it)|explain (?:this|it))\??", re.I)

PROCEDURE_DECISION = re.compile(
    r"\b(?:which|what)\b[^?\n]{0,80}\b(?:method|principle|law|equation|formula|"
    r"relation|model|test|approach|technique|next step|next move|first step|"
    r"first move)\b|\bwhat (?:are the next steps|do you do next|should you do next)\b",
    re.I)

# The same-decision gate compares decisions, not answer strings. A front's first
# move is a coarse label; two cards must match on all of kc/layer/stratum, this
# label, and the normalized answer sentence before they are one decision.
CUE_KINDS = (
    ("why", re.compile(r"^\s*(?:\*\*)?why\b", re.I)),
    ("how", re.compile(r"^\s*(?:\*\*)?how\b", re.I)),
    ("predict", re.compile(
        r"^\s*(?:\*\*)?(?:predict|which way|what happens|does .+ "
        r"(?:increase|decrease))\b", re.I)),
    ("compare", re.compile(
        r"^\s*(?:\*\*)?(?:which|compare|contrast|difference|different|"
        r"vs\.?|versus|rank)\b", re.I)),
    ("condition", re.compile(
        r"^\s*(?:\*\*)?(?:when|where|under what|in what)\b", re.I)),
    ("yesno", re.compile(
        r"^\s*(?:\*\*)?(?:is|are|does|do|can|could|will|would|should|"
        r"has|have|was|were|did)\b", re.I)),
    ("what", re.compile(
        r"^\s*(?:\*\*)?(?:what|define|name|state|identify|give)\b", re.I)),
)

# A card's answer is what comes before its explanation. Splitting on the known
# section labels keeps the **Why:**/glossary boilerplate out of the comparison.
SECTION_LABEL = re.compile(
    r"\*\*(?:" + "|".join(SECTION_LABELS) + r")\s*:\*\*", re.I)

# Card families. `stratum` is the retrieval form; `kc` groups cards by the
# knowledge component they practice. Keep the set small so triage and review
# grouping cannot drift into one-off labels.
STRATA = {
    "concept", "mechanism", "condition", "procedure", "representation",
    "error", "schema", "integration", "boundary", "metacognition",
}

# A KC gets one core card. These families may add one distinct decision (a
# boundary, failure, or next step); all other families are one card. Unknown
# types get the larger allowance rather than blocking a legacy map.
KC_CARDS = {
    "concept": 2, "mechanism": 2, "condition": 2, "procedure": 2,
    "derivation": 2,
    "fact": 1, "formula": 1, "definition": 1, "representation": 1,
    "schema": 1, "integration": 1, "boundary": 1, "error": 1,
    "metacognition": 1, "anchor": 1,
}

KC_HEADING = re.compile(r"(?mi)^(#{1,2})\s+KCs\b.*$")


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().casefold()


def _unquote(text: str) -> str:
    """Strip matching straight or curly quotes from a quoted evidence cell."""
    text = str(text or "").strip()
    for first, last in (('"', '"'), ("'", "'"), ("“", "”"), ("‘", "’")):
        if len(text) >= 2 and text[0] == first and text[-1] == last:
            return text[1:-1].strip()
    return text


def _requires(raw: str) -> list[str]:
    raw = str(raw or "").strip()
    if not raw or raw in {"-", "—", "none", "None", "[]"}:
        return []
    return [x.strip().strip("`") for x in re.split(r"[,;]", raw) if x.strip()]


def parse_kc_map(text: str) -> tuple[dict[str, KC], list[str], bool, bool]:
    """Read the compact `KCs` table from kcs.md (legacy: authoring_ledger.md).

    New format: `kc | type | claim | why | requires | evidence_quote | source`.
    `type` is optional at parse time; a concept `kcs.md` requires it at the
    concept gate, while a practice deck may omit it. Legacy 5-column maps without
    `why`/`evidence_quote` still parse, but get no value or evidence check. The
    heading may be `# KCs` or `## KCs`; the table ends at the next h1/h2 heading.
    """
    matches = list(KC_HEADING.finditer(text or ""))
    if not matches:
        return {}, [], False, False
    match = matches[-1]
    block = (text or "")[match.end():]
    block = re.split(r"(?m)^#{1,2}\s+", block, maxsplit=1)[0]
    rows: dict[str, dict] = {}
    duplicates: list[str] = []
    header: list[str] | None = None
    has_evidence = False
    has_why = False
    for line in block.splitlines():
        line = line.strip()
        if not line or line.startswith("```"):
            continue
        cells = [cell.strip().strip("`") for cell in line.strip("|").split("|")]
        if len(cells) < 4:
            continue
        if cells[0].lower() in {"kc_id", "kc", "id"}:
            header = [c.lower() for c in cells]
            has_evidence = "evidence_quote" in header
            has_why = "why" in header or "value" in header
            continue
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        if header:
            values = {name: (cells[i] if i < len(cells) else "")
                      for i, name in enumerate(header)}
            kc_id = values.get("kc_id") or values.get("kc") or values.get("id", "")
            kc_type = values.get("type", "")
            claim = values.get("claim", "")
            why = values.get("why") or values.get("value", "")
            source = values.get("source", "")
            evidence = _unquote(values.get("evidence_quote", ""))
            raw_requires = values.get("requires", "")
        else:
            kc_id, kc_type, claim, source = cells[:4]
            why = ""
            evidence = ""
            raw_requires = cells[4] if len(cells) >= 5 else ""
        kc_id = str(kc_id or "").strip()
        if not kc_id:
            continue
        if kc_id in rows:
            duplicates.append(kc_id)
        rows[kc_id] = {
            "type": str(kc_type or "").strip(),
            "claim": str(claim or "").strip(),
            "why": str(why or "").strip(),
            "source": str(source or "").strip(),
            "evidence_quote": str(evidence or "").strip(),
            "requires": _requires(raw_requires),
        }
    return rows, duplicates, has_evidence, has_why


def requires_depths(kcs: dict[str, dict]) -> tuple[dict[str, int], list[str]]:
    """Longest prerequisite chain per KC, plus one cycle if the graph has one.

    Depth is 0 for a root; every card in a topic is sorted by its KC's depth.
    A cycle is a warning, not a build blocker: the builder falls back to source
    order rather than inventing an order from a contradictory map.
    """
    depths: dict[str, int] = {}
    state: dict[str, int] = {}          # 1 = visiting, 2 = done
    stack: list[str] = []
    cycle: list[str] = []

    def visit(kc_id: str) -> int:
        if state.get(kc_id) == 2:
            return depths[kc_id]
        if state.get(kc_id) == 1:
            if kc_id in stack:
                cycle.extend(stack[stack.index(kc_id):] + [kc_id])
            return 0
        state[kc_id] = 1
        stack.append(kc_id)
        depth = 0
        for req in kcs.get(kc_id, {}).get("requires", []):
            if req in kcs:
                depth = max(depth, visit(req) + 1)
        stack.pop()
        state[kc_id] = 2
        depths[kc_id] = depth
        return depth

    for kc_id in kcs:
        visit(kc_id)
    return depths, cycle


def kc_card_budget(kcs: dict[str, KC]) -> int:
    """The card budget implied by the KC types.

    A KC gets one core card; concept/mechanism/condition/procedure may add one
    distinct decision (a boundary, failure, or next step). Other families are
    one card.
    """
    return sum(KC_CARDS.get(str(row.get("type") or "").strip().lower(), 2)
               for row in kcs.values())


def kc_shape(cards: list[Card], kcs: dict[str, KC]) -> dict:
    """A compact view of the map's types and card distribution.

    This is a review signal, never a gate by itself: a uniform 2-cards-per-KC
    map can be legitimate, but it is also the shape a model reaches when it
    treats the type budget as a target.
    """
    counts = Counter(str(c.get("kc") or "") for c in cards)
    types = Counter(str(row.get("type") or "").strip().lower()
                    for row in kcs.values())
    return {
        "kcs": len(kcs),
        "types": dict(sorted(types.items())),
        "two_card_kcs": sum(1 for kc in kcs if counts.get(kc, 0) == 2),
        "single_card_kcs": sum(1 for kc in kcs if counts.get(kc, 0) == 1),
        "all_two": bool(kcs) and all(counts.get(kc, 0) == 2 for kc in kcs),
        "all_budget_two": bool(kcs) and all(
            KC_CARDS.get(str(row.get("type") or "").strip().lower(), 2) > 1
            for row in kcs.values()),
    }


def kc_structural_findings(cards: list[Card], kc_text: str,
                           source_text: str | None = None,
                           require_map: bool = False) -> list[tuple[str, str]]:
    """KC map structure: identity, fields, prerequisites, and evidence grounding.

    These checks run for every deck, including practice decks. KC value,
    granularity, and family budgets belong to `kc_concept_findings`.
    """
    kcs, duplicates, has_evidence, has_why = parse_kc_map(kc_text or "")
    if not kcs:
        if require_map:
            return [("err", "kcs.md has no parsable KC table; start it with "
                            "`# KCs` or `## KCs` and a pipe table")]
        return []
    out: list[tuple[str, str]] = []
    if require_map and not has_why:
        out.append(("err", "kcs.md is missing the `why` column; every KC needs a "
                           "one-line value case"))
    if require_map and not has_evidence:
        out.append(("err", "kcs.md is missing the `evidence_quote` column; use "
                           "`derived` for self-contained KCs"))
    for kc_id in duplicates:
        out.append(("err", f"duplicate KC id {kc_id!r} in the KC map"))
    for i, card in enumerate(cards, 1):
        kc_id = str(card.get("kc") or "").strip()
        label = f"card {i}: {str(card.get('front', ''))[:52]!r}"
        if not kc_id:
            out.append(("err", f"{label} -- missing 'kc'; every card names a KC"))
        elif kc_id not in kcs:
            out.append(("err", f"{label} -- kc {kc_id!r} is not in the KC map (kcs.md)"))
        stratum = str(card.get("stratum") or "").strip()
        if stratum and stratum not in STRATA:
            out.append(("warn", f"{label} -- unknown stratum {stratum!r}; use one of "
                               f"{', '.join(sorted(STRATA))}, or omit it and use the KC type"))

    for kc_id, row in kcs.items():
        if not row["claim"]:
            out.append(("err", f"KC {kc_id!r} -- missing 'claim'"))
        if has_why and row["why"].strip().lower() in {"", "-", "—", "none", "n/a", "na"}:
            out.append(("err", f"KC {kc_id!r} -- missing 'why'; state why this KC is "
                               "worth remembering"))
        for req in row["requires"]:
            if req != "external" and req not in kcs:
                out.append(("err", f"KC {kc_id!r} requires unknown KC {req!r}"))

    _, cycle = requires_depths(kcs)
    if cycle:
        out.append(("warn", f"KC requires cycle: {' -> '.join(cycle)}; "
                           "prerequisite ordering falls back to source order"))

    if source_text and has_evidence:
        corpus = _norm_text(source_text)
        for kc_id, row in kcs.items():
            src = str(row.get("source") or "").strip()
            if src.lower() in DERIVED_SOURCES:
                continue
            quote = str(row.get("evidence_quote") or "").strip()
            if not quote or quote in {"-", "—", "none", "None", "[]"}:
                out.append(("err", f"KC {kc_id!r} -- source-dependent KCs need an "
                                   "evidence_quote in kcs.md"))
                continue
            norm = _norm_text(quote)
            if len(norm) < 20:
                out.append(("warn", f"KC {kc_id!r} -- evidence_quote is very short"))
            if norm not in corpus:
                out.append(("err", f"KC {kc_id!r} -- evidence_quote is not in the "
                                   "extracted source"))
    return out


def kc_concept_findings(cards: list[Card], kc_text: str,
                        require_type: bool = False) -> list[tuple[str, str]]:
    """KC family, granularity, budget, and coverage checks; concept decks only."""
    kcs, _, _, _ = parse_kc_map(kc_text or "")
    if not kcs:
        return []
    out: list[tuple[str, str]] = []
    counts = Counter(str(c.get("kc") or "") for c in cards)
    shape = kc_shape(cards, kcs)
    if (len(kcs) >= 8 and shape["all_two"] and shape["all_budget_two"]
            and len(cards) == 2 * len(kcs)):
        out.append(("warn", f"KC shape: all {len(kcs)} KCs are budget-2 and each "
                           "has exactly 2 cards. The type budget is a ceiling, not "
                           "a target; confirm every extra card tests a distinct "
                           "decision and check for padding/type inflation."))

    for kc_id, row in kcs.items():
        typ = str(row.get("type") or "").strip().lower()
        if require_type and not typ:
            out.append(("err", f"KC {kc_id!r} -- missing 'type'; use a KC family "
                               "(concept, mechanism, condition, procedure, boundary, ...)"))
        if counts.get(kc_id, 0) == 0:
            out.append(("warn", f"KC {kc_id!r} has no cards; coverage gap"))
        if counts.get(kc_id, 0) == 1 and KC_CARDS.get(typ, 0) > 1:
            out.append(("err", f"KC {kc_id!r} is a single-card {typ}; add a distinct "
                               "decision or merge it. Do not add filler."))

    fact_kcs = {kc_id for kc_id, row in kcs.items()
                if str(row.get("type") or "").strip().lower()
                in {"fact", "formula", "definition"}}
    if fact_kcs:
        fact_topics = {str(c.get("topic") or "")
                       for c in cards if str(c.get("kc") or "") in fact_kcs}
        if len(fact_kcs) * 2 > len(kcs) and len(fact_topics) > 1:
            out.append(("err", f"{len(fact_kcs)} of {len(kcs)} KCs are "
                               "fact/definition KCs across multiple topics; this is a "
                               "fact index. Merge them into concept/mechanism KCs; "
                               "do not add filler."))

    budget = kc_card_budget(kcs)
    if len(cards) > budget:
        out.append(("err", f"{len(cards)} cards for {len(kcs)} KCs; the type-aware "
                           f"budget is {budget}. Park/merge cards, or split the KC map."))

    seen_claims: dict[str, str] = {}
    for kc_id, row in kcs.items():
        key = _norm_text(row["claim"])
        if not key:
            continue
        if key in seen_claims:
            out.append(("err", f"KCs {seen_claims[key]!r} and {kc_id!r} have the exact "
                               "same claim; they are one KC, not two"))
        else:
            seen_claims[key] = kc_id
    return out


def structural_findings(cards: list[Card]):
    """Base checks: schema, provenance, rendering, media, and cloze syntax.

    1-based `card_index` matches the numbering used everywhere else in the skill
    (roi_report, the review page, `--show N`). Deck-level lines carry index 0.

    These checks run for every deck, including practice decks. Card-writing and
    KC-value checks live in `concept_findings`; triage composes the layers it
    needs for the current profile.
    """
    out: list[tuple[int, str, str]] = []
    back_verb_cards = []      # see B4 below: counted, not warned per-card

    def add(i, sev, msg):
        out.append((i, sev, msg))

    for i, c in enumerate(cards, 1):
        label = f"card {i}: {str(c.get('front', ''))[:52]!r}"
        for key in ("front", "back", "layer", "topic"):
            if key not in c or not str(c.get(key, "")).strip():
                add(i, "err", f"{label} -- missing/empty {key!r}")

        # Tags: the topic heads every card and every deck tag, so it has to be a
        # chapter a student could look up. A layer code in this field is the
        # specific mistake of reaching for the vocabulary you happen to have in
        # front of you -- it renders as the card's own label ("L2"), which tells
        # the reader nothing and tags every understanding card in the deck.
        topic = str(c.get("topic", "")).strip()
        if topic in ("L1", "L2", "L3", "Procedure", "Recall", "Understanding",
                     "Boundary", "Boundaries"):
            add(i, "err", f"{label} -- topic is the layer {topic!r}, not a subject; "
                          f"a topic is a chapter name ('Unit Cells', 'Dislocations')")

        # Objects are the sniper tags. Bounded at two on purpose: a third stops
        # being a name for a thing and starts being a paraphrase of the front.
        objects = c.get("objects") or []
        if isinstance(objects, str):
            objects = [objects]
            add(i, "err", f"{label} -- 'objects' is a string, not a list; "
                          f'it must be a JSON array, e.g. "objects": ["fcc", "cu"]')
        if isinstance(objects, list):
            seen_o = {}
            for o in objects:
                key = _tag_key(o)
                if not str(o).strip():
                    add(i, "err", f"{label} -- empty entry in 'objects'")
                elif key == _tag_key(topic):
                    # Anki folds tags case-insensitively, so this one is silently
                    # dropped at build time: the topic already carries the name.
                    add(i, "warn", f"{label} -- object {str(o)!r} is the topic tag; "
                                   f"Anki will fold the two together and drop it")
                elif key in seen_o:
                    add(i, "warn", f"{label} -- duplicate object {str(o)!r} "
                                   f"(same as {seen_o[key]!r} after lowercase)")
                else:
                    seen_o[key] = str(o).strip()
            if len(objects) > 2:
                add(i, "warn", f"{label} -- {len(objects)} object tags "
                              f"(max 2): {objects!r}; keep the ones the card is "
                              f"actually about")

        # Media is opt-in at build time, but the shape is always checked. A string
        # is the legacy form (file only, back); an object adds side/caption/source.
        media_list = c.get("media") or []
        if not isinstance(media_list, list):
            add(i, "err", f"{label} -- 'media' must be a list")
        else:
            for m in media_list:
                if isinstance(m, str):
                    mfile, mside = m, "back"
                elif isinstance(m, dict):
                    mfile = str(m.get("file") or "").strip()
                    mside = str(m.get("side") or "back").lower()
                else:
                    add(i, "err", f"{label} -- media entry must be a string or object")
                    continue
                if not mfile:
                    add(i, "err", f"{label} -- media entry has no file")
                    continue
                if mside not in ("front", "back"):
                    add(i, "err", f"{label} -- media side {mside!r} (use front/back)")
                if ".." in Path(mfile).parts:
                    add(i, "err", f"{label} -- media path escapes the root: {mfile!r}")
            if len(media_list) > 2:
                add(i, "warn", f"{label} -- {len(media_list)} media entries (max 2); "
                              "the extra ones will be skipped at build")
            has_front = any(isinstance(m, dict)
                            and str(m.get("side") or "back").lower() == "front"
                            for m in media_list)
            if FRONT_REF.search(str(c.get("front", ""))) and not has_front:
                add(i, "warn",
                    f"{label} -- front refers to an image/example but has no front "
                    "media; put the image on the front or inline the data")

        # 8. provenance. build_native.py renders `source` as the card footer;
        # `source_ref` is an older spelling of the same field and still works.
        # A card with no citation cannot be checked against the material later,
        # which is the entire point of carrying one -- so absence is an error,
        # and a citation with no locator (no page/slide/question/chapter number)
        # is a warning, because it names a document but not a place in it.
        src = card_source(c)
        if not src:
            add(i, "err",
                f"{label} -- no source. Use a locator (lecture + page/slide, "
                "homework question, textbook chapter) or `source: \"derived\"` "
                "for self-contained math/definitions.")
        elif src.lower() in DERIVED_SOURCES:
            pass
        elif not re.search(r"\d", src):
            add(i, "warn",
                f"{label} -- source {src!r} carries no locator (no page, slide, "
                "question or chapter number), so it cannot be pinpointed again.")
        elif len(src) > 110:
            add(i, "warn",
                f"{label} -- source is {len(src)} chars; use the canonical short "
                "label (e.g. 'DigiKey · RTOS 04 · Memory Management @ 01:32') and "
                "keep the full URL in source_url")
        source_url = str(c.get("source_url") or "").strip()
        if source_url:
            if not re.match(r"^https?://\S+$", source_url, re.I):
                add(i, "err", f"{label} -- source_url must be an http(s) URL")
            elif re.search(r"(youtube\.com|youtu\.be)", source_url, re.I) and                     not re.search(r"[?&]t=\d+", source_url):
                add(i, "warn", f"{label} -- YouTube source_url has no t=<seconds>")

        front, back = str(c.get("front", "")), str(c.get("back", ""))
        layer = c.get("layer", "")

        for line in front.splitlines():
            visible = CODE_SPAN.sub(" ", line)
            if len(OPTION_MARK.findall(visible)) > 1:
                add(i, "err", f"{label} -- multiple-choice options share a line; "
                              "put each option on its own line (A. ... B. ...)")
                break

        # 1. escape corruption
        for f, t in (("front", front), ("back", back)):
            if CTRL.search(t):
                bad = CTRL.search(t).group(0)
                add(i, "err", f"{label} -- control char 0x{ord(bad[0]):02x} in {f}; "
                              f"use a raw (r\"...\") string when writing LaTeX")

        # 2. delimiter balance in the SOURCE
        for f, t in (("front", front), ("back", back)):
            if t.count("$$") % 2:
                add(i, "err", f"{label} -- odd number of $$ in {f}")
            if t.count(r"\(") != t.count(r"\)") or t.count(r"\[") != t.count(r"\]"):
                add(i, "err", f"{label} -- unbalanced MathJax delimiters in {f}")
            for m in re.finditer(r"\$([^$]+?)\$", t, re.S):
                if m.group(1).count("{") != m.group(1).count("}"):
                    add(i, "err", f"{label} -- brace imbalance in math: {m.group(1)[:40]!r}")

        # 3. rendered leaks
        for f, t in (("front", front), ("back", back)):
            h = to_html(t)
            # A literal `$` is sometimes genuinely required -- a card explaining the
            # delimiter rules cannot say "no $ is enabled" without one. render.py puts
            # inline code in <code>, so strip those spans before hunting for a stray
            # delimiter, or the explanation is reported as the defect.
            h_prose = re.sub(r"<code>.*?</code>", "", h, flags=re.S)
            if re.search(r"(?<!\\)\$", h_prose):
                add(i, "err", f"{label} -- stray $ survived rendering in {f}")
            if h.count(r"\(") != h.count(r"\)") or h.count(r"\[") != h.count(r"\]"):
                add(i, "err", f"{label} -- MathJax delimiters unbalanced after render ({f})")
            if CTRL.search(h):
                add(i, "err", f"{label} -- control char present after render ({f})")

        # Strip display math BEFORE inline. Stripping only $...$ leaves the outer
        # delimiters of a $$...$$ block behind, and the leftover '$' then mis-pairs
        # with a later inline span -- swallowing a ** and reporting "unmatched **"
        # on a card that was perfectly fine.
        # FRONTS ONLY, deliberately: this check never runs on backs, and backs
        # legitimately mix $$ with $...$ (32 cards in one real deck did). Do not
        # "fix" that by extending this to backs.
        raw_md = CODE_SPAN.sub("", front)
        raw_md = re.sub(r"\$\$.*?\$\$", "", raw_md, flags=re.S)
        raw_md = re.sub(r"\$[^$]+\$", "", raw_md, flags=re.S)
        # parity, not presence: a matched **bold** is 2 markers; an unclosed one is odd
        if raw_md.count("**") % 2:
            add(i, "err", f"{label} -- unmatched ** in front (would render literally)")
        if re.match(r"^\s*[-*]\s", front):
            add(i, "warn", f"{label} -- front starts with a markdown bullet")

        # B4: a computation verb in a BACK is fine by the skill's own scoping rule --
        # a back may legitimately say "set them equal and solve". Emitting one warning
        # per card produced 10 identical lines on a real deck and buried the warnings
        # that mattered. Counted and reported once, in `info`.
        if FORBIDDEN_FRONT.search(back):
            back_verb_cards.append(i)

        # 5. stubs
        if len(front.strip()) < 15:
            add(i, "err", f"{label} -- front too short")
        if len(back.strip()) < 25:
            add(i, "err", f"{label} -- back too short")
        if layer not in {"L1", "L2", "L3", "Procedure"}:
            add(i, "err", f"{label} -- bad layer {layer!r}")

        # Cloze is a deliberate choice here: the deck carries a real cloze note
        # type, so deletions render as independent cards. What IS worth flagging is
        # a card marked cloze with no deletion, or unmarked cloze syntax.
        is_cloze_flag = bool(c.get("cloze"))
        has_deletion = bool(re.search(r"\{c\d+::", front))
        if is_cloze_flag and not has_deletion:
            add(i, "err", f"{label} -- flagged cloze but front has no {{cN::}} deletion")
        if has_deletion and not is_cloze_flag:
            add(i, "err", f"{label} -- front contains cloze syntax but card is not "
                          "flagged cloze; it would render literally as a Basic note")
        # 9. cloze deletion boundaries. Anki closes at the first '}}'; a card
        # with no close renders the remainder as literal text, and a brace
        # inside the deletion closes the blank early.
        if is_cloze_flag:
            for m in re.finditer(r"\{\{c(\d+)::", front):
                j, depth = m.end(), 2
                while j < len(front) and depth > 0:
                    if front[j] == "{":
                        depth += 1
                    elif front[j] == "}":
                        depth -= 1
                    j += 1
                if depth > 0:
                    add(i, "err",
                        f"{label} -- cloze deletion c{m.group(1)} never closes; "
                        "the rest of the card would render literally")
                    break
                body = front[m.end():j - 2]
                if "{" in body or "}" in body:
                    add(i, "err",
                        f"{label} -- cloze deletion c{m.group(1)} contains a "
                        "brace; Anki closes at the first '}}'. Put formula braces "
                        "outside the deletion or blank plain text.")
                    break

        # 10. literal markdown images. extract_slides writes ![..](..) into its
        # markdown; copying that into a card ships unrendered text because Anki
        # renders no markdown. Use the media field instead.
        for f, t in (("front", front), ("back", back)):
            prose = CODE_SPAN.sub("", t)
            if MARKDOWN_IMAGE.search(prose):
                add(i, "err",
                    f"{label} -- literal markdown image in {f}; use the card's "
                    "media field (file/side/caption/source), not ![..](..)")

    layers = Counter(c.get("layer") for c in cards)
    add(0, "info", f"{len(cards)} cards | layers {dict(layers)}")

    # Object tags are only worth having if they repeat -- a tag on one card names
    # nothing you can search for. One-per-deck is the signal to re-pick them.
    objs = Counter(str(o).strip().lower()
                   for c in cards
                   for o in (c.get("objects") or [])
                   if str(o).strip())
    if objs:
        singletons = sorted(o for o, k in objs.items() if k == 1)
        add(0, "info", f"{len(objs)} object tags | "
                       f"most common: {', '.join(f'{o}({k})' for o, k in objs.most_common(6))}")
        if len(objs) >= 3 and len(singletons) > len(objs) / 2:
            add(0, "warn", f"{len(singletons)} of {len(objs)} object tags appear on a "
                           f"single card ({', '.join(singletons[:6])}); the build will "
                           "drop these tags — re-pick or remove them")
    if back_verb_cards:
        add(0, "info", f"{len(back_verb_cards)} card(s) use an instructional verb in the "
                       "back (expected -- a back may describe method)")
    return out


def concept_findings(cards: list[Card]):
    """Card-writing and KC-value checks; concept decks only.

    Practice decks deliberately skip this layer. The checks here assume the card
    is meant to train durable recall; the practice path is review-driven instead.
    """
    out: list[tuple[int, str, str]] = []

    def add(i, sev, msg):
        out.append((i, sev, msg))

    for i, c in enumerate(cards, 1):
        label = f"card {i}: {str(c.get('front', ''))[:52]!r}"
        front, back = str(c.get("front", "")), str(c.get("back", ""))
        layer = c.get("layer", "")

        if YES_NO_FRONT.search(front):
            add(i, "warn", f"{label} -- yes/no front tests recognition; ask for the "
                          "reason, mechanism, or decision")

        # 4. computation demands -- explicit verbs and implicit prompts alike
        why = is_computation_prompt(front)
        procedure_decision = layer == "Procedure" and bool(PROCEDURE_DECISION.search(front))
        if why and layer != "L3" and not procedure_decision:
            add(i, "err", f"{label} -- computation prompt in front ({why}); a front "
                          "must be answerable from memory, not by working it out")

        # 6. Comparison/ranking fronts must embed decision data.
        f = c.get('front', '')
        if CMP.search(f) and not re.search(r'[|\d$]', f):
            add(i, "warn",
                f"{label} -- comparison front lacks embedded data (no table |, "
                "no digits, no $math$). Front must carry the decision data so the "
                "answer is readable without external lookup.")

        # D4: Procedure fronts must state their demand.
        if layer == "Procedure" and "?" not in front:
            add(i, "warn",
                f"{label} -- Procedure front asks no question; state the demand "
                "explicitly (which method / what are the next steps)")

        is_cloze_flag = bool(c.get("cloze"))
        if is_cloze_flag and ("\n" in front or "|" in front):
            blanks = list(re.finditer(r"\{\{c\d+::", front))
            if len(blanks) >= 2:
                for blank in blanks:
                    before = front[max(0, blank.start() - 50):blank.start()]
                    if not re.search(r"[:=]\s*$", before):
                        add(i, "warn",
                            f"{label} -- multi-blank cloze needs a label before "
                            "each blank (e.g. 'Tolerance:', 'Power:', 'Typical use:')")
                        break

        # F2: a cloze front should have ONE retrieval target -- the blank.
        if is_cloze_flag:
            for para in re.split(r"\n\s*\n", front):
                if "?" in para and not re.search(r"\{\{c\d+::", para):
                    add(i, "warn",
                        f"{label} -- cloze front asks a question away from the blanks "
                        f"({para.strip()[:40]!r}); does this front test two things? If "
                        "so, give the second question its own card.")
                    break

        # 7. glossary presence on symbol-bearing cards.
        math_text = " ".join(MATH_SPAN.findall(front + "\n" + back))
        math_text = re.sub(r"\\(?:text|mathrm)\{[^}]*\}", " ", math_text)
        math_text = re.sub(r"\\[A-Za-z]+", " ", math_text)
        math_vars = set(re.findall(r"[A-Za-zρ]", math_text))
        has_sym = bool(set(SYM.findall(front) + SYM.findall(back)) | math_vars)
        if has_sym and layer in {"L1", "L2"} and not STRUCT_GLOSSARY.search(back):
            add(i, "warn",
                f"{label} -- card uses symbols but has no glossary/definition line; "
                "add a **Symbols:** line (symbol = meaning, unit)")

        if is_cloze_flag:
            for leak in cloze_leaks(front):
                add(i, "err", f"{label} -- cloze blank repeats its answer "
                              f"({leak!r}) elsewhere in the front; remove the "
                              "duplicate text or change the deletion")

        # 11. cross-card pointers. Each card is reviewed alone.
        if POINTER.search(CODE_SPAN.sub("", back)):
            add(i, "err",
                f"{label} -- back points at another card; write the information "
                "in this card instead (no cross-card pointers)")

    topics = Counter(c.get("topic") for c in cards)

    # A formula-bearing topic needs one concept card before its formulas.
    formula_topics = Counter(
        str(c.get("topic") or "")
        for c in cards
        if c.get("layer") in {"L1", "L2"}
        and FORMULA.search(f"{c.get('front', '')}\n{c.get('back', '')}"))
    tier_topics = {str(c.get("topic") or "") for c in cards
                   if c.get("tier_zero") or TIER_ZERO.search(str(c.get("front", "")))}
    for topic, count in sorted(formula_topics.items()):
        if count >= 3 and topic not in tier_topics:
            add(0, "warn",
                f"topic {topic!r} has {count} formula-bearing cards and no tier-zero "
                "concept card; convert an existing concept card or add one if scope allows")
    if len(cards) >= 8:
        singles = sorted(t for t, n in topics.items() if n == 1)
        if len(singles) >= max(3, len(topics) // 2):
            add(0, "warn", f"{len(singles)} one-card topics "
                          f"({', '.join(singles[:6])}); a topic is the chapter/lecture "
                          f"heading, not a subtopic — merge these into their parent")
        if len(topics) > max(4, len(cards) // 3):
            add(0, "warn", f"{len(topics)} topics for {len(cards)} cards; topic is the "
                          f"chapter/lecture heading, not a card or subtopic — do not "
                          f"artificially split one chapter")
        for topic, count in sorted(topics.items()):
            if count > 15:
                add(0, "warn", f"topic {topic!r} has {count} cards; 4–15 is the "
                               "healthy range — check for restatement before adding "
                               "more (warning only, never an automatic cut)")
    tz = sum(1 for c in cards
             if c.get("tier_zero") or TIER_ZERO.search(str(c.get("front", ""))))
    add(0, "info", f"{len(topics)} topics | tier-zero cards: {tz}")
    return out


def _norm_card(c: dict) -> tuple[str, str]:
    front = " ".join(str(c.get("front", "")).split()).casefold()
    back = " ".join(str(c.get("back", "")).split()).casefold()
    return front, back


def exact_duplicate_pairs(cards: list[Card]) -> list[tuple[int, int]]:
    """1-based pairs whose normalized front+back are identical.

    Deterministic and O(n). Soft answer-overlap similarity belongs to the ROI
    report, where it is a candidate list rather than a validator warning; front-only
    similarity produced contrast false positives on a real deck.
    """
    seen: dict[tuple[str, str], int] = {}
    out = []
    for i, c in enumerate(cards, 1):
        key = _norm_card(c)
        if key in seen:
            out.append((seen[key], i))
        else:
            seen[key] = i
    return out


TAG_STOP = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how",
    "in", "is", "it", "of", "on", "or", "that", "the", "this", "to", "what",
    "when", "where", "which", "who", "why", "with",
}
CONTRAST_FRONT = re.compile(
    r"\b(vs\.?|versus|bounded|unbounded|difference|different|instead|"
    r"contrast|compare|comparison)\b", re.I)


def _tag_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower())
            if len(w) > 2 and w not in TAG_STOP}


def tag_leak_findings(cards: list[Card]):
    """Tags are front-visible. A one-topic object tag that only appears in the
    answer is an error; a topic that does so is a warning (topics are context).

    Broad object buckets are context, not answers, so they are exempt.
    """
    spans = {}
    for c in cards:
        for obj in (c.get("objects") or []):
            spans.setdefault(_tag_key(obj), set()).add(str(c.get("topic", "")))
    out = []
    for i, c in enumerate(cards, 1):
        front = _tag_words(str(c.get("front", "")))
        back = _tag_words(str(c.get("back", "")))
        tags = []
        topic = str(c.get("topic", "")).strip()
        if topic:
            tags.append(("topic", topic))
        for obj in (c.get("objects") or []):
            key = _tag_key(obj)
            if spans.get(key) and len(spans[key]) > 1:
                continue
            tags.append(("object", str(obj)))
        for kind, tag in tags:
            words = _tag_words(tag)
            if not words or not words <= back or words & front:
                continue
            if kind == "topic" and len(tag.split()) > 2:
                continue
            hint = ("confirm it is chapter context, not the answer"
                    if kind == "topic" else
                    "tags are visible before answering, so do not reveal the answer")
            out.append((i, "err" if kind == "object" else "warn",
                        f"{kind} tag {tag!r} appears only in the answer; {hint}"))
    return out


def _outside_math(text: str) -> str:
    """Text with genuine code spans and math spans removed."""
    text = CODE_SPAN.sub("", text)
    text = re.sub(r"\$\$.*?\$\$", "", text, flags=re.S)
    return re.sub(r"\$[^$]+\$", "", text, flags=re.S)


def math_format_findings(cards: list[Card]):
    """Warn on plain-text symbols, literal <br>, and obvious text debris.

    Math and code spans are exempt from the bare-symbol scan: a programming deck
    may legitimately write `x_1` inside backticks. The scan is narrow on purpose;
    semantic front/back mismatch stays with the review rubric.
    """
    out = []
    for i, c in enumerate(cards, 1):
        for field in ("front", "back"):
            text = str(c.get(field, ""))
            for span in CODE_SPAN.finditer(text):
                inner = span.group(0)[1:-1]
                if re.search(r"\$\$?[^$]+\$\$?|\\[A-Za-z]+", inner):
                    out.append((i, "warn", f"math inside a code span in {field}; "
                                          "remove the backticks so MathJax renders it"))
                    break
            prose = _outside_math(text)
            if SOURCE_HTML.search(prose):
                out.append((i, "warn", f"raw HTML tag in {field}; source is Markdown "
                                      "and the build escapes tags. Use blank lines, "
                                      "`**bold**`, and `- list` items. If the tags are "
                                      "the lesson, put them in backticks."))
            if re.search(r"\\\\(?:[A-Za-z()\[\]]|$)", prose):
                out.append((i, "err", f"double-escaped LaTeX in {field}; use one "
                                      "backslash in JSONL, not `\\frac`/`\\(`"))
            elif re.search(r"(?<!\\)\\[A-Za-z]+", prose):
                out.append((i, "err", f"LaTeX command outside math in {field}; wrap "
                                      "it in `$...$` or remove the backslash"))
            br = HTML_BR.search(text)
            if br:
                out.append((i, "warn", f"literal <br> in {field}; use a blank line "
                                      "or two trailing spaces for a hard break"))
            if "\ufffd" in text:
                out.append((i, "warn", f"replacement character in {field}; the source "
                                      "extraction is garbled"))
            truncated = TRUNCATED_END.search(text)
            if truncated:
                out.append((i, "warn", f"{field} ends with {truncated.group(0).strip()!r}; "
                                      "check the extracted source and finish the sentence"))
            if field == "front":
                plain = re.sub(r"[^A-Za-z? ]+", " ", text)
                plain = re.sub(r"\s+", " ", plain).strip()
                if GENERIC_FRONT.fullmatch(plain):
                    out.append((i, "warn", "front is only a generic fragment; ask a "
                                          "concrete question"))
            code_ranges = [(m.start(), m.end()) for m in CODE_SPAN.finditer(text)]
            complex_inline = re.compile(
                r"\\(?:d?frac|tfrac|over|div|int|sum|lim|begin|left|right|sqrt)\b")
            for m in MATH_RE.finditer(text):
                if m.group(1) is not None:          # display math, not inline
                    continue
                if any(a <= m.start() < b for a, b in code_ranges):
                    continue
                body = m.group(2) or ""
                if not complex_inline.search(body) and len(body) <= 90:
                    continue
                line_start = text.rfind("\n", 0, m.start()) + 1
                line_end = text.find("\n", m.end())
                if line_end == -1:
                    line_end = len(text)
                line = text[line_start:line_end]
                if re.fullmatch(r"\s*(?:\$[^$]+\$\s*)+", line):
                    continue                    # auto-promoted by the renderer
                out.append((i, "warn",
                            f"{field} has complex inline math; put the equation "
                            "on its own `$$...$$` line (display), use aligned "
                            "for multiple lines, or simplify (fractions/division "
                            "are hard to read inline)"))
                break

            clean = MATH_SPAN.sub(" ", text)
            clean = CODE_SPAN.sub(" ", clean)
            clean = HTML_CODE.sub(" ", clean)
            m = BARE_SUB.search(clean)
            if m:
                token = m.group(0)
                out.append((i, "warn", f"bare symbol {token!r} in {field}; write it "
                                      "in MathJax, e.g. $P_{0}$ (use _{\text{...}} "
                                      "for word subscripts)"))
    return out


def similar_answer_pairs(cards: list[Card]) -> list[tuple[int, int, float]]:
    """[(i, j, containment)] for same-topic/source cards whose answers overlap.

    Front similarity alone flags contrasts (stack vs heap, bounded vs unbounded).
    This uses answer vocabulary instead, and skips pairs whose fronts explicitly
    signal a contrast. It is a candidate list for `roi_report.py`, not a warning;
    the debloat pass decides whether to merge or keep a contrast.
    """
    out = []
    backs = [_tag_words(str(c.get("back", ""))) for c in cards]
    contrast = [bool(CONTRAST_FRONT.search(str(c.get("front", "")))) for c in cards]
    for i in range(len(cards)):
        for j in range(i + 1, len(cards)):
            a, b = cards[i], cards[j]
            same_topic = a.get("topic") == b.get("topic")
            same_source = (str(a.get("source", "")).split(" @ ")[0]
                           == str(b.get("source", "")).split(" @ ")[0])
            if not (same_topic or same_source) or contrast[i] or contrast[j]:
                continue
            shared = backs[i] & backs[j]
            if len(shared) < 6:
                continue
            ratio = len(shared) / min(len(backs[i]), len(backs[j]))
            if ratio >= 0.40:
                out.append((i + 1, j + 1, round(ratio, 3)))
    return out


def cue_kind(front: str) -> str:
    """The first move a front makes: why, how, compare, condition, predict,
    yesno, what, or other.

    Coarse on purpose. The same-decision gate only fires when two cards also
    share kc + layer + stratum and an identical answer sentence, so a wrong label
    can cost a missed duplicate but cannot merge two different decisions.
    """
    text = str(front or "").lstrip()
    for name, pattern in CUE_KINDS:
        if pattern.match(text):
            return name
    return "other"


def answer_key(back: str) -> str:
    """The answer block: text before the first **Why:**/**Glossary:** section.

    Answer-first is hard rule 7; the explanation after the label is not part of
    the retrieval target. Empty when the back starts with an explanation label;
    that is a review defect, not a surplus-gate problem.
    """
    text = SECTION_LABEL.split(str(back or ""), maxsplit=1)[0]
    return _norm_answer(text)


def decision_signature(card: Card) -> tuple[str, str, str, str] | None:
    """The identity of the retrieval decision, or None when it cannot be known.

    Missing kc/layer means a legacy or draft card; the gate stays silent rather
    than inventing a decision.
    """
    kc = str(card.get("kc") or "").strip()
    layer = str(card.get("layer") or "").strip()
    if not kc or not layer:
        return None
    return (kc, layer, str(card.get("stratum") or "").strip(),
            cue_kind(str(card.get("front") or "")))


def same_decision_pairs(cards: list[Card]) -> list[tuple[int, int]]:
    """1-based pairs that test one decision and give the same answer.

    This is the surplus check. It is deterministic: same kc + layer + stratum +
    cue kind + normalized answer block (the text before the **Why:**/**Glossary:**
    section). Contrast pairs and cloze siblings are exempt; paraphrases stay in
    the ROI/debloat candidate list.
    """
    groups: dict[tuple, list[int]] = {}
    for i, card in enumerate(cards, 1):
        if card.get("cloze") or CONTRAST_FRONT.search(str(card.get("front") or "")):
            continue
        sig = decision_signature(card)
        if sig is None:
            continue
        key = answer_key(str(card.get("back") or ""))
        if not key:
            continue
        groups.setdefault((sig, key), []).append(i)
    return [(ids[0], other) for ids in groups.values() for other in ids[1:]]


def _split_records(records: list[tuple[int, str, str]]):
    errs = [m for _, s, m in records if s == "err"]
    seen: set[str] = set()
    warns = [m for _, s, m in records if s == "warn" and not (m in seen or seen.add(m))]
    info = [m for _, s, m in records if s == "info"]
    return errs, warns, info


def _base_layer(cards: list[Card], ledger_text: str | None,
                source_text: str | None, require_kc_map: bool):
    """One pass over the base checks: records plus the printable gate lines."""
    structural = structural_findings(cards)
    errs, warns, info = _split_records(structural)

    kcs, _, _, _ = parse_kc_map(ledger_text or "")
    extra = kc_structural_findings(cards, ledger_text or "",
                                   source_text=source_text,
                                   require_map=require_kc_map)
    for sev, msg in extra:
        if sev == "err":
            errs.append(msg)
        elif sev == "warn":
            warns.append(msg)
        else:
            info.append(msg)
    if kcs:
        info.append(f"KC map: {len(kcs)} KC(s) | "
                    f"{sum(1 for c in cards if c.get('kc'))}/{len(cards)} "
                    "card(s) linked")

    math_findings = math_format_findings(cards)
    errs.extend(f"card {i}: {msg}" for i, sev, msg in math_findings
                if sev == "err")
    warns.extend(f"card {i}: {msg}" for i, sev, msg in math_findings
                 if sev == "warn")
    return structural + math_findings, errs, warns, info


def _concept_layer(cards: list[Card], ledger_text: str | None,
                   require_kc_map: bool):
    """One pass over the concept checks: records plus the printable gate lines."""
    concept = concept_findings(cards)
    tag_findings = tag_leak_findings(cards)
    exact = exact_duplicate_pairs(cards)
    same = same_decision_pairs(cards)

    records = list(concept) + list(tag_findings)
    for i, j in exact:
        for a, b in ((i, j), (j, i)):
            records.append((a, "err", f"card {a}: exact duplicate of card {b}"))
    for i, j in same:
        for a, b in ((i, j), (j, i)):
            records.append((a, "err", f"card {a}: same decision as card {b}"))

    errs, warns, _ = _split_records(concept)
    extra = kc_concept_findings(cards, ledger_text or "",
                                require_type=require_kc_map)
    for sev, msg in extra:
        if sev == "err":
            errs.append(msg)
        elif sev == "warn":
            warns.append(msg)
    for i, j in exact:
        errs.append(f"cards {i} and {j} are exact duplicates "
                    "(same normalized front and back)")
    for i, j in same:
        errs.append(f"cards {i} and {j} test the same decision with the same "
                    "answer; merge them, or change one card's target")
    errs.extend(f"card {i}: {msg}" for i, sev, msg in tag_findings if sev == "err")
    warns.extend(f"card {i}: {msg}" for i, sev, msg in tag_findings if sev == "warn")
    return records, errs, warns


def validate_deck(cards: list[Card], ledger_text: str | None = None,
                  source_text: str | None = None,
                  require_kc_map: bool = False, practice: bool = False):
    """One deck analysis: card records plus the base/concept gate lines.

    `records` is what the review planner consumes; `errs`/`warns`/`info` are what
    the gate prints. Call this once per gates run and pass the records on.
    """
    records, errs, warns, info = _base_layer(
        cards, ledger_text, source_text, require_kc_map)
    if practice:
        return {"records": records, "errs": errs, "warns": warns, "info": info}
    c_records, c_errs, c_warns = _concept_layer(
        cards, ledger_text, require_kc_map)
    return {"records": records + c_records, "errs": errs + c_errs,
            "warns": warns + c_warns, "info": info}


def review_findings(cards: list[Card], practice: bool = False,
                    records: list[tuple[int, str, str]] | None = None):
    """Per-card records for the review planner; same layers as the gates.

    Pass `records` from `validate_deck` to avoid recomputing the same checks.
    Practice decks use the base layer only; deck-level messages carry index 0.
    """
    if records is None:
        records = structural_findings(cards) + math_format_findings(cards)
        if not practice:
            c_records, _, _ = _concept_layer(cards, None, False)
            records = records + c_records
    return [record for record in records if record[0] > 0]


def check_structure(cards: list[Card], ledger_text: str | None = None,
                    source_text: str | None = None,
                    require_kc_map: bool = False):
    """Base (errors, warnings, info) view: every deck, including practice."""
    result = validate_deck(cards, ledger_text=ledger_text,
                           source_text=source_text,
                           require_kc_map=require_kc_map, practice=True)
    return result["errs"], result["warns"], result["info"]


def concept_checks(cards: list[Card], ledger_text: str | None = None,
                   require_kc_map: bool = False):
    """Additive concept layer: card-writing, KC value, duplicates, tags."""
    _, errs, warns = _concept_layer(cards, ledger_text, require_kc_map)
    return errs, warns


def check_cards(cards: list[Card], ledger_text: str | None = None,
                source_text: str | None = None, require_kc_map: bool = False):
    """The full concept-deck view: base structure + concept layer."""
    result = validate_deck(cards, ledger_text=ledger_text,
                           source_text=source_text,
                           require_kc_map=require_kc_map, practice=False)
    return result["errs"], result["warns"], result["info"]


def fix_for(message: str) -> str:
    """One actionable line for a gate error; the validator owns the check and the fix."""
    low = message.lower()
    if "type-aware kc budget" in low or "type-aware budget" in low:
        return ("lower the Ceiling, park/merge cards, or split the KC map so each "
                "KC carries one core card plus at most one distinct decision")
    if "test the same decision" in low:
        return ("merge the two cards, or re-angle one to a different decision "
                "(definition vs boundary vs failure vs next step)")
    if "cloze blank repeats" in low:
        return ("remove the repeated text from the front, or change the deletion "
                "so the answer is not already visible")
    if "computation prompt in front" in low or "explicit computation verb" in low:
        return ("if the front asks for a method or meaning, rephrase without the verb; a "
                "numeric result belongs in a problem set, not the front")
    if "evidence_quote is not in the extracted source" in low:
        return ("use a verbatim quote from the cited page, or set the KC source to "
                "`derived` if the claim is self-contained")
    if "complex inline math" in low:
        return ("put it on its own `$$...$$` line; use `\\begin{aligned}` with `\\\\` "
                "for multiple lines, or simplify the expression")
    if "multiple-choice options share a line" in low:
        return ("put each option on its own line; the renderer adds the break "
                "before A./B./C. labels")
    if "single-card" in low:
        return ("add a distinct decision or merge the KC; do not add filler to "
                "clear the count")
    if "fact index" in low or "fact/definition kcs" in low:
        return "merge facts into concept/mechanism KCs; do not add filler"
    if "missing 'type'" in low:
        return "set a KC family type in kcs.md (concept, procedure, condition, ...)"
    if "type changed" in low:
        return "restore the type or change the KC content; type is not a budget dial"
    if "need an evidence_quote" in low:
        return "add a short verbatim `evidence_quote` to that KC row in kcs.md"
    if "not in the kc map" in low or "unknown kc" in low:
        return "add the KC to kcs.md or fix the card's `kc`"
    if "missing 'kc'" in low:
        return "add `kc` to the card; it must exist in kcs.md"
    if "missing 'why'" in low:
        return "add a one-line value case to that KC row (reuse, exam weight, error trap, prerequisite)"
    if "exact same claim" in low:
        return "merge the two KCs or make their claims genuinely distinct"
    if "no parsable kc table" in low:
        return "start kcs.md with `# KCs` and a pipe table; do not use a prose list"
    if "missing/empty 'source'" in low or "no source. use a locator" in low:
        return "add a page/slide/question locator, or `source: \"derived\"` for self-contained math"
    if "control char" in low:
        return "in JSON, double every LaTeX backslash (\\frac) or rewrite the card"
    if "stray" in low and "$" in message:
        return "let the builder convert `$...$`; do not pre-convert MathJax delimiters"
    if "math inside a code span" in low:
        return "remove the backticks around `$...$`; code spans render literally"
    if "double-escaped latex" in low:
        return "use one backslash in JSONL; write `$...$`, not `\\(...\\)`"
    if "latex command outside math" in low:
        return "wrap the command in `$...$`, or remove the backslash if it is prose"
    if "front refers to an image" in low:
        return "put the image on the front, or inline the data the front refers to"
    if "exact duplicates" in low:
        return "remove one of the duplicate cards"
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cards_json")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ledger", help="kcs.md (or legacy authoring_ledger.md) with a ## KCs map")
    ap.add_argument("--source", help="extracted source markdown for quote grounding")
    args = ap.parse_args()

    try:
        cards = load_cards(args.cards_json)
    except ValueError as exc:
        print(f"validate_cards.py: {exc}", file=sys.stderr)
        return 2
    ledger = Path(args.ledger).read_text() if args.ledger else None
    source = Path(args.source).read_text() if args.source else None
    require_map = bool(args.ledger and Path(args.ledger).name == "kcs.md")
    errs, warns, info = check_cards(cards, ledger_text=ledger,
                                    source_text=source,
                                    require_kc_map=require_map)

    if args.json:
        print(json.dumps({"valid": not errs, "errors": errs, "warnings": warns,
                          "info": info}, indent=2))
    else:
        for line in info:
            print(line)
        print(f"\n{len(errs)} error(s), {len(warns)} warning(s)")
        for e in errs:
            print("  ERROR  ", e)
        for w in warns[:20]:
            print("  warn   ", w)
        if len(warns) > 20:
            print(f"  ... and {len(warns) - 20} more warnings")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())