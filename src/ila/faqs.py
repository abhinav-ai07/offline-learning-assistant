"""Contextual chapter-specific and general FAQs grounded in NCERT & teacher doubts."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ila.curriculum import Course, get_course
from ila.quiz import get_ncert_questions


_SUBJECT_GENERAL_FAQS: dict[str, list[dict[str, str]]] = {
    "science": [
        {
            "id": "gen-sci-numericals",
            "question": "How should I solve NCERT Science numericals for full exam marks?",
            "answer": (
                "Write given values in standard SI units (cm to m, minutes to seconds), state "
                "the exact formula first, apply Cartesian sign conventions cleanly for mirrors/lenses, "
                "and include proper units ($\\Omega$, V, A, W, D, J) in your final answer."
            ),
        },
        {
            "id": "gen-sci-equations",
            "question": "How do I balance chemical equations and show physical states accurately?",
            "answer": (
                "Balance metals first, then non-metals, polyatomic ions, and finally H and O atoms "
                "by changing only stoichiometric coefficients (never subscripts). Indicate states: "
                "$(s)$, $(l)$, $(g)$, or $(aq)$."
            ),
        },
        {
            "id": "gen-sci-diagrams",
            "question": "Which points earn full marks on Biology and Physics NCERT diagrams?",
            "answer": (
                "Draw neat pencil ray arrows (incident/reflected directions for optics) or clear flow "
                "arrows (blood/nerve pathway in biology), label every essential structure on one side, "
                "and briefly state its function."
            ),
        },
        {
            "id": "gen-sci-ask-ila",
            "question": "How does Ask ILA find answers when I select a specific chapter?",
            "answer": (
                "When a chapter is selected, ILA restricts retrieval to that chapter's NCERT textbook "
                "passages, uploaded teacher transcripts, and syllabus concepts so explanations never "
                "mix in unrelated chapters."
            ),
        },
    ],
    "maths": [
        {
            "id": "gen-math-steps",
            "question": "How should I structure CBSE Maths solutions step by step?",
            "answer": (
                "Begin by defining variables or listing given geometric/algebraic properties, write "
                "the theorem or identity used ($b^2 - 4ac$, BPT, $\\sin^2\\theta + \\cos^2\\theta = 1$), "
                "simplify cleanly step by step, and box the final value with units if applicable."
            ),
        },
        {
            "id": "gen-math-check",
            "question": "How can I quickly verify my answers in algebra and coordinate geometry?",
            "answer": (
                "Substitute your solved roots back into the original equation or polynomial, check "
                "sign/quadrant consistency on graphs, and confirm geometric angles sum to $180^\\circ$ "
                "or $360^\\circ$ as required."
            ),
        },
        {
            "id": "gen-math-word",
            "question": "How do I convert NCERT word problems into equations reliably?",
            "answer": (
                "Identify what the question asks you to find, assign one variable ($x$) or two ($x, y$), "
                "translate each sentence into an equation matching units (km/h vs m/s, rupees vs paise), "
                "and check whether negative/fractional roots fit the real scenario."
            ),
        },
        {
            "id": "gen-math-ask-ila",
            "question": "Can I ask ILA to solve new practice problems not directly in the lecture?",
            "answer": (
                "Yes — type the problem clearly and select the matching chapter. ILA retrieves the "
                "chapter's NCERT methods and formulas and walks through the solution step by step."
            ),
        },
    ],
}

_DEFAULT_GENERAL_FAQS: list[dict[str, str]] = [
    {
        "id": "gen-default-ask",
        "question": "How do I get the clearest explanation for a chapter?",
        "answer": (
            "Select your Subject and Chapter above, then either click one of the chapter FAQs "
            "or ask specifically for definitions, formulas, worked examples, or exam mistakes."
        ),
    },
    {
        "id": "gen-default-teacher",
        "question": "When should I use Ask Your Teacher vs Ask ILA?",
        "answer": (
            "Use Ask ILA for instant chapter explanations, NCERT practice, and step-by-step worked "
            "problems offline. Use Ask Your Teacher when you need feedback from your class faculty "
            "on an assignment or classroom doubt."
        ),
    },
    {
        "id": "gen-default-history",
        "question": "Are my Ask ILA doubt conversations saved?",
        "answer": (
            "Yes — every chat thread is saved locally with its subject and chapter context so you "
            "can reopen previous explanations or revise before exams anytime."
        ),
    },
]


def _chapter_faqs_from_bank(
    course: Course,
    chapter_number: int,
    limit: int = 4,
) -> list[dict[str, str]]:
    """Extract crisp chapter-specific conceptual/worked FAQs from the NCERT bank."""
    ch = course.chapter(chapter_number)
    if ch is None:
        return []

    questions = [
        q for q in get_ncert_questions(course.class_level, course.subject)
        if q.chapter_number == chapter_number and q.source == "ncert"
    ]
    # Prefer conceptual / non-cloze items and keep diverse difficulties (1 -> 2 -> 3)
    faqs: list[dict[str, str]] = []
    seen_q: set[str] = set()
    for target_diff in (1, 2, 3, 2, 1):
        for q in questions:
            if len(faqs) >= limit:
                return faqs
            if q.difficulty != target_diff or q.id in seen_q:
                continue
            if "______" in q.prompt or "Complete the NCERT statement" in q.prompt:
                continue
            seen_q.add(q.id)
            answer_text = f"**Answer:** {q.answer}"
            if q.explanation:
                answer_text = f"{answer_text}\n\n{q.explanation}"
            faqs.append(
                {
                    "id": f"ch-{course.class_level}-{course.subject}-{chapter_number}-{q.id}",
                    "question": q.prompt,
                    "answer": answer_text,
                    "chapter_number": str(chapter_number),
                    "chapter": ch.title,
                    "source": "NCERT Chapter FAQ",
                }
            )
            break

    # Fallback overview FAQ constructed purely from curriculum chapter metadata
    if not faqs:
        terms = ", ".join(ch.keywords[:8])
        faqs.append(
            {
                "id": f"ch-overview-{course.class_level}-{course.subject}-{chapter_number}",
                "question": f"What are the core topics covered in Chapter {chapter_number}: {ch.title}?",
                "answer": (
                    f"Chapter {chapter_number} (**{ch.title}**) in {course.label} focuses on: "
                    f"{terms or ch.title}. Ask ILA below for a simple breakdown or worked examples."
                ),
                "chapter_number": str(chapter_number),
                "chapter": ch.title,
                "source": "NCERT Syllabus",
            }
        )
    return faqs


def get_contextual_faqs(
    *,
    class_level: int,
    subject: str,
    chapter_number: int | None = None,
    published_faqs: Sequence[dict[str, Any]] = (),
) -> dict[str, Any]:
    """Return ``chapter_faqs`` for the selected chapter alongside ``general_faqs``."""
    norm_subj = subject.strip().lower()
    course = get_course(class_level, norm_subj)
    chapter_obj = course.chapter(chapter_number) if (course and chapter_number is not None) else None

    subject_published = [
        f for f in published_faqs
        if str(f.get("subject", "")).strip().lower() == norm_subj
    ]

    chapter_faqs: list[dict[str, Any]] = []
    general_faqs: list[dict[str, Any]] = []

    if chapter_number is not None:
        ch_title_low = chapter_obj.title.lower() if chapter_obj else ""
        for pub in subject_published:
            pub_ch = str(pub.get("chapter", "")).strip().lower()
            pub_ch_num = pub.get("chapter_number")
            matches_num = pub_ch_num is not None and int(pub_ch_num) == chapter_number
            matches_title = ch_title_low and (ch_title_low in pub_ch or pub_ch in ch_title_low)
            item = {
                "id": f"pub-{pub['doubt_id']}",
                "question": pub["question"],
                "answer": pub["answer"],
                "chapter": pub.get("chapter", ""),
                "teacher_name": pub.get("teacher_name", "Teacher"),
                "published_at": pub.get("published_at", ""),
                "source": "Teacher Published FAQ",
            }
            if matches_num or matches_title:
                chapter_faqs.append(item)
            else:
                general_faqs.append(item)

        if course is not None:
            chapter_faqs.extend(_chapter_faqs_from_bank(course, chapter_number, limit=4))
    else:
        for pub in subject_published:
            general_faqs.append(
                {
                    "id": f"pub-{pub['doubt_id']}",
                    "question": pub["question"],
                    "answer": pub["answer"],
                    "chapter": pub.get("chapter", ""),
                    "teacher_name": pub.get("teacher_name", "Teacher"),
                    "published_at": pub.get("published_at", ""),
                    "source": "Teacher Published FAQ",
                }
            )

    subject_general = _SUBJECT_GENERAL_FAQS.get(norm_subj, [])
    for item in [*subject_general, *_DEFAULT_GENERAL_FAQS]:
        general_faqs.append({**item, "source": "General Study FAQ"})

    return {
        "class_level": class_level,
        "subject": norm_subj,
        "chapter_number": chapter_number,
        "chapter_title": chapter_obj.title if chapter_obj else None,
        "chapter_faqs": chapter_faqs,
        "general_faqs": general_faqs[:6],
    }
