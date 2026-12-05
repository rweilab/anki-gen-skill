# Test map

Read this before opening a suite. Keep negative fixtures local to the suite that
owns the rule; shared setup must not hide the defect being tested.

| File | Owns | Speed | External tools |
|---|---|---:|---|
| `hardening.py` | card validation, base/concept split, KC type/budget/fact-index/shape/evidence checks, display math/MCQ formatting, malformed JSONL, card fields, build/APKG, merge, cloze, changelog format, mutation probes, missing-anki honesty | 5s | anki, PIL |
| `revision_hardening.py` | fake AnkiConnect, attach/audit/plan/apply/revert/snapshots | 4s | none |
| `context_hardening.py` | dossier pack, schema, previews, archive, resources | <1s | PIL |
| `pipeline_hardening.py` | pipeline extraction/build/gates/merge flow, concept/practice profiles, type-relabel guard, warning categories, review-packet hashes, review actions, packet, shape, mixed sources | 2s | ffmpeg |
| `video_hardening.py` | captions, playlist range, frames, labels | 7s | ffmpeg, tesseract |
| `visual_hardening.py` | visual scoring, PDF figures, media index, vision bridge | 2s | PyMuPDF, PIL |
| `slides_hardening.py` | PPTX text/notes/images and rejections | <1s | PIL |
| `local_media_hardening.py` | sidecars, audio-only, model selection, local WAV decode | <1s | ffmpeg |
| `quality_precision.py` | validator false-positive floor, same-decision/cloze precision, ROI duplicate candidates | <1s | none |
| `install_test.sh` | installer/upgrade and key preservation | smoke | bash |

Canonical ownership:

- notetype/order/card identity: `hardening.py`
- AnkiConnect behavior and snapshots: `revision_hardening.py`
- dossier format and archives: `context_hardening.py`
- pipeline flag passthrough, concept/practice gates, type-relabel guard, warning categories, combined sources, media state/resume, review actions, packet, shape, mixed sources: `pipeline_hardening.py`
- prerequisite depth order and soft-duplicate candidates: `hardening.py`, `quality_precision.py`
- changelog format guard: `hardening.py`
- per-video progress and playlist resume: `video_hardening.py`
- vision confirmation selection: `visual_hardening.py`
- review plan staleness, review page, and UI text: `scripts/smoke.sh`

Run one suite directly while iterating. `bash scripts/smoke.sh --fast` runs the
core path; full `bash scripts/smoke.sh` runs media, video, dossier, revision,
installer, and no-litter gates before handoff. The maintainer cold audit uses
`tests/fixtures/cold_audit_notes.txt` and expects 15–25 cards across 3+ topics.
Re-run the PH2023 course prompt (course files live outside this repo) after a skill edit to verify the injected prompt
contains `## Deck profiles`, zero questions for an already-specified deck,
normalizes referenced `.apkg` decks instead of auto-ignoring them, and shows
`kc-shape`/`warn-mix` in the gates output.
