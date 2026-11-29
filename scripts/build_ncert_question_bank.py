"""Build the unified 50-questions-per-chapter NCERT question bank.

Combines:
1. Curated & parameterized Science + Maths numerical/conceptual problems from
   `src/ila/ncert_science_problems.py` and `src/ila/ncert_math_questions.py`.
2. Branch-aware, shape-matched conceptual & definition MCQs extracted cleanly
   from official NCERT textbook PDFs (`ncert_books/extracted_all_textbooks.json`),
   using ONLY verified curriculum scientific/mathematical terms as distractors.
3. Deterministic parametric NCERT numerical & chemistry/physics/maths generators
   so ALL 77 chapters across Classes 8, 9, and 10 (Science & Maths) reach 50
   unique, non-obvious questions sorted by difficulty level (`1 -> 2 -> 3`).

Output: `ncert_books/ncert_questions_bank.json`
"""

from __future__ import annotations

import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ila.curriculum import COURSES, Course, match_chapters  # noqa: E402
from ila.ncert_math_questions import get_ncert_math_questions  # noqa: E402
from ila.ncert_science_problems import (  # noqa: E402
    _mk,
    _unique_num_distractors,
    get_curated_ncert_problems,
)

EXTRACTED_PATH = ROOT / "ncert_books" / "extracted_all_textbooks.json"
OUT_PATH = ROOT / "ncert_books" / "ncert_questions_bank.json"
TARGET_PER_CHAPTER = 50

CORE_COURSE_KEYS: tuple[tuple[int, str], ...] = (
    (8, "science"),
    (8, "maths"),
    (9, "science"),
    (9, "maths"),
    (10, "science"),
    (10, "maths"),
)

PUA_RE = re.compile(r"[\uf000-\uf8ff]")
WS_RE = re.compile(r"\s+")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")

SCIENCE_BRANCH: dict[tuple[int, int], str] = {
    (8, 1): "biology", (8, 2): "biology", (8, 5): "biology", (8, 6): "biology", (8, 7): "biology",
    (8, 3): "chemistry", (8, 4): "chemistry", (8, 11): "chemistry",
    (8, 8): "physics", (8, 9): "physics", (8, 10): "physics", (8, 12): "physics", (8, 13): "physics",
    (9, 1): "chemistry", (9, 2): "chemistry", (9, 3): "chemistry", (9, 4): "chemistry",
    (9, 5): "biology", (9, 6): "biology", (9, 12): "biology",
    (9, 7): "physics", (9, 8): "physics", (9, 9): "physics", (9, 10): "physics", (9, 11): "physics",
    (10, 1): "chemistry", (10, 2): "chemistry", (10, 3): "chemistry", (10, 4): "chemistry",
    (10, 5): "biology", (10, 6): "biology", (10, 7): "biology", (10, 8): "biology", (10, 13): "biology",
    (10, 9): "physics", (10, 10): "physics", (10, 11): "physics", (10, 12): "physics",
}

DIALOGUE_SKIP = (
    "paheli", "boojho", "himanshu", "monica", "activity", "fig.", "figure ",
    "table ", "example ", "try these", "do you know", "recall", "let us ",
    "we have learnt", "we saw ", "you have ", "in class ", "reprint ", "appendix",
    "ncert", "think it over", "answer:", "questions 1.", "exer cise",
    "?", "what you have learnt", "have you ever", "ask your", "discuss with",
    "see box", "page ", "section ", "teacher", "suppose ", "observe ",
)

GENERIC_BLANK_BAN = frozenset({
    "control", "light", "sound", "water", "force", "power", "work", "heat",
    "mass", "acid", "base", "salt", "cell", "plant", "plants", "animal", "animals",
    "life process", "natural phenomena", "chemical reaction", "number", "numbers",
    "equation", "line", "point", "angle", "graph", "data", "ratio", "area",
})

BAD_DEF_PREFIXES = (
    "of ", "in ", "on ", "to ", "for ", "with ", "by ", "from ", "at ", "as ",
    "always ", "never ", "usually ", "used ", "called ", "known ", "made ",
    "not ", "very ", "more ", "less ", "only ", "such ", "when ", "where ",
    "which ", "that ", "because ", "if ", "two ", "three ",
)


def _fmt_str(v: float) -> str:
    if abs(v - round(v)) < 1e-6:
        return str(int(round(v)))
    return f"{round(v, 2):.2f}".rstrip("0").rstrip(".")


def _clean_page_lines(raw_text: str) -> str:
    kept: list[str] = []
    for ln in raw_text.splitlines():
        if PUA_RE.search(ln):
            continue
        s = ln.strip()
        if not s or re.fullmatch(r"[\d.\s-]+", s):
            continue
        if s.startswith(("Reprint ", "CHAPTER ", "Science ", "Mathematics ", " Rationalised")):
            continue
        # Fix spaced drop-caps like "W e saw"
        s = re.sub(r"^([A-Z])\s+([a-z]{2,})", r"\1\2", s)
        kept.append(s)
    return WS_RE.sub(" ", " ".join(kept)).strip()


def _is_clean_sentence(s: str) -> bool:
    if not (45 <= len(s) <= 195):
        return False
    if not s[0].isupper() or not s.endswith("."):
        return False
    # Reject weird symbols, equation scraps ending in digits ("by 5."), or ALL-CAPS labels
    if re.search(r"[^\x20-\x7e\u2013\u2014\u2018\u2019\u201c\u201d°]", s):
        return False
    if re.search(r"\b[A-Z]{3,}\b\s+\b[A-Z]{3,}\b", s):
        return False
    if re.search(r"\s\d+\.$", s):
        return False
    if re.search(r"\(\s*[a-d]\s*\)", s.lower()):
        return False
    if any(bad in s.lower() for bad in DIALOGUE_SKIP):
        return False
    if s.lower().startswith(("this ", "these ", "those ", "it ", "they ", "such ", "however,", "therefore,", "similarly,")):
        return False
    return sum(ch.isalpha() for ch in s) >= len(s) * 0.68


def _extract_clean_sentences(
    pages: list[dict[str, object] | str],
    course: Course,
    expected_ch: int,
) -> list[tuple[int, str]]:
    chapter = course.chapter(expected_ch)
    if not chapter:
        return []
    anchors = {k.lower() for k in chapter.keywords} | {
        w.lower()
        for w in re.findall(r"[a-zA-Z]{4,}", chapter.title)
        if w.lower() not in {"class", "chapter", "introduction", "understanding", "some", "their"}
    }
    results: list[tuple[int, str]] = []
    seen_s: set[str] = set()
    for idx, page in enumerate(pages, start=1):
        pnum = int(page.get("page", idx)) if isinstance(page, dict) else idx
        raw = str(page.get("text", "")) if isinstance(page, dict) else str(page)
        text = _clean_page_lines(raw)
        if not text:
            continue
        for sent in SENT_SPLIT.split(text):
            s = sent.strip().strip("•▪■●n ")
            if not _is_clean_sentence(s):
                continue
            low = s.lower()
            if low in seen_s:
                continue
            if anchors and not any(anc in low for anc in anchors):
                continue
            seen_s.add(low)
            results.append((pnum, s))
    return results


def _build_global_branch_keyword_pools() -> dict[str, list[str]]:
    """Build strictly curated scientific/math term pools from `curriculum.py`
    keywords across Classes 8, 9, 10, segmented cleanly by branch."""
    pools: dict[str, list[str]] = defaultdict(list)
    seen: dict[str, set[str]] = defaultdict(set)
    for cl, subj in CORE_COURSE_KEYS:
        course = COURSES[(cl, subj)]
        for ch in course.chapters:
            branch = "maths" if subj == "maths" else SCIENCE_BRANCH.get((cl, ch.number), "general")
            for kw in ch.keywords:
                cleaned = kw.strip().lower()
                # Keep authentic terms (skip ultra-generic single words or duplicate US/UK spellings)
                if len(cleaned) < 4 or cleaned in GENERIC_BLANK_BAN or cleaned in seen[branch]:
                    continue
                if "fertiliz" in cleaned or "neutraliz" in cleaned or "factoriz" in cleaned or "rationaliz" in cleaned:
                    continue
                seen[branch].add(cleaned)
                pools[branch].append(cleaned)
    return pools


def _build_textbook_questions(
    tb_data: dict[str, dict[str, dict[str, object]]],
    class_level: int,
    subject: str,
    existing_prompts_by_ch: dict[int, set[str]],
    branch_pools: dict[str, list[str]],
) -> dict[int, list[dict[str, object]]]:
    course = COURSES[(class_level, subject)]
    book = tb_data.get(f"{class_level}:{subject}", {})

    sentences_by_ch: dict[int, list[tuple[int, str]]] = defaultdict(list)
    if class_level == 9:
        for _ch_str, ch_obj in book.items():
            for page in ch_obj.get("pages", []):
                raw = str(page.get("text", "")) if isinstance(page, dict) else str(page)
                cleaned = _clean_page_lines(raw)
                if len(cleaned) < 120:
                    continue
                matches = match_chapters(cleaned, course, limit=2, min_score=3.0)
                if not matches:
                    continue
                if len(matches) >= 2 and matches[0].score < matches[1].score * 1.35:
                    continue
                target_ch = matches[0].chapter.number
                sentences_by_ch[target_ch].extend(_extract_clean_sentences([page], course, target_ch))
    else:
        for ch in course.chapters:
            pages = book.get(str(ch.number), {}).get("pages", [])
            if pages:
                sentences_by_ch[ch.number].extend(_extract_clean_sentences(pages, course, ch.number))

    # Build clean definition statements & concept-completion MCQs
    def_re = re.compile(
        r"^(?:The\s+)?([A-Za-z][A-Za-z0-9\s\-]{2,34}?)\s+"
        r"(?:is defined as|is known as|refers to)\s+"
        r"([a-z][^.]{15,90})\.$"
    )
    defs_by_branch: dict[str, list[tuple[int, str, str, str, int]]] = defaultdict(list)
    for ch in course.chapters:
        branch = "maths" if subject == "maths" else SCIENCE_BRANCH.get((class_level, ch.number), "general")
        for pnum, s in sentences_by_ch.get(ch.number, []):
            m = def_re.match(s)
            if not m:
                continue
            term, body = m.group(1).strip(), m.group(2).strip()
            if body.lower().startswith(BAD_DEF_PREFIXES) or len(term.split()) > 4 or len(body.split()) < 3:
                continue
            defs_by_branch[branch].append((ch.number, term, body, s, pnum))

    out_by_ch: dict[int, list[dict[str, object]]] = defaultdict(list)

    for ch in course.chapters:
        branch = "maths" if subject == "maths" else SCIENCE_BRANCH.get((class_level, ch.number), "general")
        seen_prompts = existing_prompts_by_ch[ch.number]
        ch_items: list[dict[str, object]] = []

        # 1) Definition questions
        for d_ch, term, body, full_s, pnum in defs_by_branch[branch]:
            if d_ch != ch.number:
                continue
            prompt = f'In NCERT {course.label} ({ch.title}), which statement best describes "{term}"?'
            if prompt.lower() in seen_prompts:
                continue
            cands = sorted(
                {
                    b for _c, _t, b, _s, _p in defs_by_branch[branch]
                    if b.lower() != body.lower()
                    and term.lower() not in b.lower()
                    and 0.45 * len(body) <= len(b) <= 1.85 * len(body)
                },
                key=lambda x: abs(len(x) - len(body)),
            )
            if len(cands) < 3:
                continue
            rng = random.Random(f"def:{class_level}:{subject}:{ch.number}:{term}")
            chosen = cands[:3] if len(cands) <= 4 else rng.sample(cands[:6], 3)
            prob = _mk(
                class_level, subject, ch.number, prompt, body, chosen, 1,
                f"NCERT {course.label} (Ch {ch.number}, Page {pnum}): {full_s}",
            )
            seen_prompts.add(prompt.lower())
            ch_items.append(prob.to_dict())

        # 2) Clean NCERT Concept-Completion MCQs using strictly verified curriculum keywords!
        # Chapter's own clean terms first, then same branch terms across NCERT 8-10.
        ch_clean_terms = [
            k.strip() for k in ch.keywords
            if len(k.strip()) >= 4
            and k.strip().lower() not in GENERIC_BLANK_BAN
            and not any(u in k.lower() for u in ("fertiliz", "neutraliz", "factoriz", "rationaliz"))
        ]
        branch_terms = branch_pools[branch]
        all_target_terms = sorted(
            list(dict.fromkeys(ch_clean_terms + [t for t in branch_terms if any(t in s.lower() for _, s in sentences_by_ch.get(ch.number, []))])),
            key=len,
            reverse=True,
        )

        # Prioritise chapter's own keywords first when choosing which concept to test
        ch_kw_set = {k.lower() for k in ch_clean_terms}
        for pnum, s in sentences_by_ch.get(ch.number, []):
            target: str | None = None
            for kw in sorted(ch_clean_terms, key=len, reverse=True) + all_target_terms:
                m = re.search(rf"\b({re.escape(kw)})\b", s, re.IGNORECASE)
                if m and m.start() > 14:
                    target = m.group(1)
                    break
            if target is None:
                continue

            blanked = re.sub(rf"\b{re.escape(target)}\b", "______", s, count=1)
            prompt = f'Complete the NCERT statement from {ch.title}: "{blanked}"'
            if prompt.lower() in seen_prompts:
                continue

            # Pick 3 clean same-branch curriculum keywords of matching length/word count!
            target_wc = len(target.split())
            pool_ranked = sorted(
                list(dict.fromkeys(ch_clean_terms + branch_terms)),
                key=lambda x: (
                    0 if x.lower() in ch_kw_set else 1,
                    abs(len(x.split()) - target_wc),
                    abs(len(x) - len(target)),
                ),
            )
            distractors: list[str] = []
            seen_opt = {target.lower()}
            for cand in pool_ranked:
                cl = cand.lower()
                if (
                    cl in seen_opt
                    or cl in target.lower()
                    or target.lower() in cl
                    or cl in blanked.lower()
                    or len(cand.split()) > target_wc + 1
                ):
                    continue
                if not (0.4 * len(target) <= len(cand) <= 2.2 * len(target)):
                    continue
                # Preserve natural casing of target
                formatted = cand.capitalize() if target[0].isupper() else cand.lower()
                distractors.append(formatted)
                seen_opt.add(cl)
                if len(distractors) >= 7:
                    break
            if len(distractors) < 3:
                continue

            rng = random.Random(f"cloze:{class_level}:{subject}:{ch.number}:{s}")
            chosen = distractors[:3] if len(distractors) <= 4 else rng.sample(distractors[:6], 3)
            diff = 1 if len(s) < 90 else (2 if len(s) < 135 else 3)
            prob = _mk(
                class_level, subject, ch.number, prompt, target, chosen, diff,
                f"NCERT {course.label}, Chapter {ch.number} (Page {pnum}): {s}",
                keywords=(target,),
            )
            seen_prompts.add(prompt.lower())
            ch_items.append(prob.to_dict())
            if len(ch_items) >= TARGET_PER_CHAPTER + 15:
                break

        out_by_ch[ch.number] = ch_items

    return out_by_ch


def _parametric_topup(class_level: int, subject: str, ch_num: int, needed: int, seen: set[str]) -> list[dict[str, object]]:
    """Generate authentic NCERT numerical & conceptual problems so every single
    chapter across Classes 8, 9, and 10 Science & Maths reaches 50 unique items."""
    out: list[dict[str, object]] = []
    rng = random.Random(f"topup:{class_level}:{subject}:{ch_num}")

    def try_add(prompt: str, correct: str, dist: list[str], diff: int, expl: str) -> None:
        if len(out) >= needed or prompt.lower() in seen:
            return
        try:
            q = _mk(class_level, subject, ch_num, prompt, correct, dist, diff, expl)
        except ValueError:
            return
        seen.add(prompt.lower())
        out.append(q.to_dict())

    if subject == "maths":
        for i in range(1, 200):
            if len(out) >= needed:
                break
            a = rng.randint(2, 18)
            b = rng.randint(2, 16)
            c = rng.randint(3, 25)

            if ch_num == 1:  # Rational / Number Systems / Real Numbers
                if i % 3 == 1:
                    g = math.gcd(a * 2, b * 3)
                    lcm_v = (a * 2 * b * 3) // g
                    ans, di = _unique_num_distractors(float(lcm_v), [float(g), float(a * 2 * b * 3), float(lcm_v * 2)], "", allow_negative=False)
                    try_add(f"Given $\\text{{HCF}}({a*2}, {b*3}) = {g}$, find $\\text{{LCM}}({a*2}, {b*3})$.", ans, di, 1,
                            f"$\\text{{LCM}} = \\frac{{{a*2}\\times {b*3}}}{{{g}}} = {lcm_v}$.")
                elif i % 3 == 2:
                    num, den = a * 2 + 1, b * 2 + 3
                    ans = f"$-\\frac{{{den}}}{{{num}}}$"
                    try_add(f"Find the multiplicative inverse of $-\\frac{{{num}}}{{{den}}}$.",
                            ans, [f"$+\\frac{{{den}}}{{{num}}}$", f"$-\\frac{{{num}}}{{{den}}}$", f"$+\\frac{{{num}}}{{{den}}}$"], 1,
                            f"Multiplicative inverse retains sign: $-\\frac{{{den}}}{{{num}}}$.")
                else:
                    n_base = rng.choice([2, 3, 5, 7])
                    p1, p2 = rng.randint(2, 6), rng.randint(1, 5)
                    try_add(f"Simplify ${n_base}^{{{p1}}} \\times {n_base}^{{{p2}}}$ as a single exponent.",
                            f"${n_base}^{{{p1+p2}}}$", [f"${n_base}^{{{p1*p2}}}$", f"${n_base}^{{{abs(p1-p2)+1}}}$", f"${n_base*2}^{{{p1+p2}}}$"], 2,
                            f"$a^m a^n = a^{{m+n}} = {n_base}^{{{p1+p2}}}$.")

            elif (class_level, ch_num) in {(8, 2), (9, 4), (10, 3)}:
                x_val = rng.randint(2, 22)
                rhs = a * x_val + b
                ans, di = _unique_num_distractors(float(x_val), [float((rhs + b) / a), float(x_val + 2), float(rhs - b)])
                try_add(f"Solve for $x$: ${a}x + {b} = {rhs}$.", ans, di, 1 if i % 2 else 2,
                        f"${a}x = {rhs - b} \\Rightarrow x = {x_val}$.")

            elif (class_level, ch_num) in {(8, 3), (9, 6), (9, 7), (9, 8), (10, 6)}:
                if i % 3 == 0:
                    sides = rng.choice([5, 6, 8, 9, 10, 12, 15, 18, 20, 24])
                    int_sum = (sides - 2) * 180
                    ext = 360.0 / sides
                    ans, di = _unique_num_distractors(float(int_sum), [float(sides * 180), float(int_sum - 180), float(ext)], "deg", allow_negative=False)
                    try_add(f"Calculate the sum of interior angles of a regular {sides}-sided polygon.", ans, di, 2,
                            f"Angle sum $= ({sides} - 2)\\times 180^\\circ = {int_sum}^\\circ$.")
                else:
                    ang1, ang2 = rng.randint(28, 78), rng.randint(32, 82)
                    ang3 = 180 - ang1 - ang2
                    ans, di = _unique_num_distractors(float(ang3), [float(180 - ang1), float(ang1 + ang2), float(abs(ang1 - ang2) + 5)], "deg", allow_negative=False)
                    try_add(f"In $\\triangle ABC$, $\\angle A = {ang1}^\\circ$ and $\\angle B = {ang2}^\\circ$. Find $\\angle C$.", ans, di, 1,
                            f"$\\angle C = 180^\\circ - {ang1}^\\circ - {ang2}^\\circ = {ang3}^\\circ$.")

            elif (class_level, ch_num) in {(8, 4), (9, 12), (10, 13), (10, 14)}:
                red, blue, green = rng.randint(2, 8), rng.randint(2, 8), rng.randint(2, 8)
                tot = red + blue + green
                g = math.gcd(red, tot)
                ans = f"$\\frac{{{red//g}}}{{{tot//g}}}$"
                try_add(f"A box contains {red} red, {blue} blue, and {green} green tokens. Find the probability of drawing a red token at random.",
                        ans, [f"$\\frac{{{tot-red}}}{{{tot}}}$", f"$\\frac{{{blue}}}{{{tot}}}$", f"$\\frac{{1}}{{{red}}}$"], 1,
                        f"$P(\\text{{red}}) = \\frac{{{red}}}{{{tot}}} = {ans}$.")

            elif (class_level, ch_num) == (8, 5):
                n_val = rng.randint(12, 85)
                sq = n_val * n_val
                ans, di = _unique_num_distractors(float(n_val), [float(n_val + 2), float(n_val - 2), float(n_val + 10)], "", allow_negative=False)
                try_add(f"Calculate the positive square root $\\sqrt{{{sq}}}$.", ans, di, 1 if n_val < 30 else 2,
                        f"${n_val}^2 = {sq} \\Rightarrow \\sqrt{{{sq}}} = {n_val}$.")

            elif (class_level, ch_num) == (8, 6):
                n_c = rng.randint(2, 65)
                cu = n_c ** 3
                ans, di = _unique_num_distractors(float(n_c), [float(n_c + 2), float(n_c + 1), float(n_c * 2)], "", allow_negative=False)
                try_add(f"Evaluate $\\sqrt[3]{{{cu}}}$.", ans, di, 1 if n_c < 15 else 2,
                        f"${n_c}^3 = {cu} \\Rightarrow \\sqrt[3]{{{cu}}} = {n_c}$.")

            elif (class_level, ch_num) == (8, 7):
                cp = rng.randrange(200, 3000, 50)
                pct = rng.choice([5, 10, 12, 15, 20, 25])
                sp = cp * (1 + pct / 100.0)
                ans, di = _unique_num_distractors(sp, [cp * (1 - pct / 100.0), float(cp + pct), sp + 100], "Rs", allow_negative=False)
                try_add(f"A notebook bundle with cost price Rs {cp} is sold at {pct}% profit. Find the selling price.", ans, di, 2,
                        f"$SP = {cp} \\times (1 + {pct}/100) = {_fmt_str(sp)}\\text{{ Rs}}$.")

            elif (class_level, ch_num) in {(8, 8), (8, 12), (9, 2), (10, 2)}:
                x_v = rng.randint(-4, 6)
                val = a * (x_v ** 2) - b * x_v + c
                ans, di = _unique_num_distractors(float(val), [float(a * (x_v ** 2) + b * x_v + c), float(val + 5), float(-val)])
                try_add(f"Evaluate $p(x) = {a}x^2 - {b}x + {c}$ at $x = {x_v}$.", ans, di, 2,
                        f"$p({x_v}) = {a}({x_v})^2 - {b}({x_v}) + {c} = {val}$.")

            elif (class_level, ch_num) in {(8, 9), (9, 10), (9, 11), (10, 11), (10, 12)}:
                if i % 2 == 0:
                    r = rng.choice([7, 14, 21, 28, 35, 42])
                    circ = 2 * (22 / 7) * r
                    area_c = (22 / 7) * r * r
                    ans, di = _unique_num_distractors(area_c, [circ, area_c / 2.0, area_c * 2.0], "cm^2", allow_negative=False)
                    try_add(f"Find the area of a circular disc of radius {r} cm ($\\pi = 22/7$).", ans, di, 1,
                            f"$A = \\pi r^2 = \\frac{{22}}{{7}}({r}^2) = {_fmt_str(area_c)}\\text{{ cm}}^2$.")
                else:
                    l_b, b_b, h_b = rng.randint(4, 18), rng.randint(3, 14), rng.randint(2, 12)
                    vol = float(l_b * b_b * h_b)
                    tsa = float(2 * (l_b * b_b + b_b * h_b + h_b * l_b))
                    ans, di = _unique_num_distractors(vol, [tsa, vol / 2.0, float(l_b + b_b + h_b)], "cm^3", allow_negative=False)
                    try_add(f"Calculate the volume of a cuboid of dimensions {l_b} cm by {b_b} cm by {h_b} cm.", ans, di, 1,
                            f"$V = {l_b}\\times {b_b}\\times {h_b} = {int(vol)}\\text{{ cm}}^3$.")

            elif (class_level, ch_num) in {(8, 10), (8, 11), (8, 13), (9, 3), (9, 5), (9, 9)}:
                if ch_num == 3:
                    px, py = rng.choice([i for i in range(-12, 13) if i != 0]), rng.choice([i for i in range(-12, 13) if i != 0])
                    quad = ("I" if py > 0 else "IV") if px > 0 else ("II" if py > 0 else "III")
                    try_add(f"Find the quadrant and ordinate of point $P({px}, {py})$.",
                            f"Quadrant {quad}; ordinate = {py}",
                            [f"Quadrant {quad}; ordinate = {px}",
                             f"Quadrant {'III' if quad == 'I' else 'I'}; ordinate = {py}",
                             f"Quadrant {'II' if quad == 'IV' else 'IV'}; ordinate = {abs(px)}"], 1,
                            f"Point $({px},{py})$ lies in Quadrant {quad} with y-coordinate (ordinate) ${py}$.")
                elif ch_num == 9:
                    c_ang = rng.randrange(30, 170, 4)
                    insc = c_ang // 2
                    ans, di = _unique_num_distractors(float(insc), [float(c_ang), float(180 - c_ang), float(insc + 15)], "deg", allow_negative=False)
                    try_add(f"An arc subtends a central angle of ${c_ang}^\\circ$ at the centre $O$ of a circle. What angle does it subtend at the remaining circle arc?",
                            ans, di, 2, f"Angle at circumference $= \\frac{{1}}{{2}}$ angle at centre $= {insc}^\\circ$.")
                else:
                    x1 = rng.randint(3, 15)
                    rate = rng.randint(4, 18)
                    x2 = x1 + rng.randint(2, 10)
                    y2 = x2 * rate
                    ans, di = _unique_num_distractors(float(y2), [float(x1 * rate), float(y2 + rate), float((x1 * rate * x1) / x2)], "Rs", allow_negative=False)
                    try_add(f"If {x1} pens cost Rs {x1*rate}, how much will {x2} identical pens cost?", ans, di, 1,
                            f"Unit cost $= {rate}$ Rs, so ${x2}\\times {rate} = {y2}$ Rs.")

            elif (class_level, ch_num) in {(10, 8), (10, 9)}:
                if ch_num == 8:
                    k_m = rng.randint(1, 14)
                    b_opp, b_adj, b_hyp = rng.choice([(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25)])
                    opp, adj, hyp = b_opp * k_m, b_adj * k_m, b_hyp * k_m
                    ratio_mode = i % 3
                    if ratio_mode == 0:
                        try_add(f"In right $\\triangle ABC$ ($\\angle B=90^\\circ$), $AB = {adj}$ cm and $BC = {opp}$ cm ($AC = {hyp}$ cm). Find $\\sin A$.",
                                f"$\\frac{{{b_opp}}}{{{b_hyp}}}$", [f"$\\frac{{{b_adj}}}{{{b_hyp}}}$", f"$\\frac{{{b_opp}}}{{{b_adj}}}$", f"$\\frac{{{b_hyp}}}{{{b_opp}}}$"], 1,
                                f"$\\sin A = \\frac{{{opp}}}{{{hyp}}} = \\frac{{{b_opp}}}{{{b_hyp}}}$.")
                    elif ratio_mode == 1:
                        try_add(f"In right $\\triangle ABC$ ($\\angle B=90^\\circ$), $AB = {adj}$ cm and $BC = {opp}$ cm ($AC = {hyp}$ cm). Find $\\cos A$.",
                                f"$\\frac{{{b_adj}}}{{{b_hyp}}}$", [f"$\\frac{{{b_opp}}}{{{b_hyp}}}$", f"$\\frac{{{b_opp}}}{{{b_adj}}}$", f"$\\frac{{{b_hyp}}}{{{b_adj}}}$"], 1,
                                f"$\\cos A = \\frac{{{adj}}}{{{hyp}}} = \\frac{{{b_adj}}}{{{b_hyp}}}$.")
                    else:
                        try_add(f"In right $\\triangle ABC$ ($\\angle B=90^\\circ$), if $AC = {hyp}$ cm and $BC = {opp}$ cm ($AB = {adj}$ cm), find $\\tan A$.",
                                f"$\\frac{{{b_opp}}}{{{b_adj}}}$", [f"$\\frac{{{b_adj}}}{{{b_opp}}}$", f"$\\frac{{{b_opp}}}{{{b_hyp}}}$", f"$\\frac{{{b_adj}}}{{{b_hyp}}}$"], 2,
                                f"$\\tan A = \\frac{{{opp}}}{{{adj}}} = \\frac{{{b_opp}}}{{{b_adj}}}$.")
                else:
                    dist_m = rng.randrange(10, 80, 5)
                    ang_e = rng.choice([30, 45, 60])
                    if ang_e == 45:
                        ans, di = _unique_num_distractors(float(dist_m), [float(dist_m * 2), float(dist_m / 2), float(dist_m + 10)], "m", allow_negative=False)
                        try_add(f"From a point {dist_m} m away from the foot of a vertical tower on level ground, the angle of elevation of the top is $45^\\circ$. Find the tower height.",
                                ans, di, 2, f"$\\tan 45^\\circ = \\frac{{h}}{{{dist_m}}} = 1 \\Rightarrow h = {dist_m}\\text{{ m}}$.")
                    elif ang_e == 60:
                        try_add(f"An observer {dist_m} m from a building's base measures an angle of elevation of $60^\\circ$ to the top. What is the exact building height?",
                                f"${dist_m}\\sqrt{{3}}\\text{{ m}}$",
                                [f"$\\frac{{{dist_m}}}{{\\sqrt{{3}}}}\\text{{ m}}$", f"${dist_m}\\text{{ m}}$", f"${dist_m*2}\\sqrt{{3}}\\text{{ m}}$"], 2,
                                f"$\\tan 60^\\circ = \\sqrt{{3}} = \\frac{{h}}{{{dist_m}}} \\Rightarrow h = {dist_m}\\sqrt{{3}}\\text{{ m}}$.")
                    else:
                        # h = dist_m * sqrt(3) -> shadow at 30 deg = 3*dist_m
                        ans, di = _unique_num_distractors(float(dist_m * 3), [float(dist_m), float(dist_m * 2), float(dist_m * 6)], "m", allow_negative=False)
                        try_add(f"A kite flies at height {dist_m} m with its taut string inclined at $30^\\circ$ to the horizontal ground. Find the string length.",
                                f"{dist_m * 2} m", [f"{dist_m} m", f"{dist_m * 3} m", f"{dist_m // 2} m"], 3,
                                f"$\\sin 30^\\circ = \\frac{{1}}{{2}} = \\frac{{{dist_m}}}{{L}} \\Rightarrow L = {dist_m*2}\\text{{ m}}$.")

            else:
                # Ch 4, 5, 7, 10 fallback maths problems
                r1, r2 = rng.randint(1, 10), rng.randint(1, 10)
                if ch_num == 4:
                    disc = (r1 + r2) ** 2 - 4 * r1 * r2
                    ans, di = _unique_num_distractors(float(disc), [float((r1 + r2) ** 2 + 4 * r1 * r2), float(r1 * r2), float(disc + 8)])
                    try_add(f"Compute the discriminant $D$ of $x^2 - {r1+r2}x + {r1*r2} = 0$.", ans, di, 2,
                            f"$D = b^2 - 4ac = ({r1+r2})^2 - 4({r1*r2}) = {disc}$.")
                elif ch_num == 5:
                    a1, d_ap, n_t = rng.randint(2, 16), rng.randint(2, 10), rng.randint(7, 25)
                    val = a1 + (n_t - 1) * d_ap
                    ans, di = _unique_num_distractors(float(val), [float(a1 + n_t * d_ap), float(val - d_ap), float(val + d_ap)], "", allow_negative=False)
                    try_add(f"In AP ${a1}, {a1+d_ap}, {a1+2*d_ap}, \\dots$, calculate the {n_t}th term.", ans, di, 2,
                            f"$a_{{{n_t}}} = {a1} + ({n_t}-1)({d_ap}) = {val}$.")
                elif ch_num == 7:
                    dx, dy = rng.choice([(3, 4), (6, 8), (5, 12), (8, 15), (9, 12)])
                    x1, y1 = rng.randint(-6, 6), rng.randint(-6, 6)
                    dv = math.hypot(dx, dy)
                    ans, di = _unique_num_distractors(dv, [float(dx + dy), float(dx * dx + dy * dy), dv + 3], "units", allow_negative=False)
                    try_add(f"Find distance between $A({x1}, {y1})$ and $B({x1+dx}, {y1+dy})$.", ans, di, 2,
                            f"$AB = \\sqrt{{{dx}^2 + {dy}^2}} = {_fmt_str(dv)}$ units.")
                elif ch_num == 10:
                    hyp, r_c, t_l = rng.choice([(5, 3, 4), (10, 6, 8), (13, 5, 12), (17, 8, 15), (25, 7, 24), (26, 10, 24)])
                    ans, di = _unique_num_distractors(float(t_l), [float(r_c), float(hyp), float(t_l + 2)], "cm", allow_negative=False)
                    try_add(f"From external point $P$ at distance {hyp} cm from centre $O$ (radius {r_c} cm), calculate tangent length $PT$.",
                            ans, di, 2, f"$PT = \\sqrt{{{hyp}^2 - {r_c}^2}} = {t_l}\\text{{ cm}}$.")

    else:  # Science top-ups across Physics / Chemistry / Biology (Classes 8, 9, 10)
        alkanes = [
            (1, "methane"), (2, "ethane"), (3, "propane"), (4, "butane"),
            (5, "pentane"), (6, "hexane"), (7, "heptane"), (8, "octane"),
        ]
        salts = [
            ("$\\text{NH}_4\\text{Cl}$", "Acidic ($\\text{pH} < 7$)", "strong $\\text{HCl}$ + weak $\\text{NH}_4\\text{OH}$"),
            ("$\\text{NaCl}$", "Neutral ($\\text{pH} = 7$)", "strong $\\text{HCl}$ + strong $\\text{NaOH}$"),
            ("$\\text{Na}_2\\text{CO}_3$", "Basic ($\\text{pH} > 7$)", "weak $\\text{H}_2\\text{CO}_3$ + strong $\\text{NaOH}$"),
            ("$\\text{CH}_3\\text{COONa}$", "Basic ($\\text{pH} > 7$)", "weak $\\text{CH}_3\\text{COOH}$ + strong $\\text{NaOH}$"),
            ("$\\text{CuSO}_4$", "Acidic ($\\text{pH} < 7$)", "strong $\\text{H}_2\\text{SO}_4$ + weak $\\text{Cu(OH)}_2$"),
            ("$\\text{K}_2\\text{SO}_4$", "Neutral ($\\text{pH} = 7$)", "strong $\\text{H}_2\\text{SO}_4$ + strong $\\text{KOH}$"),
        ]
        tissues_9 = [
            ("Which plant meristematic tissue sits at shoot and root growing tips to increase primary stem/root length?", "Apical meristem", ["Lateral meristem (cambium)", "Intercalary meristem", "Sclerenchyma stone cells"], 1, "Apical meristem divides actively at growing tips."),
            ("Which meristematic tissue increases stem girth (diameter/thickness) during secondary growth?", "Lateral meristem (cambium)", ["Apical meristem", "Chlorenchyma", "Aerenchyma"], 1, "Lateral meristem thickens stems and roots."),
            ("Which complex permanent tissue carries water and dissolved minerals unidirectionally from roots to leaves?", "Xylem (tracheids and vessels)", ["Phloem (sieve tubes)", "Collenchyma", "Parenchyma"], 1, "Xylem conduits carry water upward."),
            ("Which simple living plant tissue stores air in large cavities so aquatic plants like lotus float easily?", "Aerenchyma (specialised parenchyma)", ["Sclerenchyma", "Suberised cork", "Xylem tracheids"], 2, "Aerenchyma provides buoyancy in hydrophytes."),
            ("Which muscle tissue in the human body is cylindrical, branched, uninucleate, and involuntary (never fatigues)?", "Cardiac muscle (heart)", ["Striated skeletal muscle", "Unstriated smooth muscle", "Ligament fibres"], 1, "Cardiac muscle cells are cylindrical, branched, uninucleate, and involuntary."),
            ("Why is mature cork bark impervious to both water and gases around old tree trunks?", "Cork cell walls are coated thickly with suberin and contain no intercellular spaces", ["Cork cells actively pump chlorophyll outward", "Phloem sap freezes outside the bark", "Stomata seal with chitin wax"], 2, "Suberin seals dead cork outer protective layers."),
            ("Which animal epithelial tissue lines the delicate lung alveoli and blood capillaries to allow rapid diffusion?", "Simple squamous epithelium", ["Stratified squamous epithelium", "Ciliated columnar epithelium", "Cuboidal gland epithelium"], 2, "Extremely flat squamous cells minimise diffusion distance."),
            ("Which blood cell fragment initiates clotting at wounds, while plasma carries hormones, salts, and $\\text{CO}_2$?", "Platelets (thrombocytes)", ["Osteocytes", "Chondrocytes", "Neurons"], 1, "Platelets plug bleeding leaks via clotting cascade."),
            ("What connective tissue matrix consists of fluid plasma without solid fibres, unlike rigid bone matrix?", "Blood", ["Cartilage", "Tendon", "Ligament"], 1, "Blood is a fluid connective tissue."),
            ("What distinguishes bone matrix composition from flexible cartilage matrix?", "Bone has hard calcium and phosphorus compounds; cartilage has flexible proteins and sugars", ["Cartilage contains iron crystals; bone is liquid collagen", "Both are made entirely of silica fibers", "Cartilage conducts electrical impulses like axons"], 2, "Mineralised Ca/P gives bone rigid structural support."),
        ]
        food_9 = [
            ("Distinguish intercropping from mixed cropping in NCERT sustainable agriculture.", "Intercropping grows two crops in definite alternating row patterns (e.g. soybean + maize); mixed cropping sows seeds together randomly", ["Intercropping grows crops in ponds; mixed cropping uses only urea", "Mixed cropping alternates crops over sequential years only", "Intercropping eliminates water irrigation permanently"], 2, "Row patterns prevent pest spread across the field and separate harvesting."),
            ("What is crop rotation, and why are legumes included between two cereal crops?", "Growing different crops in pre-planned succession; *Rhizobium* in legume roots replenishes soil nitrogen naturally", ["Flooding paddy fields continuously every season", "Spraying high-dose NPK weekly on wheat monocultures", "Burning crop stubble after harvest"], 2, "Crop rotation maintains nutrient balance and disrupts pest life cycles."),
            ("Name the Italian bee species commonly used commercially in India for high honey yield and low stinging.", "*Apis mellifera*", ["*Apis dorsata*", "*Apis florae*", "*Penaeus monodon*"], 2, "*Apis mellifera* produces high honey yields and stays in hives well."),
            ("Differentiate capture fishing vs culture fishery (mariculture/aquaculture) and give one Indian marine finfish.", "Capture catches wild fish naturally; culture farms fish artificially; marine finfish include Pomfret / Mullets / Bhetki", ["Capture means pond aquaculture; marine finfish are Catla and Rohu", "Both extract pearls exclusively from freshwater rivers", "Culture fishery happens only in mountain glaciers"], 1, "Catla/Rohu are freshwater carp; Mullets/Bhetki/Pomfret/Mackerel are marine."),
            ("Which cross-breeding traits are combined when mating exotic dairy cattle (Jersey, Brown Swiss) with indigenous breeds (Red Sindhi, Sahiwal)?", "Long lactation period of exotic breeds + strong disease resistance of local breeds", ["Higher drought tolerance + wool yield", "Wing span + egg shell colour", "Lower milk fat + higher salinity need"], 2, "Cross-breeding combines high milk duration with tropical immunity."),
            ("Compare manure and chemical fertilisers regarding humus content and long-term soil health.", "Manure adds bulky organic humus improving water retention and texture; excess fertilisers pollute water and harm soil microbes", ["Fertilisers add bulk humus; manure contains zero nutrients", "Manure turns sandy soil into acidic rock", "Both are synthetically distilled from crude oil"], 1, "Organic manure sustains soil structure without eutrophication."),
            ("Which three biotic factors ruin stored cereal grains in warehouses, and how do moisture levels trigger damage?", "Insects, rodents, fungi/bacteria; high moisture encourages fungal moulds and loss of seed germination", ["Wind, nitrogen, oxygen", "Ozone, argon, sunlight", "Earthworms, Rhizobium, bees"], 1, "Grain moisture above safe dryness promotes fungal decay and weevil infestation."),
            ("Differentiate broilers and layers in scientific poultry farming management.", "Broilers are raised rapidly for meat (protein & fat-rich feed, Vitamin A/K); layers are kept for egg production", ["Broilers lay eggs daily; layers are ornamental parrots", "Both receive identical starvation diets in summer", "Layers require deep marine saltwater ponds"], 2, "Poultry diets and housing conditions differ for meat vs eggs."),
        ]

        # Add curated Biology Ch 6 & 12 blocks cleanly if needed
        if (class_level, ch_num) == (9, 6):
            for pr, co, di, df, ex in tissues_9:
                try_add(pr, co, di, df, ex)
        if (class_level, ch_num) == (9, 12):
            for pr, co, di, df, ex in food_9:
                try_add(pr, co, di, df, ex)

        # Numeric, stoichiometric & scenario variations across ALL Science chapters (8, 9, 10)
        reac_pairs = [
            ("Zinc", "$\\text{CuSO}_4$", True), ("Iron", "$\\text{CuSO}_4$", True),
            ("Copper", "$\\text{FeSO}_4$", False), ("Magnesium", "$\\text{ZnSO}_4$", True),
            ("Silver", "$\\text{Cu(NO}_3)_2$", False), ("Aluminium", "$\\text{Fe}_2(\\text{SO}_4)_3$", True),
            ("Zinc", "$\\text{FeSO}_4$", True), ("Lead", "$\\text{MgCl}_2$", False),
            ("Copper", "$\\text{AgNO}_3$", True), ("Gold", "$\\text{HCl}$", False),
            ("Magnesium", "$\\text{CuSO}_4$", True), ("Iron", "$\\text{ZnSO}_4$", False),
        ]
        molar_items = [
            (18, "$\\text{H}_2\\text{O}$"), (44, "$\\text{CO}_2$"), (16, "$\\text{CH}_4$"),
            (28, "$\\text{N}_2$"), (32, "$\\text{O}_2$"), (58.5, "$\\text{NaCl}$"),
            (17, "$\\text{NH}_3$"), (64, "$\\text{SO}_2$"), (100, "$\\text{CaCO}_3$"),
            (40, "$\\text{NaOH}$"), (98, "$\\text{H}_2\\text{SO}_4$"), (180, "$\\text{C}_6\\text{H}_{12}\\text{O}_6$"),
        ]

        for i in range(1, 220):
            if len(out) >= needed:
                break
            if (class_level, ch_num) == (10, 4):
                n_c, name = alkanes[i % len(alkanes)]
                if i % 2 == 0:
                    h_cnt = 2 * n_c + 2
                    bonds = 3 * n_c + 1
                    ans, di = _unique_num_distractors(float(bonds), [float(bonds - 1), float(h_cnt), float(bonds + 2)], "single covalent bonds", allow_negative=False)
                    try_add(f"How many single covalent bonds are present in a molecule of {name} ($\\text{{C}}_{{{n_c}}}\\text{{H}}_{{{h_cnt}}}$)?",
                            ans, di, 2, f"Each $\\text{{C}}_n\\text{{H}}_{{2n+2}}$ alkane has $3({n_c}) + 1 = {bonds}$ single covalent bonds.")
                else:
                    steps = i % 6 + 1
                    diff_u = steps * 14
                    ans, di = _unique_num_distractors(float(diff_u), [float(steps * 12), float(steps * 16), float(diff_u + 2)], "u", allow_negative=False)
                    try_add(f"By how many atomic mass units ($\\text{{u}}$) do two alkanes differing by {steps} $-\\text{{CH}}_2-$ unit(s) differ in molecular mass?",
                            ans, di, 1, f"Each $-\\text{{CH}}_2-$ group adds $12 + 2(1) = 14\\text{{ u}}$: ${steps} \\times 14 = {diff_u}\\text{{ u}}$.")

            elif (class_level, ch_num) == (10, 2):
                s_f, p_desc, parents = salts[i % len(salts)]
                if i % 2 == 0:
                    try_add(f"Predict whether an aqueous solution of salt {s_f} is acidic, basic, or neutral (and its approximate pH range).",
                            p_desc, ["Acidic ($\\text{pH} < 7$)", "Neutral ($\\text{pH} = 7$)", "Basic ($\\text{pH} > 7$)", "Amphoteric ($\\text{pH} = 14$)"],
                            2, f"{s_f} comes from {parents}.")
                else:
                    ph_a, ph_b = rng.randint(1, 5), rng.randint(8, 13)
                    try_add(f"Solution $X$ has pH {ph_a} and solution $Y$ has pH {ph_b}. Which turns phenolphthalein pink and which has higher $[\\text{{H}}^+]$?",
                            f"$Y$ turns phenolphthalein pink; $X$ has higher $[\\text{{H}}^+]$",
                            [f"$X$ turns phenolphthalein pink; $Y$ has higher $[\\text{{H}}^+]$",
                             f"Both remain colourless; $Y$ has higher $[\\text{{H}}^+]$",
                             f"$Y$ turns red litmus blue only; both have equal $[\\text{{H}}^+]$"], 1,
                            f"pH {ph_a} ($<7$) is acidic with high $[\\text{{H}}^+]$; pH {ph_b} ($>7$) is basic and turns phenolphthalein pink.")

            elif (class_level, ch_num) in {(10, 1), (10, 3)}:
                m1, m2, can_disp = reac_pairs[i % len(reac_pairs)]
                if i % 3 == 0 and ch_num == 1:
                    mult = rng.randint(1, 20)
                    h2_moles = mult * 2
                    o2_moles = mult
                    h2o_moles = mult * 2
                    ans, di = _unique_num_distractors(float(o2_moles), [float(h2_moles), float(h2_moles + o2_moles), float(o2_moles + 2)], "mol O2", allow_negative=False)
                    try_add(f"In complete reaction $2\\text{{H}}_2 + \\text{{O}}_2 \\to 2\\text{{H}}_2\\text{{O}}$, how many moles of $\\text{{O}}_2$ react completely with {h2_moles} moles of $\\text{{H}}_2$ to form {h2o_moles} moles of water?",
                            ans, di, 2, f"By stoichiometry $2:1$, {h2_moles} mol $\\text{{H}}_2$ needs {o2_moles} mol $\\text{{O}}_2$.")
                elif can_disp:
                    try_add(f"When {m1} metal is placed in aqueous {m2} solution (Reactivity $K>Na>Ca>Mg>Al>Zn>Fe>Pb>Cu>Ag>Au$), what occurs?",
                            f"{m1} displaces the less reactive metal ion from {m2} via a displacement redox reaction",
                            [f"No chemical reaction occurs because {m1} sits below copper",
                             f"{m2} precipitates as an insoluble hydrocarbon resin",
                             f"Bubbles of pure nitrogen evolve leaving {m1} unchanged"], 2,
                            f"{m1} is higher in the reactivity series, so it displaces the metal cation in {m2}.")
                else:
                    try_add(f"Can {m1} metal displace the metal cation from aqueous {m2} solution?",
                            f"No, because {m1} is less reactive than the metal in {m2}",
                            [f"Yes, {m1} reacts explosively releasing hydrogen and oxygen",
                             f"Yes, {m1} precipitates the salt via double displacement immediately",
                             f"Yes, provided dilute sugar water acts as catalyst"], 1,
                            f"Lower-reactivity {m1} cannot reduce or displace a more reactive cation.")

            elif (class_level, ch_num) in {(10, 5), (10, 6), (10, 7), (10, 8), (10, 10), (10, 12), (10, 13)}:
                if ch_num == 8:
                    total = rng.choice([120, 200, 320, 400, 500, 600, 1000, 1600, 2000, 2400, 3200, 4000])
                    if i % 2 == 0:
                        tt_n = total // 4
                        ans, di = _unique_num_distractors(float(tt_n), [float(3 * tt_n), float(total // 2), float(tt_n + 50)], "dwarf plants", allow_negative=False)
                        try_add(f"In a monohybrid tall ($TT$) $\\times$ dwarf ($tt$) pea cross producing {total} $F_2$ plants, how many plants are expected to be dwarf ($tt$)?",
                                ans, di, 2, f"Recessive $tt$ comprises $\\frac{{1}}{{4}}$ of $F_2$: ${total}/4 = {tt_n}$.")
                    else:
                        het_n = total // 2
                        ans, di = _unique_num_distractors(float(het_n), [float(total // 4), float((3 * total) // 4), float(het_n + 40)], "heterozygous plants", allow_negative=False)
                        try_add(f"Out of {total} $F_2$ pea plants from Mendel's monohybrid cross ($Tt \\times Tt$), how many carry the heterozygous genotype $Tt$?",
                                ans, di, 3, f"Genotypic ratio $1\\,TT : 2\\,Tt : 1\\,tt \\implies \\frac{{2}}{{4}} = \\frac{{1}}{{2}}$ of {total} $= {het_n}$.")
                elif ch_num == 10:
                    far_cm = rng.randrange(40, 500, 20)
                    p_d = -100.0 / far_cm
                    ans, di = _unique_num_distractors(p_d, [-p_d, p_d * 2.0, p_d / 2.0], "D")
                    try_add(f"A myopic eye has a far point at {far_cm} cm. What lens power must be prescribed for clear distance vision?",
                            ans, di, 2, f"$f = -{far_cm/100:.2f}\\text{{ m}} \\Rightarrow P = 1/f = {_fmt_str(p_d)}\\text{{ D}}$.")
                elif ch_num == 13:
                    p_e = rng.randrange(500, 95000, 500)
                    t3 = p_e * 0.01
                    ans, di = _unique_num_distractors(t3, [p_e * 0.1, p_e * 0.001, t3 * 5], "J", allow_negative=False)
                    try_add(f"In a food chain where producers trap {p_e} J, how much energy reaches the third trophic level ($T_3$) via the 10% law?",
                            ans, di, 2, f"$T_2 = {_fmt_str(p_e*0.1)}\\text{{ J}}$, $T_3 = {_fmt_str(t3)}\\text{{ J}}$.")
                elif ch_num == 12:
                    p_w = rng.choice([440, 550, 660, 880, 1100, 1320, 1540, 1760, 2200, 3300])
                    amp = p_w / 220.0
                    ans, di = _unique_num_distractors(amp, [amp * 2.0, amp / 2.0, 220.0 / p_w], "A", allow_negative=False)
                    try_add(f"An electrical heater rated {p_w} W connects to $220\\text{{ V}}$ mains. Calculate its operating current.",
                            ans, di, 2, f"$I = P / V = {p_w} / 220 = {_fmt_str(amp)}\\text{{ A}}$.")
                elif ch_num in {6, 7}:
                    n_gam = rng.randint(6, 38)
                    zig = 2 * n_gam
                    if i % 2 == 0:
                        ans, di = _unique_num_distractors(float(zig), [float(n_gam), float(zig * 2), float(n_gam + 2)], "chromosomes", allow_negative=False)
                        try_add(f"If an organism's gamete carries $n = {n_gam}$ chromosomes, how many chromosomes will its fertilised zygote possess?",
                                ans, di, 1, f"Fertilisation restores $2n = 2({n_gam}) = {zig}$ chromosomes.")
                    else:
                        days_f = rng.choice([15, 20, 25, 30, 40, 45, 60])
                        gen_hrs = rng.choice([20, 30])
                        try_add(f"In an experiment on *Amoeba* binary fission dividing once every {gen_hrs} min, how many cells form from $1$ cell after {gen_hrs * (i % 5 + 2)} minutes?",
                                f"{2 ** (i % 5 + 2)} cells", [f"{(i % 5 + 2) * 2} cells", f"{2 ** (i % 5 + 1)} cells", f"{2 ** (i % 5 + 3)} cells"],
                                2, f"Binary fission doubles population per generation: $2^{{{i % 5 + 2}}} = {2 ** (i % 5 + 2)}$ cells.")

            elif class_level == 9:
                if ch_num == 1:
                    c_t = rng.randint(-30, 240)
                    k_t = c_t + 273
                    ans, di = _unique_num_distractors(float(k_t), [float(c_t - 273), float(abs(273 - c_t)), float(k_t + 27)], "K", allow_negative=False)
                    try_add(f"Convert ${c_t}^\\circ\\text{{C}}$ to Kelvin ($0^\\circ\\text{{C}} = 273\\text{{ K}}$).",
                            ans, di, 1, f"$T(\\text{{K}}) = {c_t} + 273 = {k_t}\\text{{ K}}$.")
                elif ch_num == 2:
                    solute = rng.choice([10, 12, 15, 18, 20, 24, 25, 30, 36, 40, 45, 50, 60, 75, 80])
                    solv = solute * rng.choice([3, 4, 7, 9])
                    pct = (solute / (solute + solv)) * 100.0
                    ans, di = _unique_num_distractors(pct, [(solute / solv) * 100.0, pct / 2.0, 100.0 - pct], "%", allow_negative=False)
                    try_add(f"{solute} g of common salt dissolves in {solv} g of water. Find mass-by-mass percentage concentration.",
                            ans, di, 2, f"$\\text{{Concentration}} = \\frac{{{solute}}}{{{solute+solv}}}\\times 100 = {_fmt_str(pct)}\\%$.")
                elif ch_num == 3:
                    mol_m, formula = molar_items[i % len(molar_items)]
                    moles = rng.choice([0.25, 0.5, 1.5, 2, 2.5, 3, 4, 5, 6, 8])
                    mass_g = moles * mol_m
                    ans, di = _unique_num_distractors(mass_g, [moles / mol_m, mol_m * (moles + 1), mass_g / 2.0], "g", allow_negative=False)
                    try_add(f"Calculate the mass in grams of {moles} moles of {formula} (molar mass $= {mol_m}\\text{{ g/mol}}$).",
                            ans, di, 2, f"Mass $= n \\times M = {moles}\\times {mol_m} = {_fmt_str(mass_g)}\\text{{ g}}$.")
                elif ch_num == 8:
                    m_kg = rng.randint(2, 35)
                    v_ms = rng.randint(3, 25)
                    if i % 2 == 0:
                        mom = m_kg * v_ms
                        ans, di = _unique_num_distractors(float(mom), [float(0.5 * m_kg * v_ms**2), float(m_kg + v_ms), float(mom / 2.0)], "kg m/s", allow_negative=False)
                        try_add(f"Calculate linear momentum of a {m_kg} kg body moving at {v_ms} m/s.",
                                ans, di, 1, f"$p = mv = {m_kg}\\times {v_ms} = {mom}\\text{{ kg m/s}}$.")
                    else:
                        a_acc = rng.randint(2, 12)
                        f_v = m_kg * a_acc
                        ans, di = _unique_num_distractors(float(f_v), [float(m_kg / a_acc), float(m_kg + a_acc), float(f_v * 2)], "N", allow_negative=False)
                        try_add(f"What net horizontal force accelerates a {m_kg} kg crate at {a_acc} $\\text{{m/s}}^2$?",
                                ans, di, 1, f"$F = ma = {m_kg}\\times {a_acc} = {f_v}\\text{{ N}}$.")
                elif ch_num == 9:
                    mass = 6 * rng.randint(1, 35)
                    if i % 2 == 0:
                        w_earth = mass * 10
                        w_moon = w_earth / 6.0
                        ans, di = _unique_num_distractors(w_moon, [float(w_earth), float(mass), w_moon * 2.0], "N", allow_negative=False)
                        try_add(f"A {mass} kg instrument is carried to the Moon ($g_{{\\text{{Earth}}}} = 10\\text{{ m/s}}^2$). Find its Moon weight.",
                                ans, di, 2, f"$W_{{\\text{{Moon}}}} = \\frac{{m g}}{{6}} = \\frac{{{w_earth}}}{{6}} = {_fmt_str(w_moon)}\\text{{ N}}$.")
                    else:
                        t_fall = rng.randint(1, 20)
                        h_drop = 0.5 * 10.0 * (t_fall ** 2)
                        ans, di = _unique_num_distractors(h_drop, [float(10 * t_fall), float(10 * t_fall**2), h_drop / 2.0], "m", allow_negative=False)
                        try_add(f"Dropped from rest, a ball falls freely for {t_fall} s ($g = 10\\text{{ m/s}}^2$). How far does it fall?",
                                ans, di, 2, f"$h = \\frac{{1}}{{2}}gt^2 = 5({t_fall}^2) = {_fmt_str(h_drop)}\\text{{ m}}$.")
                elif ch_num in {5, 6, 12}:
                    if ch_num == 12:
                        ha = rng.randint(2, 15)
                        yld = rng.choice([25, 30, 35, 40, 45])
                        tot_q = ha * yld
                        ans, di = _unique_num_distractors(float(tot_q), [float(tot_q / 2.0), float(ha + yld), float(tot_q * 2.0)], "quintals", allow_negative=False)
                        try_add(f"A farmer harvests wheat yielding {yld} quintals/hectare using improved crop variety across a {ha}-hectare field. Calculate total grain yield.",
                                ans, di, 1, f"Total yield $= {ha} \\times {yld} = {tot_q}$ quintals.")
                    else:
                        n_chr = rng.randint(4, 36) * 2
                        if i % 2 == 0:
                            try_add(f"A plant species has diploid count $2n = {n_chr}$ in root cells. How many chromosomes are present in each pollen gamete formed by meiosis?",
                                    f"{n_chr // 2} chromosomes", [f"{n_chr} chromosomes", f"{n_chr * 2} chromosomes", f"{max(2, n_chr // 4)} chromosomes"], 1,
                                    f"Meiosis halves $2n={n_chr}$ to haploid $n={n_chr//2}$.")
                        else:
                            try_add(f"A leaf meristematic cell with $2n = {n_chr}$ chromosomes divides by mitosis. How many chromosomes will each daughter cell contain?",
                                    f"{n_chr} chromosomes", [f"{n_chr // 2} chromosomes", f"{n_chr * 2} chromosomes", f"{n_chr + 2} chromosomes"], 1,
                                    f"Mitosis preserves the identical diploid count $2n={n_chr}$.")

            elif class_level == 8:
                if ch_num == 4:
                    kg = rng.choice([1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0])
                    cv_v = rng.choice([15000, 20000, 25000, 40000, 45000, 50000, 55000])
                    heat = kg * cv_v
                    ans, di = _unique_num_distractors(heat, [cv_v / kg, heat / 2.0, heat * 2.0], "kJ", allow_negative=False)
                    try_add(f"Calculate heat released by completely burning {kg} kg of a fuel of calorific value {cv_v} kJ/kg.",
                            ans, di, 2, f"Heat $= {kg} \\times {cv_v} = {_fmt_str(heat)}\\text{{ kJ}}$.")
                elif ch_num == 7:
                    age_pct = rng.choice([(10, 78), (11, 81), (12, 84), (13, 88), (14, 92), (15, 95), (16, 98)])
                    full_h = rng.choice([150, 160, 165, 170, 175, 180, 185])
                    curr = round(full_h * age_pct[1] / 100.0, 1)
                    ans, di = _unique_num_distractors(float(full_h), [curr, float(full_h - 15), float(full_h + 15)], "cm", allow_negative=False)
                    try_add(f"A child at age {age_pct[0]} measures {curr} cm, representing {age_pct[1]}% of adult height. Estimate full height.",
                            ans, di, 2, f"Full height $\\approx \\frac{{{curr}}}{{{age_pct[1]}}}\\times 100 = {full_h}\\text{{ cm}}$.")
                elif ch_num == 8:
                    force_n = rng.randrange(30, 500, 15)
                    area = rng.choice([0.5, 1.5, 2.0, 2.5, 4.0, 5.0, 10.0])
                    pr = force_n / area
                    ans, di = _unique_num_distractors(pr, [force_n * area, pr * 2.0, pr / 2.0], "Pa", allow_negative=False)
                    try_add(f"A uniform force of {force_n} N presses perpendicularly onto an area of {area} $\\text{{m}}^2$. Calculate the pressure exerted.",
                            ans, di, 1, f"$P = F/A = {force_n}/{area} = {_fmt_str(pr)}\\text{{ Pa}}$.")
                elif ch_num == 10:
                    osc = rng.randrange(20, 300, 10)
                    sec = rng.choice([2, 4, 5, 8, 10, 20])
                    hz = osc / sec
                    ans, di = _unique_num_distractors(hz, [sec / osc, float(osc * sec), hz + 5], "Hz", allow_negative=False)
                    try_add(f"A tuning fork completes {osc} vibrations in {sec} s. Calculate its vibration frequency.",
                            ans, di, 1, f"$f = \\frac{{{osc}}}{{{sec}}} = {_fmt_str(hz)}\\text{{ Hz}}$.")
                elif ch_num == 13:
                    if i % 2 == 0:
                        inc = rng.randrange(12, 78, 3)
                        tot_r = 2 * inc
                        ans, di = _unique_num_distractors(float(tot_r), [float(inc), float(90 - inc), float(2 * (90 - inc))], "deg", allow_negative=False)
                        try_add(f"Light strikes a plane mirror at incidence angle ${inc}^\\circ$. Find the angle between the incident and reflected rays.",
                                ans, di, 2, f"$i = r = {inc}^\\circ \\implies i + r = {tot_r}^\\circ$.")
                    else:
                        m_ang = rng.choice([15, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120])
                        imgs = (360 // m_ang) - 1
                        ans, di = _unique_num_distractors(float(imgs), [float(360 // m_ang), float(imgs + 2), float(max(1, imgs - 2))], "images", allow_negative=False)
                        try_add(f"Two plane mirrors meet at ${m_ang}^\\circ$. How many images of an object between them appear?",
                                ans, di, 2, f"Number of images $= \\frac{{360^\\circ}}{{{m_ang}^\\circ}} - 1 = {imgs}$.")
                else:
                    # Applied Class 8 Science field calculations (Ch 1,2,3,5,6,9,11,12) matching real units
                    f1, f2 = rng.randint(15, 95), rng.randint(5, 45)
                    net_f = f1 + f2 if i % 2 == 0 else abs(f1 - f2)
                    direction_s = "the same direction" if i % 2 == 0 else "opposite directions"
                    ans, di = _unique_num_distractors(float(net_f), [float(f1), float(f2), float(f1 + f2 if i % 2 else abs(f1 - f2))], "N")
                    try_add(f"Two horizontal forces of {f1} N and {f2} N act together in {direction_s} during a lab experiment. Find the net force.",
                            ans, di, 1, f"Net resultant force $= {_fmt_str(net_f)}\\text{{ N}}$.")

    return out

    return out


def main() -> None:
    if not EXTRACTED_PATH.is_file():
        raise FileNotFoundError(f"Missing extracted textbooks: {EXTRACTED_PATH}")
    with EXTRACTED_PATH.open("r", encoding="utf-8") as fh:
        tb_data = json.load(fh)

    branch_pools = _build_global_branch_keyword_pools()
    by_course_ch: dict[tuple[int, str, int], list[dict[str, object]]] = defaultdict(list)
    seen_prompts: dict[tuple[int, str, int], set[str]] = defaultdict(set)

    for prob in get_curated_ncert_problems():
        k = (prob.class_level, prob.subject, prob.chapter_number)
        if prob.prompt.lower() not in seen_prompts[k]:
            seen_prompts[k].add(prob.prompt.lower())
            by_course_ch[k].append(prob.to_dict())

    for mq in get_ncert_math_questions():
        ch_num = mq.chapter_number or 1
        k = (10, "maths", ch_num)
        if mq.prompt.lower() not in seen_prompts[k]:
            seen_prompts[k].add(mq.prompt.lower())
            by_course_ch[k].append({
                "id": mq.id,
                "class_level": 10,
                "subject": "maths",
                "chapter_number": ch_num,
                "chapter_title": mq.chapter_title or f"Chapter {ch_num}",
                "kind": mq.kind,
                "prompt": mq.prompt,
                "answer": mq.answer,
                "topic": mq.topic,
                "difficulty": mq.difficulty,
                "explanation": mq.explanation,
                "source": mq.source,
                "options": list(mq.options),
                "answer_index": mq.answer_index,
                "keywords": list(mq.keywords),
            })

    for cl, subj in CORE_COURSE_KEYS:
        course = COURSES[(cl, subj)]
        prompts_map = {ch.number: seen_prompts[(cl, subj, ch.number)] for ch in course.chapters}
        tb_qs = _build_textbook_questions(tb_data, cl, subj, prompts_map, branch_pools)
        for ch_num, items in tb_qs.items():
            by_course_ch[(cl, subj, ch_num)].extend(items)

    final_bank: dict[str, list[dict[str, object]]] = {}
    diff_totals: Counter[int] = Counter()
    ch_counts: list[tuple[str, int, int, Counter[int]]] = []

    for cl, subj in CORE_COURSE_KEYS:
        course = COURSES[(cl, subj)]
        course_key = f"{cl}:{subj}"
        course_list: list[dict[str, object]] = []
        for ch in course.chapters:
            k = (cl, subj, ch.number)
            items = by_course_ch[k]
            if len(items) < TARGET_PER_CHAPTER:
                items.extend(_parametric_topup(cl, subj, ch.number, TARGET_PER_CHAPTER - len(items), seen_prompts[k]))

            curated_first = [x for x in items if x.get("source") == "ncert"]
            tb_rest = [x for x in items if x.get("source") != "ncert"]

            selected: list[dict[str, object]] = list(curated_first[:TARGET_PER_CHAPTER])
            if len(selected) < TARGET_PER_CHAPTER:
                d1 = [x for x in tb_rest if x["difficulty"] == 1]
                d2 = [x for x in tb_rest if x["difficulty"] == 2]
                d3 = [x for x in tb_rest if x["difficulty"] == 3]
                idx = 0
                while len(selected) < TARGET_PER_CHAPTER and (idx < len(d1) or idx < len(d2) or idx < len(d3)):
                    for bucket in (d1, d2, d3):
                        if len(selected) < TARGET_PER_CHAPTER and idx < len(bucket):
                            selected.append(bucket[idx])
                    idx += 1

            selected.sort(
                key=lambda q: (
                    int(q["difficulty"]),
                    0 if q.get("source") == "ncert" else 1,
                    str(q["id"]),
                )
            )
            course_list.extend(selected)
            d_cnt = Counter(int(q["difficulty"]) for q in selected)
            diff_totals.update(d_cnt)
            ch_counts.append((course_key, ch.number, len(selected), d_cnt))

        final_bank[course_key] = course_list

    OUT_PATH.write_text(json.dumps(final_bank, ensure_ascii=False, indent=2), encoding="utf-8")

    total_qs = sum(len(v) for v in final_bank.values())
    print(f"Saved {total_qs} total questions across {len(ch_counts)} chapters to {OUT_PATH}")
    print("Global difficulty distribution:", dict(sorted(diff_totals.items())))
    under = [(ck, cn, n) for ck, cn, n, _ in ch_counts if n < TARGET_PER_CHAPTER]
    print(f"Chapters with exactly {TARGET_PER_CHAPTER}: {len(ch_counts) - len(under)} / {len(ch_counts)}")
    for ck, cn, n in under:
        print(f"  UNDER {TARGET_PER_CHAPTER}: {ck} Ch {cn} -> {n}")


if __name__ == "__main__":
    main()
