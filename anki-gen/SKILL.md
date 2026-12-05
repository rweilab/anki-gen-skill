---
name: anki-gen
description: Generate evidence-based Anki flashcards from lecture notes, PDFs, PowerPoint, homework, textbooks, YouTube videos, and local recordings, and review them in a built-in local web page. Use when the user asks to make flashcards or an Anki deck, turn course material into cards, merge a deck, or study with spaced repetition. Outputs .apkg for direct import.
---

# Anki STEM Flashcard Generator

Generate atomic, evidence-based Anki cards from STEM material, review them in a local page,
and build an `.apkg`.

Harness-agnostic: `SKILL` is the directory containing this file. Install paths
(`~/.claude/skills/...`, `.opencode/skills/...`, `.agents/skills/...`) differ only by entry point.

`$WORK` is a fresh `.anki-gen-temp/<slug>-<YYYYMMDD-HHMM>` (deck name lowercased, `::`/spaces
→ `-`). Never reuse a previous run's directory; if it exists, pick a new suffix. Every artifact
lives there; the `.apkg` is the only new file in the caller's directory. Keep source files outside
`$WORK`; the extractor excludes it. If the caller pins the run to one folder, use
`<folder>/.anki-gen-temp/<slug>-<date>` for `$WORK`, keep the sources at the parent, and write the
`.apkg` to the pinned folder.

## Deck profiles

Two profiles share one pipeline; write `goal: concept|practice` in `intake.md`. Infer from the
prompt; concept is the default, zero questions is normal, and one is allowed only for two materially different decks.

| Goal | Card job | Gates | KC map |
|---|---|---|---|
| `concept` | durable recall, production, near-miss | base + concept | `type` required; family budget |
| `practice` | recognition/MCQ or production, caller-owned | base only | structural; no KC cap |

Practice decks are still source-grounded and reviewed; they skip concept gates only, and their
`Ceiling` counts examples/decisions, not cards.

## Run order and hard stops

1. **Route** — new deck, imported deck, or scanned source.
2. **Intake** — infer scope, depth, and profile; default high-yield and concept. Zero questions is
   normal; ask one only when genuinely ambiguous, never a battery. Write Scope/`Ceiling`.
3. **Extract** — one `pipeline.py --sources` call; wait.
4. **Author** — KCs first; one card per decision; one `cards.jsonl`; write.
5. **Gates** — one call; fix errors in one write; warnings are signals, not targets.
6. **Review** — URL first; human and adversarial may run in parallel; one write; re-audit if scope/KC/priority/card-set changes.
7. **Build** — budget/import. Cleanup/report.

**Never:** self-set `review: no review` on a first generation; unzip `.apkg` or the live DB; set
a concept `Ceiling` above the type-aware KC budget; use Python/sed/`cat` to assemble or patch
cards; run an adversarial pass before its review snapshot.

## Route first

- **New deck** from sources: follow the seven-step runbook below.
- **Existing imported deck**: read `references/revision.md`; use `scripts/revision.py` and
  AnkiConnect. Do not run the generation path. Deck spin-off is deferred; do not invent an
  AnkiConnect script for it. Never open, copy, query, or inspect the live collection DB, even
  read-only.
- **Scanned or handwritten source**: use the separate `image-vision` skill first,
  then the runbook.
- **Past Anki decks**: user inputs, not auto-ignore. Normalize path/name and route to merge
  (`--merge-existing`), live revision (`revision.py`), or ignore only when asked; never unzip.

## Quality kernel

These ten rules are the concept-deck bar. A practice deck may use recognition or MCQ, but still
needs source grounding, one decision, and an answer-first back. Read the relevant sections of
`references/card-writing.md` before writing; do not author from the source alone. If the harness
cannot select sections, read the file once at authoring, not at intake.

1. **Source-grounded.** Every card has a locator, or `source: "derived"` for self-contained math.
2. **One retrieval decision.** A wrong answer points to one thing to repair. A second card for
   the same KC must test a different decision; the same decision with the same answer is one card.
3. **One unambiguous cue.** Two experts would give the same answer; the cue does not leak it.
4. **Production, not recognition.** Concept decks only; no computed answer on the front.
   Practice decks may test recognition or MCQ.
5. **Conditions on the card.** Assumptions, units, and symbol definitions travel with it.
6. **Near-miss discrimination.** The card separates the target from a tempting alternative.
7. **Answer first.** The first back sentence answers the front; the why adds mechanism,
   consequence, mnemonic, or use.
8. **Every symbol defined** on the card, with units, and written in MathJax: `$P_{0}$`,
   `$v_{0y}$`, `$\rho_{\text{oil}}$`, `$V_{\text{disp}}$`. Bare `P_0`, `ρ_obj`, `V_disp`, or
   `Vsphere` is a defect: the validator warns and review rejects it. Code spans are exempt.
9. **Self-contained front.** No “shown,” “this circuit,” or “the slide” without the image on
   the front. No cross-card pointers.
10. **Media bar.** Full slide/frame by default; crops need confirmation; one image per card by
    default, up to two when both are needed; no title, outline, agenda, incomplete crop, or whitespace-heavy image.

A gate passing is not a quality certificate. The review is.

## The runbook

Seven steps; no parallel path. Read only the current step's reference; more context is not better.

1. **Intake.** Read the request and the chosen sources. Open only `survey.md` and the source
   table of contents for now; do not open `card-writing.md`, `review.md`, or `prompts.md`
   until their step. Read the learner-calibration fields in `survey.md`; if no learner context
   exists, assume beginner/cold and state it. Do not read the whole study log.
   Write `$WORK/intake.md`: deck name, learner context, sources, `goal: concept|practice`,
   image yes/no, `review: default|no review`, assumptions. Keep the fields `survey.md` names.
2. **Extract.** Run one foreground extraction with all chosen documents and media. Wait for it
   to return. Do not background a second extractor; do not read `sources.md` until it exists.
3. **Author.** Read the combined source (`sources.md` for documents, `transcripts.md` for video)
   once in full; use per-source files only for a narrow check. Add a `## Scope` section to
   `$WORK/intake.md` with a `Ceiling: N` line, and write `$WORK/kcs.md`. Then write
   `$WORK/cards.jsonl` in one pass per topic during initial authoring. One authoring format; no deck script.
4. **Gates.** Run one gates call. It writes `gates.json`, `review_plan.json`,
   `review_packet.md`, and `roi.txt`. Fix all errors in one whole-file rewrite, then run one gates
   call again. Do not run a separate validator after every edit.
5. **Review.** Start the web review and hand over the URL. Run one full-deck adversarial pass on
   the same packet when scope/KCs/priorities/card set are stable; wait for both, then apply every
   human/adversarial/ROI/debloat action in one whole-file write. A SPLIT needs a new card or a
   named card owning the dropped decision. If feedback changes scope/KCs/priorities/card set, run
   a fresh adversarial pass on the final deck. Only the caller can set `review: no review`.
   Resolve score-1/recall-fail actions; run one final gates call; build.
6. **Build.** Run one build call after the final gates call. It validates the real import.
7. **Cleanup.** Stop the review server, delete `$WORK` in full, leave only the `.apkg`.

### Commands

```bash
SKILL="<the directory containing this SKILL.md>"

# Step 2 — extract all chosen sources (foreground; one call)
python3 "$SKILL/scripts/pipeline.py" --sources <dirs-or-files> --out "$WORK"

# Step 3 — author writes intake.md § Scope, kcs.md, cards.jsonl first (no command).
# Step 3b — if images are on, index candidates once (cards.jsonl must exist).
python3 "$SKILL/scripts/media_index.py" "$WORK" --cards "$WORK/cards.jsonl" --per-card 2
# --per-card 2 is candidates, not attachments; attach one image per card by default, up to two.

# Step 4 — gates (exact errors, review plan, ROI)
python3 "$SKILL/scripts/pipeline.py" --cards "$WORK/cards.jsonl" --gates-only --out "$WORK"

# Step 5 — review (one server, background; then wait)
python3 "$SKILL/scripts/review_server.py" --cards "$WORK/cards.jsonl" \
  --plan "$WORK/review_plan.json" --media-root "$WORK" \
  --out "$WORK/review_feedback.jsonl" --done-file "$WORK/review_done"

# Step 6 — build + real import validation (after review actions are resolved)
python3 "$SKILL/scripts/pipeline.py" --cards "$WORK/cards.jsonl" --gates-only --build \
  --out "$WORK" --deck-name "Deck Name" --out-apkg ./Deck.apkg
# If images are on (default for slides/video/figure-bearing PDFs), append: --media --media-root "$WORK"
# Optional: --context; to merge a referenced .apkg: --merge-existing path/to/existing.apkg
```

`pipeline.py --sources` accepts directories and excludes `$WORK`. One call covers documents and
media; `--resume` continues an interrupted extractor. Report an unextractable source; do not switch
extractors or probe for Office/LibreOffice.

## KCs

A knowledge component is the thing being learned; a card is one retrieval rep. KCs are the
value and coverage model, not a per-card ledger and not a card-count quota.

Write `$WORK/kcs.md` before the cards:

```markdown
# KCs — Deck Name

| kc | type | claim | why | requires | evidence_quote | source |
|---|---|---|---|---|---|---|
| charge.current | concept | Current is charge flow; 1 A = 1 C/s | Reused by every current and power card | — | "1 ampere = 1 coulomb/second" | Slides 1 p.2 |
| nodal.supernode | boundary | A voltage source between non-reference nodes needs a supernode | One-card exception; one card is the complete decision | nodal.steps | "supernode" | Slides 4a p.24 |
```

Rules (concept profile unless noted):

- Every card names an existing `kc`. `type` is required in a new `kcs.md` and drives the budget.
- **Budget-2 families:** concept, mechanism, condition, procedure, derivation. A single-card KC
  there is an error: add a distinct decision or merge; do not add filler.
- **Budget-1 families** (fact, formula, definition, representation, schema, integration, boundary,
  error, metacognition, anchor) may be single when `why` makes the value case.
- **Fact index:** more than half the KCs fact/formula/definition, across more than one topic, is an
  error; a single-topic L1 fact/definition set is fine.
- `requires` resolves (comma-separated IDs); source-dependent KCs need an `evidence_quote`
  (`derived` exempt); duplicate claims are errors; a KC with no cards warns.
- **Practice:** `kcs.md` is structural, `type` is optional, and there is no KC cap.
- `type` is content, not a budget dial: a type change with an unchanged claim is an error. An
  all-2/budget-2 map is a review signal, not a target; check for padding/type inflation.
- No self-cap. The type-aware budget derives from type (32 KCs: 27 concept + 5 procedure = 64);
  `Ceiling` is a cap, not a target. `Over-ceiling: <reason>` covers a valid ceiling overrun only.

## Media

Images default **on** for slides, video, and figure-bearing PDFs/scans. Off only for a confirmed
text-only source or an explicit no; silence is not an opt-out. Keep images on after extraction unless
the caller opted out; attach only figures that show what the front asks.

- Write the cards first without media, or plan the media from the topic list. Run
  `python3 "$SKILL/scripts/media_index.py" "$WORK" --cards "$WORK/cards.jsonl" --per-card 2`
  **once**; it prints a compact ranked candidate list.
- Attach only a candidate that shows the thing the front asks about. Prefer the full slide or
  frame; a crop needs confirmation. One image per card by default, up to two when both are needed.
- `media_index.py` is a text shortlist, not a visual check. `direct` candidates may attach on
  high-confidence deterministic evidence: the caption, nearby source text, figure geometry, the
  media-index rank, or a previously verified figure. Use image-vision for `confirm` candidates
  and whenever you need to read labels, values, connectivity, or an ambiguous figure. `direct`
  means extraction quality, not semantic correctness.
- When you do use image-vision, give it the candidate batch once (or one batch per source if
  genuinely large); its own pipeline may make 3–5 verification calls per figure. No corpus
  pre-confirmation, no galleries. `vision_check.py` is one call per unique frame.
- No good image: leave it off; never lower the bar. If image-vision is unavailable, a small
  bounded main-model fallback is allowed for necessary images; label it **unverified**.

Media entries live in `cards.jsonl` as `{file, side, caption, source}`. Rewrite the file once
to add them; do not patch cards one at a time. Bundle with `--media --media-root`; the image
choice follows the source default.
For a scanned or handwritten source, use the separate `image-vision` skill first; it is the
only bulk-pixel path, and the normal media rule still forbids main-model bulk vision.

## Review

On the first generation, start the web review and hand over the URL. Only if the caller explicitly
declines, record `review: no review` and say "not manually reviewed; static checks plus the
adversarial pass." Never self-declare no review. On later changes, ask whether to reopen it.

Run the server in the background; hand over one sentence and the URL alone. Do not print card
text. The page asks the 1–5 score and a per-card recall flag. On “done”, run one gates call to
build the action skeleton, apply all feedback in one complete `cards.jsonl` write, fill
`review_actions.json` with canonical actions and set `"status": "resolved"`, then run one final
gates call and build. No feedback: no action file; build.

The full-deck adversarial reviewer is mandatory when a read-only subagent/task tool is available.
It may run in parallel with human review on the same `review_packet.md` when scope/KCs/priorities
are stable; do not rewrite cards while both run. Give it the packet only and ask for one action per
card: `KEEP | MERGE <n> | REANGLE: <decision> | CUT | SPLIT | ADD ANCHOR — card n — reason`.
It never rewrites. If human feedback changes scope/KCs/priorities/card set, the pass is stale:
run a fresh pass on the final deck. Formatting-only changes need no rerun; render one card.

Stop a stuck server with `curl -X POST <url>/finish`, never `pkill -f`. Score 1 is calibration
(“known / too easy”), not automatic rejection; score 5 is the only removal verdict. Fixable front
or image problems are a comment plus score 3/4, not score 5. Record score 2–4 comments in
`notes`; a diagram request gets a source image or an explicit “no source” note. A recall `false`
is handled like score 1: reangle, cut, or name the card that keeps the decision. The human review
is primary; the adversarial pass is secondary.

## Build, cleanup, report

The final gates call is the static check; the build validates the real import. It refuses a
missing `intake.md` § Scope, `kcs.md`, or `Ceiling`; `--allow-missing-artifacts` covers only those
missing artifacts and never skips review or budget. It also refuses a concept type-aware KC
overrun, an unjustified overrun, unresolved `review_actions.json`, a first-generation build with
no `review_done`, media risks, or validation errors. A practice build skips the card-ceiling/KC-cap
refusals; review still applies.
`--context` writes a dossier; otherwise the `.apkg` is the only output. Name it with `::` → `-`
(`COLD-TEST.apkg`).

After a successful build, delete `$WORK` in full. Do not create a source folder or keep the deck
script. Never delete a pre-existing file. Remove `scripts/__pycache__` if present.

Report:

```text
<path/to/deck.apkg>   ·   N cards
Budget: N cards / ceiling M / KC cap K (or n/a — practice)
Study first: <2–3 highest-weight topics, and why>
Assumed: <the one or two assumptions you made>
Quality: DONE / DONE WITH WARNINGS / NOT REVIEWED / BLOCKED — warning mix from gates.json
Review: human N/M (X%), U unshown; adversarial ran / not run
```

Do not narrate jargon — stage numbers, validator counts, or work-file names; plain-language status
is fine. Never quote card text; the review page is for that. For an expert caller, add validator
warnings, ROI reading, and what the review found. The `Assumed:` line is mandatory when you infer scope.

## Stop rules

- One foreground extraction; no `nohup` or second extractor. One write per topic batch, one media
  write, one post-feedback whole-file write. One gates call per batch, one repeat after a fix, one
  after review; build validates the import. One build.
- Never spawn a child `opencode` process or recursively invoke this skill.
- No deck scripts or ad-hoc Python/sed/`cat` to assemble or patch cards. Use the `write` tool;
  one `cards.jsonl`. No `.apkg` or live-DB inspection; imported decks use `revision.py`.
- One whole-file write for a global symbol/formatting or review change, never per card. The
  post-review write includes ROI/debloat decisions; no separate debloat pass.
- No adversarial pass before the review packet; parallel review is allowed, but rerun after any scope/KC/priority/card-set change. No self-declared `review: no review`.
- After a render/formatting change, reopen review or render one card.
- No reading `scripts/` unless a gate error names a confirmed script bug; use its `fix:` hint.
- No extractor/validator/media-index/builder script as a parallel path; use `pipeline.py`.
- Do not probe for LibreOffice/Office/desktop converters; report an unextractable source.
- No filler cards for a KC count; park the weaker candidate.
- Read `cards.jsonl` once before the post-feedback write; no other re-reads. Use `sources.md`
  headings plus `grep`/line ranges instead of every per-source file.
- If a command fails twice for the same reason, stop and report.

## References

Read each file once, at the step named. The rules above are the contract; references explain.

| File | Read | Carries |
|---|---|---|
| `references/card-writing.md` | before authoring | calibration, symbols, tier-zero, anchors, cloze, recallability, provenance, topic/objects, Procedure |
| `references/authoring.md` | before authoring | fields/shapes, `cards.jsonl`, KC map, media policy, JSON escaping, batching |
| `references/prompts.md` | optional; authoring/review | classifier and debloater only |
| `references/review.md` | review and follow-up | triage, score meanings, review actions, rescope |
| `references/survey.md` | intake and extraction | source survey, learner context, deck name |
| `references/video.md` | video sources | transcripts, playlists, frames |
| `references/slides.md` | PowerPoint sources | PPTX text, notes, embedded images |
| `references/rendering.md` | render/hard-break changes | MathJax, JSON escaping, night mode |
| `references/optional.md` | when relevant | programming decks, known gaps, deck audit |
| `references/revision.md` | imported decks only | AnkiConnect, snapshots, revert |
| `references/getting-started.md` | no sources found | beginner intro |
