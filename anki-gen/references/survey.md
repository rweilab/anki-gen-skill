# Source survey

## Source survey — decide scope before cards

The user is told **which material will be used, and why, before any cards exist.** Never start
extracting on the strength of a directory name. If the caller already named the deck and the
sources, proceed and state assumptions; stop only when scope is genuinely ambiguous. **Infer by
default.** A broad request uses high-yield unless the caller says **exhaustive/all/no omissions**;
"comprehensive" does not force a question. Concept is the default profile; use practice when the
prompt says practice/MCQ/drill. Ask at most **one** question only when two materially different
decks are possible and the prompt cannot choose; never a multi-question battery. Report:

| State | Why it earns a line |
|---|---|
| Each candidate source — lecture deck, homework, answer key, textbook, notes | the user may not remember what is in the folder |
| What it covers | so a scope mismatch surfaces now, not after the deck is built |
| **Use / use with caveats / skip, and the reason** | the user is approving a judgement, not a file listing |
| Extraction quality — text layer vs scanned | a scan needs OCR and degrades; say so |
| Anything that would leak answers onto fronts | an answer key puts worked numbers where a front must not have them |

**Name the material shape** — single PDF, PowerPoint, nest of directories, mixed formats,
conflicting answer keys, scan with no text layer, video URL/playlist — and say what you will do
about it. PPTX is read as text/notes/embedded images; vector slides are cited, not rendered.

**Past Anki decks are user inputs, not noise.** Normalize each deck reference to an absolute path
and deck name, record it under `decks` in `intake.md`, and route it: merge an `.apkg` with
`--merge-existing` at build, revise a live deck with `revision.py`, or ignore only when the caller
asks. Never unzip or inspect `.apkg`. Ask one route question only if merge/revision/ignore is
genuinely ambiguous.

**Video or local media.** If the request contains a YouTube video/playlist or a local recording,
infer title, language, and playlist range from the prompt/metadata; ask only when a missing or
ambiguous file/range would change the deck. Images default on for diagram-bearing video.
- report title/channel/duration and whether captions are manual or auto;
- a playlist defaults to the whole playlist; ask for x–z only if the prompt names it or scope is unclear;
- no separate "pull frames?" question: use the source/image default, with the bounded
  image-vision fallback from `SKILL.md`;
- if the caller supplied a URL, extract it first; search only around a missing/incomplete source;
- if the user gave a description rather than a URL, use it as the seed for **one** bounded search,
  prefer the official channel/playlist/course page, and record the URL and why in `intake.md`;
- if the user said “find it,” search and prefer the official channel/playlist; proceed only when
  the match is strong, otherwise ask one confirmation;
- if captions fail or a visual topic has no images, use the video title/description for one
  official companion article/slides search; register it as a source, do not auto-attach its images;
- if the recording is audio-only and the caller asked for diagrams, say so: audio-only files cannot
  supply frames; use PDF figures or skip the image request;
- YouTube: no Whisper; a caption-less or rate-limited video is still registered and frame-scanned. Mark it and report the limitation; do not invent timestamps.
- Local: sidecar captions first; otherwise faster-whisper or whisper.cpp locally.
  No cloud upload. The whisper.cpp model downloads on first use.

**Write the answers to `$WORK/intake.md` before leaving the survey.** The extraction, authoring,
and review steps read this instead of re-asking:

```markdown
# Intake
- deck: <caller's deck name>
- learner: beginner | power
- goal: concept | practice (default concept)
- minutes/day: <number, or unknown>
- calibration: cold | attended | strong
- reference: none | given | memorized
- sources: <chosen files/videos/playlists>
- decks: none | <path(s)> (merge | revision | ignore)
- video: none | <url> | playlist | items x-z
- images: yes | no
- review: default | no review (caller's explicit instruction only)
- assumed: <one line per assumption>
```

`pipeline.py` reads the `goal`, `images`, and `review` lines; keep those exact. `goal` selects the
deck profile: `practice` runs the base gate layer and uses `Ceiling` as an example/decision count,
not a card cap; anything else is concept. `minutes/day` informs scope; `calibration`/`reference`
prevent guessing. Images default on; off only for confirmed text-only or explicit no; silence is
not opt-out.

**Read the course’s learner context.** For a long `STUDY-LOG.md`, read the header and calibration
only, not the whole file. `AGENTS.md`/`CLAUDE.md`/`README`/notes-to-self are cheap sources of
recurring errors and learner level; “I keep mixing wt% and at%” beats another lecture deck. Report
scope/scaffolding changes, or say none were found.

## Extraction

Use **one synchronous** `pipeline.py --sources <...> --out "$WORK"` call with all
chosen files and media. Directories split by type, so a PDF beside a recording is not skipped; never
start a second background extractor. Single-source diagnosis: `extract_pdf.py`; `--date-filter`
limits directories. PPTX text/notes/images parse without Office.

Never pass the course root when `$WORK` is inside it; extraction recurses into generated files. Pass
explicit subdirectories.

Batch writes `manifest.json` and `sources.md`. Read `sources.md` **once in full** when classifying;
a per-source `.md` is only for a narrow check. Cite the file (“Lec 04 · p.12”), not the directory.

Video and local media are owned by `references/video.md`: the preferred path is
`pipeline.py --sources "<url-or-local-path>" --out "$WORK" [--images auto|yes|no] [--model auto]
[--whole-playlist | --items 2-5] [--title "..."]`; `extract_video.py` is the single-source
diagnosis path.

**Deck audit is opt-in; never offer it.** Only when asked (“is there a deck”, “check online”, “merge
with what exists”, or `audit_web: true`). Modal outcome: generate your own; a real Callister deck
scored 58/100. It pays only when a good deck already exists.

**Deck naming is the caller's.** Infer it from the prompt and folder; suggest a shape only when
no name is present: `SCHOOL::CIRCUITS::TOPIC`. Their wording is the name, flat included;
`--deck-name` is required at build. Impose no convention. A silent `"Default"` fallback once let a
valid deck land somewhere nobody finds. A `::` nests; Anki matches deck names case-insensitively.

**If the caller already named the deck and the sources, proceed.** State assumptions in the
report; do not add a blocking question. Stop only when two materially different source sets or
profiles are possible and the prompt gives no default. The survey's value is that the sources are
right, which the caller corrects from the report as cheaply as from a question.

Default inferences: high-yield depth; concept profile; first-half/current-exam scope from the deck
name and prompt; images on when the sources contain figures; referenced decks normalized to
merge/revision/ignore unless the prompt says otherwise. The one question, if any, bundles the
remaining choice (do not ask range, depth, profile, and past decks separately).
**Why this is a gate, not a summary:** coverage is decided here, by which sources get used — a
deck built from the wrong two lectures is not something better cards can repair later.

**Scanned or handwritten sources.** If a PDF has almost no text layer but images, say so in
the survey. The options are: read it with `image-vision` (Gemini, if available) and build from
the transcription, or skip that source. Do not propose a deck from empty text. A structure or
reaction answer may need a verified image or a manual Anki addition.

