#!/usr/bin/env python3
"""
ULC PPL(A) question bank -> practice test generator.

Parses the bilingual (Polish/English) PPL(A) question bank PDF published by
the Polish CAA (ULC), caches it as JSON, and runs a randomized sample test.

In the source PDF the correct answer is always the first option (ODP1).
This script shuffles the options for every question it asks.

Usage:
  python ppl_quiz.py parse                  # download + parse the PDF -> questions.json
  python ppl_quiz.py parse --pdf file.pdf   # parse a local copy instead
  python ppl_quiz.py stats                  # questions per subject
  python ppl_quiz.py test                   # interactive test, 20 questions
  python ppl_quiz.py test -n 40 -s 010 -s 050
  python ppl_quiz.py test --print           # write a printable test + answer key
  python ppl_quiz.py test --lang both       # show the Polish text too
  python ppl_quiz.py --bank school test -s 050   # school bank, Meteorology
  python ppl_quiz.py --bank all stats       # both banks together

Requires: pip install pdfplumber
"""

import argparse
import json
import random
import re
import sys
import urllib.request
from pathlib import Path

PDF_URL = (
    "https://ulc.gov.pl/_download/ltt/obsuga_techniczna/"
    "lista_typ%C3%B3w_zatwierdzonych/Licencja_PPLA_ENG.pdf"
)
HERE = Path(__file__).resolve().parent
DEFAULT_PDF = HERE / "Licencja_PPLA_ENG.pdf"
DEFAULT_JSON = HERE / "questions.json"
DEFAULT_SCHOOL_JSON = HERE / "school_question_bank.json"

PASS_MARK = 0.75

# EASA subject codes used in the question IDs (e.g. PL010-0001).
SUBJECTS = {
    "010": "Air Law",
    "020": "Aircraft General Knowledge",
    "030": "Flight Performance & Planning",
    "040": "Human Performance",
    "050": "Meteorology",
    "060": "Navigation",
    "070": "Operational Procedures",
    "080": "Principles of Flight",
    "090": "Communications",
    "100": "General / Operational",
}

# School bank section titles -> EASA subject codes, so -s works across banks.
SCHOOL_SUBJECTS = {
    "Air Law and ATC Procedures": "010",
    "Aircraft General Knowledge": "020",
    "Flight Performance and Planning": "030",
    "Human Performance and Limitations": "040",
    "Meteorology": "050",
    "Navigation": "060",
    "Operational Procedures": "070",
    "Principles of Flight": "080",
    "Communications": "090",
}

# The school bank export was scraped by splitting on "A)".."D)", which also broke
# text such as "(ECAC)" -> "(ECA C)" and, worse, "(ISA)" into question/option
# fragments. Inline damage is repaired by regex; the rest is patched by hand,
# keyed by (subject, id) because the school bank reuses some ids across subjects.
SCHOOL_SPLIT_RE = re.compile(r"(\w) ([A-D])\)")
_PPL_REDUCTION = "How much may the flight time required for the PPL(A) be reduced "
SCHOOL_FIXES = {
    ("010", "0424"): {"question": _PPL_REDUCTION + "when the candidate holds a glider pilot licence?",
             "A": "No more than 10 hours."},
    ("010", "0425"): {"question": _PPL_REDUCTION + "when the candidate holds a helicopter pilot licence?",
             "A": "No more than 10 hours."},
    ("010", "0426"): {"question": _PPL_REDUCTION + "when the candidate holds a gyroplane pilot licence?",
             "A": "No more than 10 hours."},
    ("050", "1182"): {"question": "For a standard atmosphere (ISA), the temperature in the "
                         "lowest layer with altitude:",
             "A": "Decreases by 0.65°C/100 m."},
    ("030", "0747"): {"B": "Percentage of dynamic chord severity (% MAC).",
             "C": "As a percentage of the fuselage aerodynamic chord (% MAC)."},
    ("030", "0755"): {"C": "One of the wheels must be locked (e.g. failure of anti-skid) "
                  "on the wet runway.",
             "D": "\"Hydroplaning\" is a term for only a seaplane landing on a smooth surface."},
    ("090", "1896"): {"D": "The procedure of flight in IMC when loss of communication is experienced."},
}


def _unsplit(text):
    def join(m):
        letter = m.group(2)
        return m.group(1) + (letter.lower() if m.group(1).islower() else letter) + ")"
    return SCHOOL_SPLIT_RE.sub(join, text)

ID_RE = re.compile(r"^PL\s*(\d{3})-(\d{4})$")

# --------------------------------------------------------------------------
# Splitting a bilingual cell ("Polish text. English text.") into its halves
# --------------------------------------------------------------------------

PL_CHARS = set("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")
EN_WORDS = {
    "the", "of", "and", "to", "a", "an", "in", "is", "are", "for", "on", "by",
    "with", "be", "it", "which", "what", "when", "who", "shall", "should",
    "must", "only", "all", "answers", "correct", "not", "no", "yes", "or",
    "from", "at", "as", "this", "that", "aircraft", "flight", "pilot",
    "airport", "aerodrome", "license", "licence", "can", "may", "has", "have",
    "will", "than", "if", "his", "he", "one", "none", "other", "after",
    "before", "during", "above", "below", "between", "into", "its", "their",
}
PL_WORDS = {
    "i", "w", "z", "na", "do", "jest", "się", "nie", "tak", "lub", "oraz",
    "przez", "od", "po", "dla", "jako", "czy", "kto", "jaki", "jakie",
    "który", "która", "które", "gdy", "tylko", "wszystkie", "odpowiedzi",
    "są", "prawidłowe", "poprawne", "lotu", "statku", "powietrznego",
    "lotniska", "ruchu", "lotniczego", "może", "musi", "należy", "ale",
    "żadna", "nie", "jego", "ich", "przy", "pod", "nad", "bez",
}
WORD_RE = re.compile(r"[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż']+")


def _lang_score(text):
    """Positive = looks English, negative = looks Polish."""
    words = [w.lower() for w in WORD_RE.findall(text)]
    if not words:
        return 0.0
    en = sum(w in EN_WORDS for w in words)
    pl = sum(w in PL_WORDS for w in words)
    diacritics = sum(c in PL_CHARS for c in text)
    return (en - pl - 0.5 * diacritics) / len(words)


def split_bilingual(text):
    """Return (polish, english) for a cell holding both languages."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return "", ""

    # Candidate split points: after sentence-ending punctuation, before a
    # capital letter or digit.
    candidates = [
        m.end() for m in re.finditer(r"[.?:!;\"”]\s+(?=[A-Z0-9\"“])", text)
    ]
    # Short answers such as "Tak. Yes." or "300 m. 300 m." also land here.
    best, best_score = None, 0.0
    for pos in candidates:
        left, right = text[:pos].strip(), text[pos:].strip()
        if not left or not right:
            continue
        score = _lang_score(right) - _lang_score(left)
        # Identical halves ("300 m. 300 m.") -> split in the middle.
        if left.rstrip(". ") == right.rstrip(". "):
            score = max(score, 1.0)
        if score > best_score:
            best, best_score = pos, score

    if best is None and len(candidates) == 1:
        # Short cells with no telltale words ("14 dni . 14 days."): the only
        # sentence boundary is the language boundary.
        best = candidates[0]

    if best is None:
        # No clean split: if it reads as English treat it as English only.
        if _lang_score(text) > 0:
            return "", text
        return text, text
    return text[:best].strip(), text[best:].strip()


# --------------------------------------------------------------------------
# PDF parsing
# --------------------------------------------------------------------------


MANUAL_DOWNLOAD_MSG = (
    "Couldn't download the PDF automatically: ulc.gov.pl blocks scripted "
    "downloads.\nOpen this link in your browser and save the file as\n"
    "  {dest}\n\n  " + PDF_URL + "\n\nThen run: python3 ppl_quiz.py parse"
)


def is_pdf(path):
    with open(path, "rb") as f:
        return f.read(5) == b"%PDF-"


def download_pdf(dest):
    print(f"Downloading question bank to {dest} ...")
    req = urllib.request.Request(PDF_URL, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
    except OSError:
        data = b""
    if not data.startswith(b"%PDF-"):
        sys.exit(MANUAL_DOWNLOAD_MSG.format(dest=dest))
    dest.write_bytes(data)


def _clean(cell):
    return re.sub(r"\s+", " ", cell or "").strip()


def extract_rows(pdf_path):
    """Yield raw 7-column rows: [lp, id, question, a1, a2, a3, a4]."""
    try:
        import pdfplumber
    except ImportError:
        sys.exit("pdfplumber is missing: pip install pdfplumber")

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for row in table:
                    cells = [_clean(c) for c in row]
                    if len(cells) < 7:
                        cells += [""] * (7 - len(cells))
                    yield cells[:7]


def parse_pdf(pdf_path):
    questions = []
    current = None

    for lp, qid, q, a1, a2, a3, a4 in extract_rows(pdf_path):
        if lp.upper().startswith("L.P"):  # header row
            continue

        if lp.isdigit():
            if current:
                questions.append(current)
            current = {"lp": int(lp), "id": qid, "raw": [q, a1, a2, a3, a4]}
        elif current:
            # Continuation of a row that was split by a page break.
            if qid and not current["id"]:
                current["id"] = qid
            for i, extra in enumerate([q, a1, a2, a3, a4]):
                if extra:
                    current["raw"][i] = (current["raw"][i] + " " + extra).strip()

    if current:
        questions.append(current)

    parsed = []
    for item in questions:
        qid = re.sub(r"\s+", " ", item["id"]).strip()
        m = ID_RE.match(qid.replace(" ", "")) or ID_RE.match(qid)
        subject = m.group(1) if m else "???"
        q_pl, q_en = split_bilingual(item["raw"][0])
        options = [split_bilingual(a) for a in item["raw"][1:]]
        if not q_en or any(not (pl or en) for pl, en in options):
            continue  # malformed row; skip rather than ask a broken question
        parsed.append(
            {
                "lp": item["lp"],
                "id": qid,
                "subject": subject,
                "question_pl": q_pl,
                "question_en": q_en,
                "options_pl": [pl for pl, _ in options],
                "options_en": [en for _, en in options],
                "correct": 0,  # ODP1 is always the right answer in the bank
            }
        )
    return parsed


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def load_ulc(json_path):
    if not json_path.exists():
        sys.exit(f"{json_path.name} not found. Run: python ppl_quiz.py parse")
    return json.loads(json_path.read_text(encoding="utf-8"))


def load_school(json_path):
    """Convert the school export to the same shape as the ULC bank."""
    if not json_path.exists():
        sys.exit(f"{json_path.name} not found.")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    letters = "ABCD"
    questions = []
    for section in data["subjects"]:
        code = SCHOOL_SUBJECTS.get(section["subject"])
        if not code:
            print(f"warning: unknown school subject {section['subject']!r}, skipped",
                  file=sys.stderr)
            continue
        for q in section["questions"]:
            fix = SCHOOL_FIXES.get((code, q["id"]), {})
            text = fix.get("question", _unsplit(q["question"]))
            options = [fix.get(l, _unsplit(q["options"][l])) for l in letters]
            questions.append(
                {
                    # School bank numbers restart per subject; prefix to keep IDs unique.
                    "id": f"S{code}-{q['id']}",
                    "subject": code,
                    "question_pl": "",
                    "question_en": text,
                    "options_pl": ["", "", "", ""],
                    "options_en": options,
                    "correct": letters.index(q["answer"]),
                }
            )
    return questions


def load_questions(args):
    questions = []
    if args.bank in ("ulc", "all"):
        questions += load_ulc(Path(args.json))
    if args.bank in ("school", "all"):
        questions += load_school(Path(args.school_json))
    return questions


def cmd_parse(args):
    pdf_path = Path(args.pdf) if args.pdf else DEFAULT_PDF
    if pdf_path.exists() and not is_pdf(pdf_path):
        pdf_path.unlink()  # leftover bot-check page from a failed download
    if not pdf_path.exists():
        if args.pdf:
            sys.exit(f"{pdf_path} not found.")
        download_pdf(pdf_path)
    questions = parse_pdf(pdf_path)
    if not questions:
        sys.exit("No questions parsed. The PDF layout may have changed.")
    Path(args.out).write_text(
        json.dumps(questions, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"Parsed {len(questions)} questions -> {args.out}")
    print_stats(questions)


def print_stats(questions):
    counts = {}
    for q in questions:
        counts[q["subject"]] = counts.get(q["subject"], 0) + 1
    for code in sorted(counts):
        name = SUBJECTS.get(code, "Unknown")
        print(f"  {code}  {name:<32} {counts[code]:>5}")


def cmd_stats(args):
    questions = load_questions(args)
    print(f"{len(questions)} questions ({args.bank} bank)")
    print_stats(questions)


def build_test(questions, n, subjects, seed):
    rng = random.Random(seed)
    pool = [q for q in questions if not subjects or q["subject"] in subjects]
    if not pool:
        sys.exit("No questions match those subjects.")

    # Near-duplicate variants share an ID; take at most one per ID.
    by_id = {}
    for q in pool:
        by_id.setdefault(q["id"], []).append(q)
    unique = [rng.choice(v) for v in by_id.values()]
    rng.shuffle(unique)
    picked = unique[: min(n, len(unique))]

    test = []
    for q in picked:
        order = list(range(4))
        rng.shuffle(order)
        test.append({"q": q, "order": order, "answer": order.index(q["correct"])})
    return test


def render(q, order, lang):
    letters = "ABCD"
    if not q["question_pl"]:
        lang = "en"  # school bank questions are English only
    lines = []
    if lang in ("en", "both"):
        lines.append(q["question_en"])
    if lang in ("pl", "both"):
        lines.append(q["question_pl"])
    for slot, idx in enumerate(order):
        opt = []
        if lang in ("en", "both"):
            opt.append(q["options_en"][idx])
        if lang in ("pl", "both"):
            opt.append(q["options_pl"][idx])
        lines.append(f"   {letters[slot]}) " + " / ".join(opt))
    return "\n".join(lines)


def cmd_test(args):
    questions = load_questions(args)
    test = build_test(questions, args.n, set(args.subject or []), args.seed)

    if args.print:
        out = Path(args.print_file)
        letters = "ABCD"
        body, key = [], []
        for i, item in enumerate(test, 1):
            q = item["q"]
            body.append(f"{i}. [{q['subject']} {q['id']}] " + render(q, item["order"], args.lang))
            key.append(f"{i}. {letters[item['answer']]}")
        out.write_text(
            "PPL(A) sample test\n\n"
            + "\n\n".join(body)
            + "\n\n\nANSWER KEY\n"
            + "\n".join(key)
            + "\n",
            encoding="utf-8",
        )
        print(f"Wrote {len(test)} questions -> {out}")
        return

    letters = "ABCD"
    score, missed = 0, []
    print(f"\n{len(test)} questions. Answer A-D, q to quit.\n")
    for i, item in enumerate(test, 1):
        q = item["q"]
        subject = SUBJECTS.get(q["subject"], q["subject"])
        print(f"--- {i}/{len(test)}  ({subject}, {q['id']})")
        print(render(q, item["order"], args.lang))
        while True:
            ans = input("> ").strip().upper()
            if ans in ("Q", "QUIT"):
                test = test[: i - 1]
                break
            if ans in letters:
                break
            print("Enter A, B, C or D.")
        if ans in ("Q", "QUIT"):
            break
        right = letters[item["answer"]]
        if ans == right:
            score += 1
            print("Correct.\n")
        else:
            print(f"Wrong, it's {right}: {q['options_en'][q['correct']]}\n")
            missed.append(item)

    total = len(test)
    if not total:
        return
    pct = score / total
    verdict = "PASS" if pct >= PASS_MARK else "FAIL"
    print(f"Score: {score}/{total} ({pct:.0%}) {verdict} (pass mark {PASS_MARK:.0%})")
    if missed:
        print("\nReview:")
        for item in missed:
            q = item["q"]
            print(f" - [{q['id']}] {q['question_en']}")
            print(f"     -> {q['options_en'][q['correct']]}")


def main():
    p = argparse.ArgumentParser(description="ULC PPL(A) practice tests")
    p.add_argument("--json", default=str(DEFAULT_JSON), help="parsed question file")
    p.add_argument("--school-json", default=str(DEFAULT_SCHOOL_JSON),
                   help="school question bank export")
    p.add_argument("--bank", choices=["ulc", "school", "all"], default="ulc",
                   help="question bank to use (default: ulc)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("parse", help="download and parse the PDF")
    sp.add_argument("--pdf", help="local PDF path (downloads if omitted)")
    sp.add_argument("--out", default=str(DEFAULT_JSON))
    sp.set_defaults(func=cmd_parse)

    ss = sub.add_parser("stats", help="questions per subject")
    ss.set_defaults(func=cmd_stats)

    st = sub.add_parser("test", help="run a sample test")
    st.add_argument("-n", type=int, default=20, help="number of questions")
    st.add_argument("-s", "--subject", action="append",
                    help="subject code, repeatable (e.g. -s 010 -s 050)")
    st.add_argument("--lang", choices=["en", "pl", "both"], default="en")
    st.add_argument("--seed", type=int, help="repeatable test")
    st.add_argument("--print", action="store_true",
                    help="write a printable test instead of running it")
    st.add_argument("--print-file", default="sample_test.txt")
    st.set_defaults(func=cmd_test)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
