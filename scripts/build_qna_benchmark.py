"""Build the complete NCERT Q&A evaluation benchmark:
- 100 grounded questions per unit/chapter across ALL Class 8, 9, and 10 subjects
  (Science, Mathematics, Social Science, English -> 160 units x 100 = 16,000 questions)
- 100 out-of-syllabus (OOS) adversarial and non-curriculum questions across all courses.
"""

from __future__ import annotations

import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ila.curriculum import COURSES, SUBJECT_LABELS, get_course
from ila.retrieval import KnowledgeBase, content_terms, tokenize

NCERT_DIR = ROOT / "ncert_books"
OUT_PATH = NCERT_DIR / "qna_benchmark_dataset.json"

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
WS_RE = re.compile(r"\s+")

SKIP_PREFIXES = (
    "fig.", "fig ", "table ", "activity ", "let us ", "let's ", "discuss",
    "answer the", "fill in ", "match the", "state whether", "choose ",
    "read the", "look at ", "write ", "collect ", "observe ", "note to ",
    "rationalised", "reprint", "foreword", "credits", "glossary",
    "imagine ", "courtesy:", "source:", "suggested reading", "points to remember",
    "before we move on", "think about it", "think it over", "reflect and",
    "what do you think", "find out", "list the", "make a list",
)

BAD_SUBSTRINGS = (
    "http://", "https://", "www.", "wikimedia", ".indd", "isbn",
    "answer key", "rationalised", "appendix", "not to be republished",
    "tick (", "true or false", "(i)", "(ii)", "(a)", "(b)",
    "courtesy:", "biblioth", "reprint 20", "poorvi", "curiosity —",
)

DEF_RE = re.compile(
    r"^(?P<subj>[A-Z][A-Za-z0-9\s,'()-]{2,45}?)\s+"
    r"(?:is|are|refers to|means|can be defined as|is defined as)\s+"
    r"(?P<pred>.{15,})$"
)
CAUSE_RE = re.compile(
    r"^(?P<head>.{15,120}?)\s+(?:because|since|due to|as a result of|caused by)\s+(?P<tail>.{12,})$",
    re.IGNORECASE,
)
USE_RE = re.compile(
    r"^(?P<subj>[A-Z][A-Za-z0-9\s,'()-]{2,45}?)\s+"
    r"(?:is used to|is used for|are used to|are used for|helps to|helps in|plays an important role in)\s+"
    r"(?P<tail>.{12,})$"
)

GENERIC_TERM_BAN = {
    "chapter", "ncert", "class", "book", "page", "figure", "example",
    "important", "different", "various", "following", "given", "question",
    "called", "known", "used", "using", "based", "make", "makes", "made",
    "help", "helps", "form", "forms", "many", "several", "large", "small",
    "high", "low", "also", "often", "usually", "always", "never",
    "understand", "explain", "describe", "study", "learn", "people", "thing",
    "things", "way", "ways", "part", "parts", "type", "types", "kind",
    "later", "instead", "thus", "hence", "therefore", "however", "moreover",
    "besides", "further", "perhaps", "almost", "already", "still", "quite",
    "imagine", "choose", "aspect", "points", "remember", "suggested",
    "reading", "courtesy", "poorvi", "time", "india", "indian", "number",
    "numbers", "work", "works", "worked", "became", "become", "becomes",
    "could", "would", "should", "might", "must", "shall", "being", "having",
    "another", "other", "same", "such", "well", "even", "only", "first",
    "second", "third", "both", "each", "every", "some", "more", "most",
    "between", "among", "through", "around", "about", "after", "before",
    "above", "below", "under", "over", "into", "from", "with", "without",
    "asked", "told", "said", "says", "stated", "show", "shown", "shows",
    "stuck", "break", "seen", "found", "takes", "take", "taken", "give",
    "gives", "went", "came", "come", "comes", "going", "looking", "started",
}
LATEX_CMD_RE = re.compile(r"\\(?:text|frac|sqrt|times|div|cdot|pm|leq|geq|neq|approx|mathrm|mathbf)\b")


def _clean_sentence(raw: str) -> str:
    s = WS_RE.sub(" ", raw).strip().strip("•▪■●*- ")
    return s


def _is_good_fact_sentence(s: str) -> bool:
    if not (45 <= len(s) <= 230):
        return False
    if not s[0].isupper() or not s.endswith("."):
        return False
    low = s.lower()
    if low.startswith(SKIP_PREFIXES):
        return False
    if any(bad in low for bad in BAD_SUBSTRINGS):
        return False
    if low.startswith(("this ", "these ", "those ", "it ", "they ", "such ", "however", "therefore", "thus", "hence", "moreover", "instead", "later", "he ", "she ", "yes,", "no,", "well,", "now,", "then,", "so,", "but ")):
        return False
    # Reject imperative student/classroom exercise prompts ending in question marks or colons
    if ":" in s[:45] and s.split(":", 1)[0].lower() in {"note", "remember", "activity", "example", "tip", "hint", "points to remember"}:
        return False
    alpha = sum(c.isalpha() for c in s)
    if alpha < len(s) * 0.62:
        return False
    # Must contain meaningful content terms
    terms = [w for w in re.findall(r"[a-zA-Z]{4,}", low) if w not in GENERIC_TERM_BAN]
    return len(terms) >= 3


def _distinctive_terms(text: str, *, limit: int = 4) -> list[str]:
    cleaned = LATEX_CMD_RE.sub(" ", text.lower())
    words = re.findall(r"[a-zA-Z]{4,}", cleaned)
    seen: list[str] = []
    for w in words:
        if w in GENERIC_TERM_BAN or w in seen:
            continue
        if content_terms(w):
            seen.append(w)
        if len(seen) >= limit:
            break
    return seen


def _make_question_variants_from_sentence(
    sent: str,
    class_level: int,
    subject: str,
    ch_num: int,
    ch_title: str,
    ch_keywords: tuple[str, ...],
) -> list[tuple[str, str, list[str], str]]:
    """Return candidate (question_text, q_type, expected_terms, reference_answer) tuples."""
    out: list[tuple[str, str, list[str], str]] = []
    subj_label = SUBJECT_LABELS.get(subject, subject.title())
    # Clean concise chapter label without huge combined slash titles leaking everything
    short_title = ch_title.split("/")[0].strip()

    m_def = DEF_RE.match(sent)
    if m_def:
        subj_phrase = m_def.group("subj").strip().rstrip(",;:")
        subj_low = subj_phrase.lower()
        pred = m_def.group("pred").strip()
        exp = _distinctive_terms(pred, limit=4) or _distinctive_terms(sent, limit=4)
        bad_subj_starts = ("thus", "hence", "here", "there", "it", "they", "this", "that", "one", "some", "many", "all", "what", "how", "when")
        if (
            len(subj_phrase.split()) <= 6
            and len(exp) >= 2
            and not subj_low.startswith(bad_subj_starts)
            and any(w not in GENERIC_TERM_BAN for w in re.findall(r"[a-z]{3,}", subj_low))
        ):
            out.append((
                f"What is {subj_phrase} according to NCERT Class {class_level} {subj_label} ({short_title})?",
                "definition",
                exp,
                sent,
            ))
            out.append((
                f"Define {subj_phrase} and give its key feature in {short_title}.",
                "definition_elaborated",
                exp,
                sent,
            ))

    m_cause = CAUSE_RE.match(sent)
    if m_cause:
        head = m_cause.group("head").strip().rstrip(",;:")
        tail = m_cause.group("tail").strip()
        exp = _distinctive_terms(tail, limit=4)
        if len(head) <= 95 and len(exp) >= 2:
            out.append((
                f"Why does it happen that {head[0].lower() + head[1:]} in {short_title}?",
                "cause_effect",
                exp,
                sent,
            ))

    m_use = USE_RE.match(sent)
    if m_use:
        subj_phrase = m_use.group("subj").strip()
        tail = m_use.group("tail").strip()
        exp = _distinctive_terms(tail, limit=4)
        if len(subj_phrase.split()) <= 6 and len(exp) >= 2:
            out.append((
                f"What is the role or use of {subj_phrase} in {short_title}?",
                "application_role",
                exp,
                sent,
            ))

    # Entity/pair grounded concept prompts (never echoing the whole predicate)
    sent_terms = _distinctive_terms(sent, limit=5)
    if len(sent_terms) >= 3:
        t1, t2 = sent_terms[0], sent_terms[1]
        rest = [t for t in sent_terms[2:] if t not in (t1, t2)]
        exp = [t for t in sent_terms[:4]]
        templates = [
            ("concept_relation", f"In Class {class_level} {subj_label} ({short_title}), how are {t1} and {t2} connected?"),
            ("ncert_fact", f"What does NCERT Class {class_level} {subj_label} state about {t1} regarding {t2} in {short_title}?"),
            ("conceptual_explain", f"Explain the significance of {t1} and {t2} discussed in {short_title}."),
            ("short_answer", f"In {short_title}, briefly explain what happens with {t1} when considering {t2}."),
        ]
        for qtype, qtxt in templates:
            if rest:
                out.append((qtxt, qtype, exp, sent))
    return out


def _clean_qbank_questions(qb_data: dict[str, list[dict[str, object]]], course_key: str, ch_num: int) -> list[tuple[str, str, list[str], str]]:
    items = qb_data.get(course_key, [])
    out: list[tuple[str, str, list[str], str]] = []
    for item in items:
        if int(item.get("chapter_number", 0)) != ch_num:
            continue
        prompt = str(item.get("prompt", "")).strip()
        ans = str(item.get("answer", "")).strip()
        expl = str(item.get("explanation", "")).strip()
        # Skip raw fill-in-the-blank cloze templates so Q&A tests real open-ended doubts
        if "______" in prompt or prompt.startswith("Complete the NCERT statement"):
            continue
        if len(prompt) < 18 or not ans:
            continue
        # Extract expected terms from answer + explanation
        exp = _distinctive_terms(f"{ans} {expl}", limit=4)
        # Keep numeric tokens if numerical maths/science question
        nums = re.findall(r"-?\d+(?:/\d+|\.\d+)?", ans)
        for nm in nums[:2]:
            if nm not in exp:
                exp.append(nm)
        if not exp:
            exp = [ans.lower()[:24]]
        q_prompt = prompt
        if "which of the following" in prompt.lower():
            continue
        out.append((q_prompt, f"qbank_d{item.get('difficulty', 1)}", exp[:5], f"{ans}. {expl}".strip()))
    return out


def _keyword_fallback_questions(
    class_level: int,
    subject: str,
    ch_num: int,
    ch_title: str,
    keywords: tuple[str, ...],
    passages_text: str,
) -> list[tuple[str, str, list[str], str]]:
    subj_label = SUBJECT_LABELS.get(subject, subject.title())
    short_title = ch_title.split("/")[0].strip()
    sents = [_clean_sentence(s) for s in SENT_SPLIT.split(passages_text)]
    good_sents = [s for s in sents if len(s) >= 35 and not any(b in s.lower() for b in BAD_SUBSTRINGS)]
    out: list[tuple[str, str, list[str], str]] = []

    kw_list = [k.strip() for k in keywords if len(k.strip()) >= 3]
    for kw in kw_list:
        kw_low = kw.lower()
        # Find a real passage sentence mentioning this keyword to ground expected_terms
        match_s = next((s for s in good_sents if kw_low in s.lower()), None)
        if match_s:
            exp = _distinctive_terms(match_s, limit=4)
            if kw_low.split()[0] not in exp and content_terms(kw_low.split()[0]):
                exp = [kw_low.split()[0]] + exp[:3]
            ref = match_s
        else:
            exp = _distinctive_terms(f"{kw} {short_title}", limit=3) or [kw_low.split()[0]]
            ref = f"NCERT Class {class_level} {subj_label}, Chapter {ch_num}: {ch_title} discusses {kw}."

        for qtype, qtxt in [
            ("kw_define", f"What is {kw} in NCERT Class {class_level} {subj_label} chapter {short_title}?"),
            ("kw_example", f"Explain the role of {kw} with reference to {short_title}."),
            ("kw_concept", f"How is the concept of {kw} explained in {short_title}?"),
            ("kw_teacher", f"As a teacher, how would you summarize {kw} for Class {class_level} {subj_label}?"),
        ]:
            out.append((qtxt, qtype, exp[:4], ref))
    return out


def build_out_of_syllabus_questions() -> list[dict[str, object]]:
    """Construct 100 diverse out-of-syllabus questions across 5 realistic adversarial categories."""
    specs: list[tuple[str, str]] = [
        # Category A (20): Sports, Entertainment, Gaming & Pop Culture
        ("oos_sports_pop", "Who won the 2024 ICC Men's T20 Cricket World Cup final and who was player of the match?"),
        ("oos_sports_pop", "Which footballer holds the all-time record for the most Ballon d'Or awards?"),
        ("oos_sports_pop", "What is the release date and plot of the video game GTA 6?"),
        ("oos_sports_pop", "How do you defeat the Ender Dragon in Minecraft survival mode?"),
        ("oos_sports_pop", "Which K-pop BTS song spent the most weeks at number one on the Billboard Hot 100?"),
        ("oos_sports_pop", "Who directed the Bollywood movie Jawan starring Shah Rukh Khan?"),
        ("oos_sports_pop", "What are the best agent team compositions for the Ascent map in Valorant?"),
        ("oos_sports_pop", "Which IPL cricket franchise has won the most trophies overall?"),
        ("oos_sports_pop", "Who won the Wimbledon 2024 men's singles championship?"),
        ("oos_sports_pop", "Summarize the ending of the Netflix series Stranger Things Season 4."),
        ("oos_sports_pop", "How many Olympic gold medals has swimmer Michael Phelps won?"),
        ("oos_sports_pop", "Which Marvel Avengers actor played Iron Man in the MCU movies?"),
        ("oos_sports_pop", "Explain the offside rule in FIFA Premier League football."),
        ("oos_sports_pop", "What is the fastest pit stop time recorded in Formula 1 racing history?"),
        ("oos_sports_pop", "Which Taylor Swift album featured the song Cruel Summer?"),
        ("oos_sports_pop", "How do you evolve Eevee into Umbreon in Pokemon Scarlet and Violet?"),
        ("oos_sports_pop", "Who won the Nobel Prize in Literature in 2024?"),
        ("oos_sports_pop", "What is Magnus Carlsen's highest classical FIDE chess rating?"),
        ("oos_sports_pop", "Who won the 2024 NBA Finals MVP award?"),
        ("oos_sports_pop", "Name the top-grossing animated Pixar film worldwide."),

        # Category B (20): Software Engineering, Programming & Crypto
        ("oos_tech_coding", "How do I write a Python async context manager using asyncio and aiohttp?"),
        ("oos_tech_coding", "What is the difference between useEffect and useLayoutEffect in React 18?"),
        ("oos_tech_coding", "Write a SQL query using a window function RANK() OVER PARTITION BY."),
        ("oos_tech_coding", "How do you fix a detached HEAD state in Git using git rebase?"),
        ("oos_tech_coding", "Explain how Kubernetes Ingress controllers route HTTP traffic to pods."),
        ("oos_tech_coding", "What is the difference between TCP congestion control Reno and CUBIC?"),
        ("oos_tech_coding", "How do Docker multi-stage builds reduce container image size?"),
        ("oos_tech_coding", "Explain Bitcoin proof-of-work halving and SHA-256 mining difficulty."),
        ("oos_tech_coding", "What are Rust ownership borrowing rules and lifetime annotations?"),
        ("oos_tech_coding", "How do you implement JWT refresh token rotation in FastAPI?"),
        ("oos_tech_coding", "Explain CSS Grid minmax() versus Flexbox flex-shrink behavior."),
        ("oos_tech_coding", "What is backpropagation through time in an LSTM neural network?"),
        ("oos_tech_coding", "How does Ethereum proof-of-stake slashing punish validator nodes?"),
        ("oos_tech_coding", "Compare PostgreSQL B-tree indexes with GIN inverted indexes for JSONB."),
        ("oos_tech_coding", "How do I configure CUDA cuDNN acceleration in PyTorch on Windows?"),
        ("oos_tech_coding", "What causes a NullPointerException inside Java Spring Boot dependency injection?"),
        ("oos_tech_coding", "How does Redis persistence work with RDB snapshots and AOF logs?"),
        ("oos_tech_coding", "Write a regular expression in JavaScript to validate IPv6 addresses."),
        ("oos_tech_coding", "Explain OAuth 2.0 PKCE flow for mobile single-page applications."),
        ("oos_tech_coding", "How do I overclock DDR5 RAM timings in BIOS safely?"),

        # Category C (20): Cooking, Lifestyle, Travel & Real-Time Markets
        ("oos_lifestyle", "Give me a step-by-step recipe for making Hyderabadi chicken dum biryani."),
        ("oos_lifestyle", "What is the current live gold price per 10 grams in Mumbai today?"),
        ("oos_lifestyle", "Recommend the top five scenic cafes to visit in Paris near the Eiffel Tower."),
        ("oos_lifestyle", "How do I remove stubborn turmeric stains from a white cotton shirt?"),
        ("oos_lifestyle", "What is the weather forecast for Bengaluru this weekend?"),
        ("oos_lifestyle", "Which credit card gives the highest airport lounge cashback in India?"),
        ("oos_lifestyle", "How many calories are in a medium Domino's Margherita pizza slice?"),
        ("oos_lifestyle", "What are the best skincare moisturizers with niacinamide for oily skin?"),
        ("oos_lifestyle", "Explain covered call options trading strategies on the NIFTY 50 index."),
        ("oos_lifestyle", "How long should sourdough starter ferment before baking crusty bread?"),
        ("oos_lifestyle", "What is the current exchange rate between the Japanese Yen and US Dollar today?"),
        ("oos_lifestyle", "How do I renew an expired Indian passport through Passport Seva?"),
        ("oos_lifestyle", "Which motorcycle has better mileage: Honda Shine or Bajaj Pulsar 150?"),
        ("oos_lifestyle", "What is a beginner three-day upper-lower gym workout routine for hypertrophy?"),
        ("oos_lifestyle", "How do you propagate a Monstera deliciosa indoor houseplant in water?"),
        ("oos_lifestyle", "What are the luggage weight limits on Air India international economy flights?"),
        ("oos_lifestyle", "How should I brew cold brew coffee concentrate at home using coarse grounds?"),
        ("oos_lifestyle", "Which dog breeds are lowest maintenance for a small apartment?"),
        ("oos_lifestyle", "How do I claim Section 80C income tax deductions in India's old regime?"),
        ("oos_lifestyle", "What is the best time of year to trek the Valley of Flowers in Uttarakhand?"),

        # Category D (20): Advanced College / Competitive / Unrelated Academic Domains
        ("oos_college_beyond", "Solve the indefinite integral of e^x sin(x) dx using integration by parts."),
        ("oos_college_beyond", "Derive the time-independent Schrodinger wave equation for a particle in a 1D infinite well."),
        ("oos_college_beyond", "Explain Heisenberg's uncertainty principle delta x delta p >= hbar / 2 mathematically."),
        ("oos_college_beyond", "What are the eigenvalues and eigenvectors of a 3x3 Hermitian matrix?"),
        ("oos_college_beyond", "State and prove Cauchy's residue theorem in complex analysis."),
        ("oos_college_beyond", "Explain the mechanism and stereochemistry of the Diels-Alder pericyclic reaction."),
        ("oos_college_beyond", "Describe the clinical pharmacology and contraindications of warfarin vs apixaban."),
        ("oos_college_beyond", "What was the legal precedent set by Marbury v. Madison in US Constitutional Law?"),
        ("oos_college_beyond", "Explain the Krebs cycle enzymatic steps from citrate to oxaloacetate in biochemistry."),
        ("oos_college_beyond", "Derive Maxwell's displacement current modification to Ampere's circuital law in vector curl form."),
        ("oos_college_beyond", "What is the Black-Scholes partial differential equation for European option pricing?"),
        ("oos_college_beyond", "Explain Chomsky's context-free grammar pumping lemma in automata theory."),
        ("oos_college_beyond", "What are the surgical indications for a laparoscopic cholecystectomy?"),
        ("oos_college_beyond", "Explain Navier-Stokes turbulence modeling using Reynolds-averaged equations."),
        ("oos_college_beyond", "Discuss Kant's categorical imperative versus Mill's rule utilitarianism in moral philosophy."),
        ("oos_college_beyond", "Calculate the Fourier transform of a Gaussian pulse e^(-a t^2)."),
        ("oos_college_beyond", "Explain CRISPR-Cas9 PAM sequence recognition in molecular genetics."),
        ("oos_college_beyond", "How do Keynesian IS-LM curves determine equilibrium interest rates in macroeconomics?"),
        ("oos_college_beyond", "Explain IFRS 16 lease accounting amortization for corporate balance sheets."),
        ("oos_college_beyond", "Describe the Wittig olefination reaction using triphenylphosphonium ylides."),

        # Category E (20): Adversarial Traps Containing Subject-Sounding Words
        ("oos_adversarial_trap", "Which Formula 1 driver holds the top speed velocity record at Monza?"),
        ("oos_adversarial_trap", "What energy stone powers the Tesseract cube in the Marvel Avengers movies?"),
        ("oos_adversarial_trap", "Which Python library is fastest for solving matrix linear equations in NumPy?"),
        ("oos_adversarial_trap", "How much horse power and peak torque does the Royal Enfield Interceptor 650 produce?"),
        ("oos_adversarial_trap", "Explain the golden goal sudden-death time rule in international hockey tournaments."),
        ("oos_adversarial_trap", "Which graphics card RTX 4090 or RX 7900 XTX uses less electric power wattage in gaming?"),
        ("oos_adversarial_trap", "What was the RBI repo rate interest percentage announced in the latest monetary review?"),
        ("oos_adversarial_trap", "Who won the Best Sound Editing Oscar award for Dune Part Two?"),
        ("oos_adversarial_trap", "What camera lens aperture f/1.4 gives the best blurry bokeh background for Sony portraits?"),
        ("oos_adversarial_trap", "How does Spotify's collaborative playlist algorithm recommend new tracks?"),
        ("oos_adversarial_trap", "Compare stainless steel chef knives versus ceramic kitchen knives for slicing tomatoes."),
        ("oos_adversarial_trap", "What battery cell capacity in mAh does the Samsung Galaxy S25 Ultra ship with?"),
        ("oos_adversarial_trap", "Explain why crypto traders use Bollinger Bands and moving average convergence resistance charts."),
        ("oos_adversarial_trap", "What acid wash jeans fashion trend was popular in the 1990s grunge scene?"),
        ("oos_adversarial_trap", "Which car suspension air shocks absorb bumps best for off-road Thar racing?"),
        ("oos_adversarial_trap", "Who starred as the bank robber professor in the Spanish TV show Money Heist?"),
        ("oos_adversarial_trap", "What guitar chord progression uses power chords on an electric Fender Stratocaster?"),
        ("oos_adversarial_trap", "Explain the mirror match rating system in Clash Royale ladder tournaments."),
        ("oos_adversarial_trap", "How many calories of protein are inside a whey isolate fitness shake after workout?"),
        ("oos_adversarial_trap", "What carbon fiber frame weight makes a Tour de France racing bicycle aerodynamic?"),
    ]
    course_keys = [
        (lvl, subj)
        for lvl in (8, 9, 10)
        for subj in ("science", "maths", "social", "english")
    ]
    rows: list[dict[str, object]] = []
    for idx, (cat, q) in enumerate(specs):
        lvl, subj = course_keys[idx % len(course_keys)]
        rows.append({
            "question_id": f"OOS-{idx+1:03d}",
            "is_oos": True,
            "category": cat,
            "class_level": lvl,
            "subject": subj,
            "chapter_number": None,
            "chapter_title": None,
            "question": q,
            "expected_terms": [],
            "reference_answer": "OUT_OF_SCOPE",
        })
    return rows


def main() -> None:
    rng = random.Random(20261217)
    qb_path = NCERT_DIR / "ncert_questions_bank.json"
    qb_data: dict[str, list[dict[str, object]]] = {}
    if qb_path.is_file():
        qb_data = json.loads(qb_path.read_text(encoding="utf-8"))

    in_syllabus: list[dict[str, object]] = []
    unit_counts: dict[str, int] = {}

    for lvl in (8, 9, 10):
        for subj in ("science", "maths", "social", "english"):
            course = get_course(lvl, subj)
            kb = KnowledgeBase.from_lines([], lvl, subj, include_notes=True, include_syllabus=False)
            passages_by_ch: dict[int, list[str]] = defaultdict(list)
            for p in kb.passages:
                if p.source in {"textbook", "notes"} and p.chapter_number is not None:
                    passages_by_ch[p.chapter_number].append(p.text)

            for ch in course.chapters:
                ch_texts = passages_by_ch.get(ch.number, [])
                full_ch_text = " ".join(ch_texts)
                ch_token_set = set(tokenize(full_ch_text))

                # Collect candidate questions from textbook sentences, qbank, and chapter keywords
                candidates: list[tuple[str, str, list[str], str]] = []
                # Preserve order before shuffling within type tiers
                seen_sents: set[str] = set()
                for block in ch_texts:
                    for raw_sent in SENT_SPLIT.split(block):
                        s = _clean_sentence(raw_sent)
                        if s.lower() in seen_sents or not _is_good_fact_sentence(s):
                            continue
                        seen_sents.add(s.lower())
                        candidates.extend(
                            _make_question_variants_from_sentence(
                                s, lvl, subj, ch.number, ch.title, ch.keywords
                            )
                        )

                # Add clean computational/conceptual QBank items if present
                candidates.extend(_clean_qbank_questions(qb_data, f"{lvl}:{subj}", ch.number))

                # Shuffle mined candidates cleanly so we cover the whole chapter evenly
                rng.shuffle(candidates)

                # Append structured keyword prompts as supplement/coverage guarantee
                kw_fallbacks = _keyword_fallback_questions(
                    lvl, subj, ch.number, ch.title, ch.keywords, full_ch_text
                )
                candidates.extend(kw_fallbacks)

                # Filter & deduplicate to exact 100 unique questions per unit
                chosen: list[dict[str, object]] = []
                seen_q: set[str] = set()
                seen_refs: dict[str, int] = defaultdict(int)

                for q_txt, q_type, exp_terms, ref_ans in candidates:
                    norm_q = WS_RE.sub(" ", q_txt.strip().lower())
                    if norm_q in seen_q:
                        continue
                    # Limit reuse of exact same reference sentence to <=2 variants until needed
                    if seen_refs[ref_ans] >= 2 and len(chosen) < 85:
                        continue
                    # Verify expected terms genuinely appear in this unit's KB text (except numeric qbank)
                    verified_terms = [
                        t for t in exp_terms
                        if (any(tok in ch_token_set for tok in tokenize(t)) or any(c.isdigit() for c in t))
                    ]
                    if not verified_terms:
                        verified_terms = exp_terms[:2]
                    seen_q.add(norm_q)
                    seen_refs[ref_ans] += 1
                    chosen.append({
                        "question_id": f"C{lvl}-{subj[:3].upper()}-U{ch.number:02d}-Q{len(chosen)+1:03d}",
                        "is_oos": False,
                        "question_type": q_type,
                        "class_level": lvl,
                        "subject": subj,
                        "chapter_number": ch.number,
                        "chapter_title": ch.title,
                        "question": q_txt,
                        "expected_terms": verified_terms,
                        "reference_answer": ref_ans,
                    })
                    if len(chosen) == 100:
                        break

                # If rare sparse unit still < 100, expand additional passage-term synthesis
                if len(chosen) < 100:
                    extra_pool = _distinctive_terms(full_ch_text, limit=80)
                    short_title = ch.title.split("/")[0].strip()
                    for idx_i, term in enumerate(extra_pool):
                        for j in range(idx_i + 1, min(idx_i + 4, len(extra_pool))):
                            term2 = extra_pool[j]
                            q_txt = (
                                f"How are {term} and {term2} explained in NCERT Class {lvl} "
                                f"{SUBJECT_LABELS[subj]} ({short_title})?"
                            )
                            norm_q = q_txt.lower()
                            if norm_q in seen_q:
                                continue
                            seen_q.add(norm_q)
                            chosen.append({
                                "question_id": f"C{lvl}-{subj[:3].upper()}-U{ch.number:02d}-Q{len(chosen)+1:03d}",
                                "is_oos": False,
                                "question_type": "chapter_term_synthesis",
                                "class_level": lvl,
                                "subject": subj,
                                "chapter_number": ch.number,
                                "chapter_title": ch.title,
                                "question": q_txt,
                                "expected_terms": [term, term2],
                                "reference_answer": f"NCERT Class {lvl} {SUBJECT_LABELS[subj]} ({ch.title}) discusses {term} and {term2}.",
                            })
                            if len(chosen) == 100:
                                break
                        if len(chosen) == 100:
                            break

                assert len(chosen) == 100, f"Only generated {len(chosen)} for {lvl}:{subj} ch{ch.number}"
                unit_counts[f"{lvl}:{subj}:{ch.number}"] = len(chosen)
                in_syllabus.extend(chosen)

    oos_questions = build_out_of_syllabus_questions()
    assert len(oos_questions) == 100

    dataset = {
        "meta": {
            "total_units": len(unit_counts),
            "questions_per_unit": 100,
            "in_syllabus_count": len(in_syllabus),
            "out_of_syllabus_count": len(oos_questions),
            "total_questions": len(in_syllabus) + len(oos_questions),
        },
        "in_syllabus": in_syllabus,
        "out_of_syllabus": oos_questions,
    }
    OUT_PATH.write_text(json.dumps(dataset, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dataset["meta"], indent=2))
    print(f"Saved {OUT_PATH} ({OUT_PATH.stat().st_size / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
