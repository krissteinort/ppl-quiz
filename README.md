# ppl-quiz

Practice tests from the Polish CAA (ULC) PPL(A) question bank.

The bank is a bilingual Polish/English PDF in which the correct answer is
always listed first. This script parses it to `questions.json`, shuffles
the options, and quizzes you.

## Website

Open `index.html` (or the GitHub Pages site) for everything in a browser:
the question bank quiz (`quiz.html`), flashcards and the calculation
drills, linked by a nav bar (`nav.js`). The quiz has a practice mode with
instant feedback and a timed exam mode, and remembers your answers in the
browser so you can retry the ones you got wrong.

The quiz reads its questions from `bank.js`. After changing either bank or
`SCHOOL_FIXES`, regenerate it:

    python3 build_web_bank.py

## Setup

    pip install pdfplumber
    python3 ppl_quiz.py parse        # downloads the PDF and builds questions.json

## Use

    python3 ppl_quiz.py stats                     # questions per subject
    python3 ppl_quiz.py test                      # 20-question interactive test
    python3 ppl_quiz.py test -n 40 -s 010         # 40 Air Law questions
    python3 ppl_quiz.py test --lang both          # show Polish alongside English
    python3 ppl_quiz.py test --print              # sample_test.txt with answer key

Pass mark is 75%, as on the real exam.

## Subject codes

Pick subjects with `-s <code>` after `test`; repeat it to mix subjects,
leave it out for all of them.

| Code | Subject |
|------|---------|
| 010 | Air Law and ATC Procedures |
| 020 | Aircraft General Knowledge |
| 030 | Flight Performance and Planning |
| 040 | Human Performance and Limitations |
| 050 | Meteorology |
| 060 | Navigation |
| 070 | Operational Procedures |
| 080 | Principles of Flight |
| 090 | Communications |
| 100 | General / Operational (ULC bank only) |

## School bank

`school_question_bank.json` is an export of a flight school's question
banks (English only, 9 subjects). Select it with `--bank`, which goes
before the command; subjects use the codes in the table above:

    python3 ppl_quiz.py --bank school stats              # questions per section
    python3 ppl_quiz.py --bank school test -s 050        # Meteorology quiz
    python3 ppl_quiz.py --bank school test -n 30 -s 010  # 30 Air Law questions
    python3 ppl_quiz.py --bank all test -s 080           # both banks mixed

A few questions were damaged by the export; `ppl_quiz.py` repairs them on
load (see `SCHOOL_FIXES`).

## Flashcards

Open `flashcards.html` in a browser (no server needed) to drill terms and
definitions. Flip a card with Space or a click, then press → if you knew it
or ← if you didn't. Cards move through five Leitner boxes: a card you know
comes back after 1, 2, 4, 8, then 16 days, and a missed card goes back to
box 1 and comes up again later in the same session. New cards are capped
per day (20 by default).

Progress is saved in the browser. To move it to another browser or
computer, use **Export progress** at the bottom of the page and **Import
progress** on the other side; importing replaces what that browser had.

The terms are in `glossary.js`, tagged with the subject codes above. To add
your own, append an entry to the list:

    { subject: "050", term: "QNH", definition: "..." },

## Altimetry

Open `altimetry.html` in a browser for QFE / QNH / 1013 practice. The
**Understand** tab has an interactive diagram of the three altimeter
settings, a high-to-low example and a density altitude calculator. The
**Practise** tab generates calculation and concept questions and shows a
worked solution after each answer. It uses 1 hPa = 27 ft like the question
bank; answers worked out with 30 ft are accepted too.

## Wind and gradients

Open `wind-and-gradients.html` in a browser for wind-component and
gradient practice. The **Wind** tab has a runway diagram that splits any
wind into headwind/tailwind and crosswind, plus the clock code for
working without a calculator. The **Gradients** tab converts height and
distance to ft/NM, %, degrees and rate of descent, with a side view
against a reference glide path you can set from 2° to 7°. Its **Glide
paths** section covers standard 3° and steeper approaches, with a table of
ft/NM, % and rates of descent for 2.5° to 6°. The **Practise** tab generates
questions (components, crosswind limits, gusts, runway choice, gradients,
glide paths of any angle, rate of descent, top of descent) and shows a
worked solution after each one. Pick a topic, e.g. "glide paths", to drill
one area.

Wind answers worked out exactly (sin/cos) or with the clock code are both
accepted. The ULC bank uses the clock code (260/34 on runway 22 → 23 kt).
Gradient answers using 1 NM = 6,076 ft or 6,000 ft are both accepted, and
so are glide path answers using the 1-in-60 rule (1° ≈ 100 ft/NM). In
"pick from 4" mode the wrong options are the answers that common mistakes
give, and the feedback tells you which mistake you made.

## CRP-5 drills

Open `crp5.html` in a browser for flight computer practice, one tab per job:

- **Wind triangle**: find the heading and groundspeed from track, TAS and
  W/V (optionally with variation, giving the magnetic heading), or find the
  wind from heading, TAS, track and groundspeed.
- **Pressure and density altitude**: pressure altitude from elevation and
  QNH, then density altitude from PA and temperature.
- **Glide path**: rate of descent, gradient and angle from height and
  distance, height on the path, and angle from a rate.

Each problem is timed and shows a worked solution after you check it. The
**Hint** section under each drill explains the formulas and draws the
CRP-5 setting for the problem in front of you (wind face, airspeed and
density altitude windows, or the circular slide rule). The readings fill
in once you check or show the answer.

Tolerances: heading ±2°, groundspeed ±3 kt, wind ±5° and ±3 kt, pressure
altitude with 27 or 30 ft/hPa (±30 ft), density altitude from the 120 ft
rule or the exact ISA figure (±150 ft), glide path answers from the ×100
rule or the exact figure (±3 %, angles ±0.2°).
