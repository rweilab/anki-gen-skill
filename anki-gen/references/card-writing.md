# Card-writing detail

This is the working detail behind the ten hard rules for the **concept** profile. Read the part
you are about to write against, not the whole thing. A practice deck may use recognition/MCQ; it
still needs source grounding, one decision, and an answer-first back.

Sections: symbols · tier-zero · anchors · front/back length · course language · calibration ·
retrieval success · cloze · backs explain · provenance · Procedure · cross-card pointers ·
topic/objects · KC.

### Every symbol is defined on its card

If a front or back contains symbols, the back defines each with units — `N` = total atomic
lattice sites, with the required density units named. "Identify all variables" is an exam
objective, so a formula card without the glossary tests half the thing. `validate_cards` reports a warning for symbol-heavy L1/L2 cards with no
structural glossary or definition line; the review checklist still asks for one.

Write symbols in MathJax, not plain text: `$P_{0}$`, not `P_0`; `$\rho_{\text{oil}}$`, not
`ρ_obj`; `$V_{\text{sphere}}$`, not `Vsphere`. Use `\text{}` for descriptive word subscripts.
Code spans are the exception. A bare `X_y` outside math is a defect: the validator warns and
review rejects it.

### Display equations, not one-line derivations

A formula on its own line is rendered as a display block automatically. Use that for anything with
a fraction, integral, sum, limit, or more than a few symbols; keep inline math for short relations
such as `$F=ma$`. In display, use `\frac`/`\dfrac` (not `\tfrac`) and `\text{}` for word
subscripts. For a multi-step derivation, use `aligned` with `\\` and align on `=`:

```latex
$$
\begin{aligned}
V &= \frac{1}{4\pi\epsilon_0}\frac{q}{r}, \\
E &= -\frac{dV}{dr}.
\end{aligned}
$$
```

Do not pack a derivation into one line or a sentence. Complex inline math warns; standalone math
auto-displays. The renderer owns the conversion; write `$...$`/`$$...$$`, not `\(...\)` in
cards.jsonl.

### Every card belongs to a KC

A card is one retrieval rep. `kcs.md` owns the KC/value contract; `authoring.md` owns fields.
A single-card KC is allowed only for a budget-1 family (anchor, boundary, integration, error,
metacognition, fact, formula, definition, representation, schema); concept/mechanism/condition/
procedure/derivation singles are errors. Add a distinct decision or merge; no filler.

### A tier-zero card comes before the formula cards

One conceptual card before each topic's formulas, answering the question a student has before
meeting any notation. Bad: "What is the equilibrium vacancy concentration formula?" Good: "At the
atomic level, what happens, and what three things control how many empty sites there are?" It must
be answerable without the vocabulary; the back names the factors in plain language before any
equation; mark it `tier_zero: true`.

### Anchor cards for shared vocabulary

A deck is a dependency graph. Five cards querying a term no card defines is a single point of
failure — blank on the definition, all five unreachable. Audit every noun the deck leans on: the
named structures (SC/BCC/FCC/HCP), Miller index vs direction index, course terms (Burgers vector,
interstitial, grain size number), any acronym used twice. Add the anchor before the dependants:
`28 atoms/cell …` → add `27 what are the four common structures, and what distinguishes them?`.
**An anchor answers "what is this and how is it different from its neighbour", not a bare
definition** — contrasting FCC against BCC gives a handle for every later card.

### Match the front to the back's length

A yes/no front ("Is a 1p state possible?") can be answered in one word while its back is a
paragraph, so the paragraph is never read. Demand the mechanism ("Why can there be no 1p state?")
or cut the back. The validator warns on any yes/no front; the review packet carries front/back
word counts so the adversarial reviewer can judge length.

### Speak the course's language, not the textbook's

A card must be answerable in the vocabulary and notation the course uses. Three ways to break it,
all of which read sophisticated and land blank:

- **Named things the course never named.** If the source never says "Pauling's formula", don't
  invoke it — it adds a retrieval step the learner never took. Use the course's term (*percent
  ionic character*, *grain size number*). Attribution is fine in a back, never on a front.
- **Notation standing in for prose.** Symbols do no work a sentence wouldn't do better, unless the
  notation *is* the content (Miller indices, quantum-number labels, formula recall). State the
  concept in words — an energy curve's shape is not symbol-bound.
- **Unearned prerequisites.** Don't put a value, name or prior concept on a front the learner may
  not have — "why does the formula give MgO three-quarters ionic?" quietly needs electronegativity
  differences. If values are printed on the question, say so in the back.

Check every front: could a student who attended every lecture answer it, using only the
lecturer's terms?

### Retrieval success is the currency — report on it

Per the **bifurcation model** (Kornell & Bjork), a retrieved memory strengthens and a non-retrieved
one gains nothing beyond a re-read. Feedback makes testing known material safe, but **a deck's
value is not its size — it is the fraction of cards you actually fail.** Cards you ace are
maintenance cost paid forever. Two habits destroy that signal: **testing what you already know**
(learners self-test the easiest items and restudy the hardest — backwards; Tullis et al. 2018),
and **assuming coverage is coverage** (a 60-card deck you fail 5 of is worth less than a 30-card
deck you fail 12 of). On handover, say where to spend: which topics are anchors you own, which
cards are worth burning time on.

### Use cloze for enumerations, not prose

Cloze is right for exactly one thing: an enumeration whose items are *separately examinable* but
benefit from *shared context*. Splitting into Basic cards gets scheduling but loses context; cloze
gets both. Do not use it for prose (nothing to delete), concept cards, or a single formula whose
whole answer is the deletion.

**Four constraints that bite:**

1. **No math inside a deletion — above all no braces.** Anki's cloze parser ends a deletion at the
   **first** `}}`, so `{{c4::$a = \frac{4R}{\sqrt{3}} \approx 2.31R$}}` closes at the `}}` inside
   `\sqrt{3}}` and leaks the rest onto the front. Not a regex detail — Anki's real parse, and
   **unrecoverable by brace-depth counting**. Delete a word, never an expression: `edge length a =
   {{c1::2R}}`. Unicode `√`, `≈`, `·` render fine and carry no braces: `a = {{c1::4R/√3}}`. If
   the answer is a braced symbol (`{hkl}`), show the symbol and blank the words, or move it to the
   back. The validator and `check_cloze_braces()` both reject it.
2. **Delete the answer, not the question.** Removing the *term* and leaving its description tests
   recognition; you want production. Show the symbol only when it cannot legally sit in a deletion,
   and say so in the back.
3. **Every blank must state its expected answer.** `edge length [...]` is unanswerable — with what,
   in what form? Write `{{c4::4R/√3 ≈ 2.31R}}`, or name the form (*edge length a, in terms of R*).
   Apply to units, precision, and which quantity is meant.
4. **Every deletion needs a label and context.** A bare value is not a cloze. Name the role in the
   sentence, especially in a multi-field row:

   `Metal film — Tolerance: {{c1::0.01–5%}}; Power: {{c2::0.05–3 W}}; Typical use: {{c3::precision}}.`

   Anki creates one card per deletion; each must still be answerable from the same labels and
   surrounding sentence. Bad: `Metal film — {{c1::0.01–5%}}` with no “Tolerance” label. Do not
   cloze a whole definition or a computed answer. A prose enumeration is its own context; the
   label check applies to field-like rows (a line or table with several blanks).

**Constraint 3 holds for every free front, not just cloze blanks** — it is about the *retrieval
target*. A compound front is fine, but every clause must state what kind of answer it wants.
**Comparison/ranking fronts must embed the decision data** (a table, raw digits, or `$math$`) so
the learner can decide without a lookup; `validate_cards` warns when one has none (some are
legitimate pure recall). The builder routes on `card["cloze"]` and validates deletion count and
brace balance.

**The build goes through Anki's own library.** `build_native.py` has Anki create the notetypes
and notes and zips the collection Anki wrote. **Do not reintroduce genanki.** `validate_apkg.py`
runs a **real import** first — the only proof a deck opens is that something opened it.

### Write for the version of you who has forgotten

Every failed review re-reads the card cold, so the reader is a future you who lost the context
months ago and must re-enter in one pass. Optimise for *re-comprehension*, not elegance. The test:
one re-read, and you know what is asked without re-parsing. One idea per card — not one *atom*;
facts that always travel together stay together. Cut ornament, not mechanism: the "why" and the
trap are load-bearing; the second worked example and the restatement are not. **Expertise reversal
from the writer's side:** the reader is always a novice, because they have forgotten.

### No cross-card pointers

A back must never defer to a sibling. "See the magnitude check card"/"as shown above" fail because
**each card is reviewed alone**, and the target may itself be cut. This is structural, not a stale
reference; **write the information instead**. Required duplication is correct (glossaries repeat);
a pointer is the same mistake inverted and fails silently.

### Backs answer, then explain

A back that restates the front tests a string. **The first sentence must answer the exact question.**
If the front asks “which enzyme/law/step,” name it first, then explain. A true explanation that never
states the requested answer is a broken card. After the answer, add at least one of: why it works,
intuition/analogy, glossary (hard rule 8), boundary. Prefer sentences; if a student who skipped the
lecture could not follow, it is too thin. Use a glossary/next-step line for neighbours; do not bury
the answer.

**A why must do work.** Pass this test before writing it:

1. Does it name a consequence, mechanism, mnemonic, or real use? If it only restates the value,
   position, quadrant, or front, delete it.
2. Does it separate this card from its siblings? A paragraph repeated on every value card is a
   concept card, not a why. Put the shared explanation on one tier-zero/anchor card and leave the
   individual values bare.
3. Does it explain jargon before using it? If you say page, sector, register, MIPS, 8086, or
   three-phase, define it in plain English or leave it out.
4. Is history doing explanatory work? Keep it only when it explains why the standard or number
   exists; do not append a history line to every card.
5. Would you keep this line if you were the learner? If not, delete it. A bare `2^3 -> 8` is better
   than a padded restatement.

Good hooks are concrete: `2^10 ≈ 10^3`; `2^6 = 64` gives Base64 its alphabet; `2^16` is the
64 KiB segment; `2^32` is the IPv4 space; `2^3` is one octal digit. Positional restatements
(“45 degrees past vertical…”, “512-byte sectors are common”) explain nothing.

### The recallability test — no front may demand a computed answer

**Before writing any card: could a student answer this honestly from memory after one careful
reading?** If the answer needs a multi-step calculation, the card is invalid — the most common way
a STEM deck goes wrong, and it fails *quietly* (reasonable, well-formatted, correct, useless). The
tell: the front supplies given data **and** asks for a value **out**. Inputs belong on fronts;
outputs-of-your-calculation do not.

```
BAD   Copper at 1000 °C: ρ = 8.4 g/cm³, A = 63.5 g/mol, Q_v = 0.90 eV.
      What are the correct values of N and N_v?        -> work it out, not recall.
BAD   33 g Cu and 47 g Zn. What are the atom percents?  -> the only way is algebra.
GOOD  Why does copper's atom percent come out above its weight percent in a Cu–Zn
      alloy, and which way does that run for zinc?      -> recallable; numbers in the back.
```

**The automated check is a backstop, not a substitute.** `validate_cards.py` catches the explicit
"given data, value out" shape and is **blind** to demands phrased without given data ("what percent
ionic character do MgO and CH₄ have?" still needs the Pauling formula). A broader rule was tried
and reverted — it fired on recallable table cards ("what are the APF values for SC, BCC, FCC and
HCP?"). **So a clean run does not mean every card is answerable**; per-card review is required.

**Front the *concept, method, relationship, direction of an effect, or common error*; put worked
numbers in the back as a worked example, not "the answer you must produce".** Legitimately
recallable numbers — fixed constants, table values (atoms per cell, coordination numbers, APF,
Boltzmann constant), course reference values — are fine. The problem is never *having* a number;
it is *producing* one. Don't put an artifact the learner isn't looking at on the front ("the slides
state…"); state the data and cite the source in the footer. Don't phrase a question so it only
makes sense as a computation — ask about the *structure* of the answer.

**Reject → rewrite** — the writer and verifier both work from this, its only copy:

- ❌ "Solve ∫x²dx" → ✅ "What is the power rule for integration?"
- ❌ "Calculate the Jacobian of..." → ✅ "What does the Jacobian determinant represent?"
- ❌ "Prove that..." → ✅ "Why does the Jacobian determinant give volume scaling?"
- ❌ "Calculate the eigenvalue of..." → ✅ "When is a matrix diagonalizable?"
- ❌ Multi-step computation on the front → ✅ "What are the steps of Gaussian elimination?"
  (Procedure layer)

Concept cards test **understanding, application, boundaries** — never mechanical computation;
practice may use recognition/cued selection.

**The usable band.** Target a card the learner can answer after one careful read but not instantly:
effortful, successful retrieval. **Too easy** is recognition, a yes/no, the answer already on the
front, or a cloze blank whose word is visible in the same sentence. **Too hard** is a computation,
several decisions in one card, an anchor the deck has not introduced, or a cue that does not name
its target. The band is a judgement, not a score; the gates catch only the deterministic shapes.

The adversarial and debloat passes use the same three questions: answerable after one read, one
decision, distinct from a sibling (or a deliberate contrast).

### Retrieval angles and density

Pick the angle that tests what is hard about *that* knowledge; do not generate one card per angle.

| Angle | Asks |
|---|---|
| Explanation | why does this hold? |
| Comparison | what separates two similar things? |
| Recognition | what in the problem signals this method? |
| Applicability | when does it hold, when does it break? |
| Prediction | which way does the result move? |
| Interpretation | what does this curve, plot, or result mean? |
| Sensitivity | which way does it move, roughly how much? |
| Limiting behaviour | what happens as a parameter goes to 0 or infinity? |
| Sanity check | does the answer make sense; what would flag it wrong? |

This is a menu, not a checklist. Most concepts want one angle; a few want two. Six near-cards
from one topic is padding. The intake scope is the brake, not the card count.

**One card per distinct decision.** Before a second card for a KC, name the different decision it
tests (definition vs boundary vs failure vs next step). If it is the same decision and the same
answer, it is one card. A different cue on the same answer ("what is it" vs "why does it hold") is
a different decision and stays. The same-decision gate errors on the first shape; the debloat pass
owns the second. A third card for one KC is padding unless the KC map is split. The concept build
refuses a deck above the type-aware KC budget (derived from type); a topic over the healthy range
is a scope signal, not a target. Practice decks use the caller's count and skip this cap.

### Every card carries a provenance footer

Source-dependent claims cite where they came from with a locator; a repeatedly-failing card must
say where to read around it, and "the lecture" lets the learner find nothing. The locator goes in
`source`; the builder renders it as a quiet footer. The knowledge component in `kcs.md` carries
the `evidence_quote`; the gate checks that quote against the extracted corpus. `derived` is the only
exemption. `validate_cards.py` **errors** when a card's `source` is missing, and warns when a real
source has no page, slide, question, or chapter.

```
Ch 4 · Lec 10 Q7
Ch 3 · Lec 08 Q2–3 / HW 1 Q3
Ch 2 · Lec 04 Q11 / slide 95
```

- **`source: "derived"` is for self-contained math and definitions.** `2^3 = 8` or
  `sin 30° = 1/2` does not need a textbook citation. Use the marker; the footer is omitted.
  Never invent a citation just to satisfy the field.
- **Cite source-dependent claims.** Course notation, values that could vary by source, figures,
  historical specifics, and worked examples still need a locator.
- **Only cite what the learner can open.** "The slides state…" points at a deck they are not
  looking at while reviewing. Cite the *problem*, not the artifact: put the numbers on the front so
  the card stands alone, cite the lecture and chapter underneath.
- **Never invent URLs.** No fabricated YouTube links with confident timestamps — if you have not
  opened it, do not cite it. Omit rather than guess.
- **A standard misconception the source never states is not source-grounded.** Omit it, or mark it
  plainly as general knowledge and keep it separate from the sourced claim.

### Fronts must stand alone

If a front says **“shown,” “this circuit,” “the figure,” “the example,” or “the slide,”** the
image must be on the **front**, or the needed data must be in the front text. A back image does not
make the front answerable: the learner sees the front first, with no back image. This is also why
“mesh 1 of the slide’s example” is not a valid front.

A method-intro card that only asks “what does X find first / what law does it apply?” is usually a
table-of-contents card. Rewrite it around why the method reduces unknowns, or fold it into the
topic’s Procedure card.

### The topic is a chapter name

`topic` is the table-of-contents heading, not a layer code, section number, or subtopic.
`objects` is 0–2 broad cross-topic buckets; `[]` is normal. See `authoring.md` for the field
contract. A topic with 1–2 cards is usually a subtopic; merge it into the parent unless it is a
real chapter.

### Deck-wide uniqueness, without a card cap

These are the axioms behind `similar_answer_pairs()` and the ROI report. They are about distinct
retrieval targets, not about keeping a deck small. The ROI report lists overlap and duplicate
*candidates*; it never cuts, and a deliberate contrast stays.

1. **One card, one retrieval.** Judge by the answer and source, not by front wording.
2. **Contrast pairs are not duplicates.** Stack vs heap and bounded vs unbounded inversion must
   stay separate; the ROI report's overlap signal is a candidate, not a verdict.
3. **A scenario card must add a decision.** If it repeats a definition with a story, merge it.
4. **An enumeration is one comparison card unless each item changes a decision.** Five heap
   variants with distinct failure modes can stay; five names with the same consequence should not.
5. **API trivia is reference material unless it changes a decision.** It inflates a deck without
   adding interview reasoning.
6. **Review score 1 is trim/merge evidence, not a request for more cards.** Additions are allowed,
   but they need a visible net delta and a matching cut or an explicit user request.
7. **Source density is not a card target.** A 10–15 minute lecture usually yields a handful of
   distinct decisions, not 14 restatements.
8. **Media is concept-level.** A canonical diagram may appear on several related cards; uniqueness
   is not a requirement.
9. **Front-visible tags cannot be the answer.** See “The topic is a chapter name” above.

### The Procedure layer tests *decisions*, never solutions

The recallability test stands. The Procedure layer is the specification of what a procedural card *may* ask — the
retrieval target is always a **decision**, never a worked result. Two shapes, no others:

**Shape A — method selection.**
```
Front: [problem statement, display LaTeX]
       **Which method applies here, and what condition selects it?**
Back:  the method, named, plus the criterion that identifies it.
```

**Shape B — next-step prediction.**
```
Front: [problem statement, display LaTeX]
       [the state reached so far, display LaTeX]
       **What are the next steps?**
Back:  the next bounded step only — never the remainder of the solution.
```

**The front must state its demand.** A problem plus a halfway state is ambiguous about whether to
finish, name the next step, or name the method; without the explicit question the retrieval target
is a guess, and a guessed target is graded wrong for the wrong reason.

**Equation sheets, not arithmetic.** Selecting from a visible equation sheet is Shape A: show the
sheet and ask which equation applies and what condition selects it; exact-equation recall is L1/L2,
not Procedure. Remove generic “calculate” instructions, and keep final numeric values in the
problem set.

**Guardrails — all five:** (1) one decision per back — three sub-decisions is three cards; (2)
bounded fronts — the learner reaches the decision from the state shown, not by working the
intervening algebra; (3) `objects: ["procedural"]`, so procedural load can be filtered independently
(`tag:procedural`), not a subdeck; (4) density cap — a handful per topic, at recurring
decision points, not one per problem; (5) the "practice problem in disguise" test — a complete
worked solution on the back is a problem-set item wearing a card's clothes, send it to practice.
`validate_cards.py` warns on a Procedure front with no `?` — the mechanical proxy for "states its
demand"; a warning because a demand can be stated without one, but look at that shape first.

**Why this exists.** Recognising which method applies, and what the next move is, is high-yield for
STEM; a card that merely relocates a problem set into Anki adds review burden without retrieval
value. The guardrails *are* the design: a 20-step derivation with one answer is not a hard card, it
is an unusable one. **Recorded so it is not resurrected:** a "Procedure Cloze" used *as a decision
card* (`Step {{c1::1}}: ...`) tests sequence recognition, not decision-making — use A or B. (A
"Type-in" notetype never existed in the build.)

**L2 procedure walkthrough (allowed, separate).** For a cold learner who needs the shape of a
procedure, one L2 cloze card may lay out the procedure and blank 1–3 **middle** steps. Keep the
first and last steps visible so the flow is the context; label every blank; use one card per
procedure, not one per step. This teaches familiarity with the procedure, not method selection. It
is not a Procedure card, does not get `objects: ["procedural"]`, and does not replace A/B. Drop it
when the learner already knows the procedure.

---

## Calibrate before you write a single card

**Define every symbol (hard rule 8) and answer-first backs (hard rule 7) are novice-tuned.** For someone who
sat through the lectures the same support becomes *redundant processing* — the **expertise
reversal effect** (Kalyuga et al. 2003): guidance essential to a novice can hurt an expert.
Establish this first, because it changes how much a back carries:

| Learner | Back should | Glossing | Worked examples | Boundary (L3) framed as |
|---|---|---|---|---|
| Cold, or re-entering after a gap | full mechanism, every symbol defined, an analogy | always | more than one | **the failure** — what breaks, what it costs |
| Attended the lectures, cramming | the distinction and the trap; assume the vocabulary | only for symbols the course flags | one, at most | **a decision** — which move, which condition, which way the result moves |
| Already strong, narrow weakness | the boundary or the exception | never | none | **the boundary** — where the limit lies |

**The last column is a calibration preference, not a hard rule.** "Spot the error in this finished
answer" and "which move do you make here" are both legal L3s and *not the same card*: a learner
who rejects a diagnosis-shaped L3 reads it as a trap, not a decision. Reframe the front around
the decision, keep the trap in the back. A 5 with "I'd rather have a procedural question" is the
learner picking a column, not rejecting the topic.

**Over-scaffolded deck signal:** the learner says it *deviates from what they need*, or a front
"doesn't make sense" — expertise reversal as disengagement, not a phrasing bug. Reach for less
scaffolding before simpler wording.

**Calibration governs BACKS only. Fronts are never calibrated down.** A front must be answerable
**instantly, from memory, by the person this deck is for**:

- **Name the concrete things.** A metaphor the source never named ("why does the chain matter?")
  is unretrievable for novice and expert alike — say which chain.
- **Never ask for an abstraction from nothing.** A front may ask the learner to *use* a concept,
  or distinguish things named on the front — not invent the framing first.
- **Terseness is not the goal.** Aim for no unresolvable reference, not a short front.

Same test as speaking the course language: could a student who attended every lecture answer it, using only the
lecturer's terms? If a *front* fails that, no back calibration saves it.
