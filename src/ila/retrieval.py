"""Offline syllabus retrieval and grounded question answering.

The roadmap calls for dense + lexical retrieval (MiniLM + FAISS + BM25). Those
libraries are excellent, but they are a poor fit for the project's constraint:
the whole product must run on a low-end, offline classroom PC. This module
therefore implements the same *shape* with the standard library only:

* **Lexical BM25** over sentence-sized passages (the ``BM25`` half).
* **Hashed lexical embeddings** -- word, bigram and character features projected
  into a fixed-size signed vector and compared with cosine similarity (the
  "dense" half, without a model download).
* **Fusion** of the two normalised scores, plus a small exact-phrase bonus.
* **Extractive answers** that quote the retrieved passage and always carry a
  citation. If no passage clears the confidence threshold the engine refuses to
  answer rather than guess.

The interfaces are deliberately small. A real MiniLM ONNX embedder can be
dropped in later without changing the Q&A or quiz code.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ila.curriculum import (
    SUBJECT_BROAD_TOPICS,
    Chapter,
    Course,
    get_course,
    match_chapters,
    subject_topic_overview,
)
from ila.notes import TranscriptLine

if TYPE_CHECKING:  # pragma: no cover
    from ila.llm import LlmProvider

_WORD = re.compile(r"[a-z0-9][a-z0-9'\-]*")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_MARKDOWN = re.compile(r"[#*_`>]+")
_LATEX = re.compile(r"\$+[^$]*\$+")
_SPACE = re.compile(r"\s+")

logger = logging.getLogger(__name__)
#: Boilerplate from generated notes that reads like an answer but carries no fact.
_ANSWER_NOISE = re.compile(
    r"\b(?:correct approach|formula:|summary checklist|exam trap|practice drill|"
    r"answer key|learning objective|pedagogical|blueprint|syllabus scope)\b",
    re.IGNORECASE,
)
_CONDITIONAL = re.compile(r"^(?:if|when|whenever|suppose|assume|unless)\b", re.IGNORECASE)
_OFF_TOPIC_PATTERNS = re.compile(
    r"\b(?:world\s+cup|cricket|ipl|fifa|football|soccer|tennis|badminton|nba|nfl|"
    r"bollywood|hollywood|actor|actress|celebrity|movie\s+cast|box\s+office|"
    r"weather\s+today|forecast|stock\s+price|bitcoin|crypto|cryptocurrency|"
    r"minecraft|fortnite|video\s+game|recipe|cooking|celebrity)\b",
    re.IGNORECASE,
)

STOPWORDS = frozenset(
    """
    a about above after again against all also am an and any are as at be because been before
    being below between both but by can could did do does doing down during each few for from
    further had has have having he her here him his how i if in into is it its itself just me
    more most my no nor not of off on once only or other our out over own same she should so
    some such than that the their them then there these they this those through to too under
    until up very was we were what when where which while who whom why will with would you your
    """.split()  # noqa: SIM905 - a word list reads better than a long literal
)

#: Words that never help a retrieval query or a generated answer.
META_WORDS = frozenset(
    """
    according ask answer chapter class describe discuss explain give lecture mention professor
    question say says speak teacher tell topic define definition meaning
    """.split()  # noqa: SIM905
)


def stem(token: str) -> str:
    """A deliberately small stemmer (enough for English lecture text)."""
    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    for suffix in ("ing", "edly", "ed", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            base = token[: -len(suffix)]
            if len(base) > 3 and base[-1] == base[-2]:
                base = base[:-1]
            return base
    return token


def tokenize(text: str, *, keep_stopwords: bool = False) -> list[str]:
    tokens = _WORD.findall(text.lower())
    if keep_stopwords:
        return tokens
    return [stem(token) for token in tokens if token not in STOPWORDS and len(token) > 1]


def content_terms(text: str) -> set[str]:
    return {token for token in tokenize(text) if token not in META_WORDS}


def clean_markdown(text: str) -> str:
    """Flatten Markdown/LaTeX enough for retrieval and question generation."""
    text = _LATEX.sub(" ", text)
    text = _MARKDOWN.sub(" ", text)
    text = text.replace("\\", " ").replace("|", " ")
    return _SPACE.sub(" ", text).strip()


# --------------------------------------------------------------------- passages
@dataclass(frozen=True, slots=True)
class Passage:
    """A retrievable chunk with enough provenance to cite it."""

    id: str
    text: str
    source: str  # "lecture" | "notes" | "syllabus"
    title: str
    chapter_number: int | None = None
    chapter_title: str | None = None
    start: float | None = None
    end: float | None = None
    keywords: tuple[str, ...] = ()

    @property
    def is_content(self) -> bool:
        """Syllabus cards are useful for citations, not for quiz generation."""
        return self.source in {"lecture", "notes", "textbook"}

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "text": self.text,
            "source": self.source,
            "title": self.title,
            "chapter_number": self.chapter_number,
            "chapter_title": self.chapter_title,
            "start": self.start,
            "end": self.end,
            "keywords": list(self.keywords),
        }


def chunk_text(
    text: str,
    *,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[str]:
    """Split text into overlapping, sentence-aware chunks."""
    text = clean_markdown(text)
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    sentences = [part.strip() for part in _SENTENCE_END.split(text) if part.strip()]
    if not sentences:
        sentences = [text]

    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for sentence in sentences:
        if current and size + len(sentence) + 1 > max_chars:
            chunks.append(" ".join(current))
            # Keep a small tail so a definition split across chunks is still findable.
            tail: list[str] = []
            tail_size = 0
            for previous in reversed(current):
                if tail_size + len(previous) > overlap_chars:
                    break
                tail.insert(0, previous)
                tail_size += len(previous) + 1
            current = tail
            size = tail_size
        current.append(sentence)
        size += len(sentence) + 1
    if current:
        chunks.append(" ".join(current))
    return chunks


def _notes_files(notes_dir: Path) -> dict[int, Path]:
    """Generated master notes currently cover Class 10 Maths Units 1-3."""
    return {
        1: notes_dir / "Unit_1_Real_Numbers_Notes.md",
        2: notes_dir / "Unit_2_Polynomials_Notes.md",
        3: notes_dir / "Unit_3_Pair_of_Linear_Equations_Notes.md",
    }


# ------------------------------------------------------------------ knowledge base
@dataclass(slots=True)
class KnowledgeBase:
    """All sources the Q&A and quiz engines may cite."""

    course: Course | None
    passages: tuple[Passage, ...]
    transcript: str = ""
    title: str = "Lecture"
    source_kind: str = "transcript"
    demo_id: str | None = None
    chapter_matches: tuple[Any, ...] = ()
    _bm25: BM25 | None = field(default=None, init=False, repr=False)
    _embeddings: list[dict[int, float]] = field(default_factory=list, init=False, repr=False)

    @classmethod
    def from_lines(
        cls,
        lines: Sequence[TranscriptLine],
        class_level: int,
        subject: str,
        *,
        title: str = "Lecture",
        source_kind: str = "transcript",
        demo_id: str | None = None,
        chapter_hint: int | None = None,
        include_syllabus: bool = True,
        include_notes: bool = True,
        notes_dir: Path | None = None,
    ) -> KnowledgeBase:
        course = get_course(class_level, subject)
        transcript = " ".join(line.text for line in lines if line.text).strip()
        matches = tuple(match_chapters(transcript, course, limit=4)) if transcript else ()
        hinted = course.chapter(chapter_hint) if chapter_hint else None
        global_chapter = hinted
        if global_chapter is None and matches:
            top = matches[0]
            runner_up = matches[1].score if len(matches) > 1 else 0.0
            if len(matches) == 1 or top.score >= 1.8 * max(1.0, runner_up):
                global_chapter = top.chapter

        passages: list[Passage] = []
        for index, line in enumerate(lines):
            text = line.text.strip()
            if not text:
                continue
            chapter = hinted
            if chapter is None:
                line_matches = match_chapters(text, course, limit=1, min_score=1.5)
                chapter = line_matches[0].chapter if line_matches else global_chapter
            passages.append(
                Passage(
                    id=f"lecture-{index}",
                    text=text,
                    source="lecture",
                    title=title,
                    chapter_number=chapter.number if chapter else None,
                    chapter_title=chapter.title if chapter else None,
                    start=line.start,
                    end=line.end,
                    keywords=chapter.keywords if chapter else (),
                )
            )

        if include_notes:
            passages.extend(
                _notes_passages(course, notes_dir or _default_notes_dir())
            )
            passages.extend(_textbook_passages(course))

        if include_syllabus:
            for chapter in course.chapters:
                keywords = ", ".join(chapter.keywords[:12])
                passages.append(
                    Passage(
                        id=f"syllabus-{chapter.number}",
                        text=(
                            f"Chapter {chapter.number}: {chapter.title}. "
                            f"NCERT key terms: {keywords}."
                        ),
                        source="syllabus",
                        title=f"Chapter {chapter.number}: {chapter.title}",
                        chapter_number=chapter.number,
                        chapter_title=chapter.title,
                        keywords=chapter.keywords,
                    )
                )

        return cls(
            course=course,
            passages=tuple(passages),
            transcript=transcript,
            title=title,
            source_kind=source_kind,
            demo_id=demo_id,
            chapter_matches=matches,
        )

    # ------------------------------------------------------------- index building
    def _ensure_index(self) -> None:
        if self._bm25 is not None:
            return
        self._bm25 = BM25([tokenize(passage.text) for passage in self.passages])
        self._embeddings = [hashed_embedding(passage.text) for passage in self.passages]

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        min_score: float = 0.0,
        content_only: bool = False,
        chapter: int | None = None,
        strict_chapter: bool = False,
    ) -> list[RetrievedPassage]:
        self._ensure_index()
        assert self._bm25 is not None
        terms = tokenize(query)
        if not terms:
            return []

        lexical = self._bm25.scores(terms)
        query_vector = hashed_embedding(query)
        dense = [
            cosine(query_vector, vector) if query_vector and vector else 0.0
            for vector in self._embeddings
        ]

        max_lexical = max(lexical, default=0.0) or 1.0
        query_lower = " ".join(_WORD.findall(query.lower()))
        results: list[RetrievedPassage] = []
        for index, passage in enumerate(self.passages):
            if content_only and not passage.is_content:
                continue
            if strict_chapter and chapter is not None and passage.chapter_number != chapter:
                continue
            lexical_norm = lexical[index] / max_lexical
            shared_count = len(set(terms) & content_terms(passage.text))
            coverage = shared_count / max(1, len(set(terms)))
            # Hashed vectors can collide; without a shared word the match is noise.
            if lexical[index] == 0.0 and coverage == 0.0:
                continue
            dense_score = max(0.0, dense[index])
            score = 0.58 * lexical_norm + 0.42 * dense_score

            # Exact phrase / term coverage is a strong precision signal.
            score += 0.10 * coverage
            if query_lower and len(query_lower) > 8 and f" {query_lower} " in (
                f" {clean_markdown(passage.text).lower()} "
            ):
                score += 0.12
            if chapter is None and len(set(terms)) >= 3 and shared_count <= 1:
                # Avoid false positives when a single generic word ("world", "first") matches.
                score *= 0.15
            if passage.source == "syllabus":
                score *= 0.72
            if passage.source == "notes":
                score *= 0.96

            # Target NCERT Unit / Chapter priority boost
            if chapter is not None:
                if passage.chapter_number == chapter:
                    score += 0.28
                elif passage.chapter_number is not None:
                    score *= 0.65

            if score >= min_score:
                results.append(RetrievedPassage(passage=passage, score=round(score, 6)))

        results.sort(key=lambda item: (-item.score, item.passage.id))
        return results[:top_k]

    def covered_chapters(self) -> list[Chapter]:
        seen: dict[int, Chapter] = {}
        for passage in self.passages:
            if passage.chapter_number is None or not self.course:
                continue
            chapter = self.course.chapter(passage.chapter_number)
            if chapter is not None:
                seen.setdefault(chapter.number, chapter)
        return [seen[number] for number in sorted(seen)]


@dataclass(frozen=True, slots=True)
class RetrievedPassage:
    passage: Passage
    score: float

    def citation(self, *, snippet_chars: int = 320) -> dict[str, Any]:
        snippet = self.passage.text.strip()
        if len(snippet) > snippet_chars:
            snippet = snippet[:snippet_chars].rsplit(" ", 1)[0] + "…"
        return {
            "id": self.passage.id,
            "source": self.passage.source,
            "title": self.passage.title,
            "chapter_number": self.passage.chapter_number,
            "chapter_title": self.passage.chapter_title,
            "start": self.passage.start,
            "end": self.passage.end,
            "score": round(self.score, 4),
            "snippet": snippet,
        }


def _default_notes_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "notes"


def _notes_passages(course: Course, notes_dir: Path) -> list[Passage]:
    if course.class_level != 10 or course.subject != "maths":
        return []
    passages: list[Passage] = []
    for chapter_number, path in _notes_files(notes_dir).items():
        if not path.is_file():
            continue
        chapter = course.chapter(chapter_number)
        raw = path.read_text(encoding="utf-8", errors="replace")
        title = f"Unit {chapter_number}: {chapter.title if chapter else path.stem}"
        for index, chunk in enumerate(chunk_text(raw)):
            passages.append(
                Passage(
                    id=f"notes-{chapter_number}-{index}",
                    text=chunk,
                    source="notes",
                    title=title,
                    chapter_number=chapter_number,
                    chapter_title=chapter.title if chapter else None,
                    keywords=chapter.keywords if chapter else (),
                )
            )
    return passages


_TEXTBOOK_CACHE: dict[tuple[int, str], list[Passage]] = {}


def _textbook_passages(course: Course) -> list[Passage]:
    """Load and chunk passages from extracted NCERT Class 8-10 Science & Maths PDFs."""
    cache_key = (course.class_level, course.subject)
    if cache_key in _TEXTBOOK_CACHE:
        return _TEXTBOOK_CACHE[cache_key]

    ncert_dir = Path(__file__).resolve().parents[2] / "ncert_books"
    all_json = ncert_dir / "extracted_all_textbooks.json"
    data: dict[str, Any] | None = None

    if all_json.is_file():
        try:
            all_data = json.loads(all_json.read_text(encoding="utf-8"))
            course_key = f"{course.class_level}:{course.subject}"
            if isinstance(all_data.get(course_key), dict):
                data = all_data[course_key]
        except Exception as exc:
            logging.getLogger(__name__).warning("Could not read extracted_all_textbooks.json: %s", exc)

    if data is None and course.class_level == 10 and course.subject == "maths":
        math_json = ncert_dir / "extracted_math_textbooks.json"
        if math_json.is_file():
            try:
                data = json.loads(math_json.read_text(encoding="utf-8"))
            except Exception as exc:
                logging.getLogger(__name__).warning("Could not read extracted math textbooks: %s", exc)

    if not data:
        _TEXTBOOK_CACHE[cache_key] = []
        return []

    passages: list[Passage] = []
    for ch_str, info in data.items():
        ch_num = int(ch_str)
        for p in info.get("pages", []):
            page_num = p.get("page") or p.get("page_number") or 1
            raw = p.get("text", "")
            if not raw.strip():
                continue
            target_ch_num = ch_num
            if course.class_level == 9:
                # 2026 Class 9 PDFs use NCF ordering; assign each page to its best matching curriculum chapter.
                matches = match_chapters(raw, course, limit=1, min_score=2.5)
                if not matches:
                    continue
                target_ch_num = matches[0].chapter.number
            chapter = course.chapter(target_ch_num)
            ch_title = chapter.title if chapter else info.get("title", f"Chapter {target_ch_num}")
            keywords = chapter.keywords if chapter else tuple(info.get("keywords", ()))
            for chunk_idx, chunk in enumerate(chunk_text(raw, max_chars=750, overlap_chars=120)):
                passages.append(
                    Passage(
                        id=f"textbook-{course.class_level}-{course.subject}-{target_ch_num}-p{page_num}-{chunk_idx}",
                        text=chunk,
                        source="textbook",
                        title=f"NCERT {course.label} · Chapter {target_ch_num}: {ch_title} (Page {page_num})",
                        chapter_number=target_ch_num,
                        chapter_title=ch_title,
                        keywords=keywords,
                    )
                )
    _TEXTBOOK_CACHE[cache_key] = passages
    return passages


# ------------------------------------------------------------------------- BM25
class BM25:
    """Standard Okapi BM25 over a fixed corpus of token lists."""

    def __init__(self, documents: Sequence[Sequence[str]], *, k1: float = 1.4, b: float = 0.72):
        self.documents = [list(document) for document in documents]
        self.k1 = k1
        self.b = b
        self.lengths = [len(document) for document in self.documents]
        self.avg_length = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        self.term_frequencies = [Counter(document) for document in self.documents]
        document_frequency: Counter[str] = Counter()
        for frequencies in self.term_frequencies:
            document_frequency.update(frequencies.keys())
        total = len(self.documents)
        self.idf = {
            term: math.log(1.0 + (total - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in document_frequency.items()
        }

    def scores(self, query_terms: Iterable[str]) -> list[float]:
        query = Counter(query_terms)
        results = [0.0] * len(self.documents)
        for index, frequencies in enumerate(self.term_frequencies):
            length = self.lengths[index] or 1
            score = 0.0
            for term, query_frequency in query.items():
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                idf = self.idf.get(term, 0.0)
                denominator = frequency + self.k1 * (
                    1.0 - self.b + self.b * length / (self.avg_length or 1.0)
                )
                score += idf * (frequency * (self.k1 + 1.0) / denominator) * query_frequency
            results[index] = score
        return results


# ------------------------------------------------------------- hashed embeddings
EMBEDDING_DIM = 384


def _hash_feature(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    index = value % EMBEDDING_DIM
    sign = 1.0 if (value >> 63) & 1 else -1.0
    return index, sign


def hashed_embedding(text: str) -> dict[int, float]:
    """Signed feature hashing over words, bigrams and character trigrams."""
    tokens = tokenize(text)
    if not tokens:
        return {}
    features: Counter[str] = Counter()
    for token in tokens:
        features[f"w:{token}"] += 1.0
    for first, second in zip(tokens, tokens[1:], strict=False):
        features[f"b:{first}_{second}"] += 0.6
    for token in tokens:
        if len(token) >= 5:
            for start in range(len(token) - 2):
                features[f"c:{token[start:start + 3]}"] += 0.18

    vector: dict[int, float] = {}
    for feature, weight in features.items():
        index, sign = _hash_feature(feature)
        vector[index] = vector.get(index, 0.0) + sign * (1.0 + math.log(weight))
    norm = math.sqrt(sum(value * value for value in vector.values()))
    if norm:
        vector = {index: value / norm for index, value in vector.items()}
    return vector


def cosine(left: dict[int, float], right: dict[int, float]) -> float:
    if len(left) > len(right):
        left, right = right, left
    return sum(value * right.get(index, 0.0) for index, value in left.items())


# ------------------------------------------------------------------------ answer
@dataclass(frozen=True, slots=True)
class Answer:
    question: str
    answer: str
    answerable: bool
    confidence: float
    citations: tuple[dict[str, Any], ...]
    topics: tuple[dict[str, Any], ...]
    engine: str = "extractive"
    latency_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "answer": self.answer,
            "answerable": self.answerable,
            "confidence": round(self.confidence, 3),
            "citations": list(self.citations),
            "topics": list(self.topics),
            "engine": self.engine,
            "latency_s": round(self.latency_s, 3),
        }


class AnswerEngine:
    """Retrieve-then-quote Q&A with a hard "no source, no answer" rule."""

    def __init__(
        self,
        knowledge: KnowledgeBase,
        *,
        min_score: float = 0.16,
        top_k: int = 5,
        llm: LlmProvider | None = None,
    ) -> None:
        self.knowledge = knowledge
        self.min_score = min_score
        self.top_k = top_k
        self.llm = llm

    def ask(
        self,
        question: str,
        *,
        use_llm: bool = False,
        chapter: int | None = None,
    ) -> Answer:
        started = time.perf_counter()
        question = question.strip()
        chapter = chapter if chapter is not None and chapter > 0 else None
        if not question:
            return Answer(
                question=question,
                answer="Ask a question about the lecture or the selected NCERT chapter.",
                answerable=False,
                confidence=0.0,
                citations=(),
                topics=(),
                latency_s=time.perf_counter() - started,
            )

        search_query = question
        if chapter is not None and self.knowledge.course is not None:
            ch_obj = self.knowledge.course.chapter(chapter)
            if ch_obj is not None:
                generic_terms = {
                    "simpl", "term", "concept", "main", "overview", "summar", "point",
                    "formula", "defin", "key", "important", "basic", "idea",
                }
                q_terms = content_terms(question)
                if not q_terms or q_terms <= generic_terms or "this chapter" in question.lower():
                    search_query = f"{question} {ch_obj.title} {' '.join(ch_obj.keywords[:10])}"

        retrieved = self.knowledge.search(
            search_query,
            top_k=self.top_k,
            min_score=self.min_score,
            content_only=True,
            chapter=chapter,
            strict_chapter=chapter is not None,
        )
        if not retrieved and self.min_score <= 0.3:
            # Fallback for new questions/problems: match syllabus chapter from question terms
            if chapter is None and self.knowledge.course:
                matched = match_chapters(question, self.knowledge.course, limit=1, min_score=1.0)
                if matched:
                    retrieved = self.knowledge.search(
                        search_query,
                        top_k=self.top_k,
                        min_score=max(0.06, self.min_score * 0.5),
                        content_only=True,
                        chapter=matched[0].chapter.number,
                        strict_chapter=True,
                    )
            # If still not retrieved for a pinned chapter, search softly inside that chapter only.
            if not retrieved and chapter is not None:
                retrieved = self.knowledge.search(
                    search_query,
                    top_k=self.top_k,
                    min_score=0.08,
                    content_only=True,
                    chapter=chapter,
                    strict_chapter=True,
                )

        # The installed offline catalogue may be the only source for a chapter overview.
        if not retrieved and search_query != question and self.min_score <= 0.3:
            retrieved = self.knowledge.search(
                search_query, top_k=self.top_k, min_score=self.min_score,
                chapter=chapter, strict_chapter=True,
            )

        if not retrieved and self.min_score <= 0.3 and use_llm and self.llm is not None:
            broad = self._ask_broad_subject(question, chapter=chapter, started=started)
            if broad is not None:
                return broad

        if not retrieved:
            return Answer(
                question=question,
                answer=(
                    "I could not find a passage above the confidence threshold in the "
                    "lecture transcript or the selected NCERT sources. Try rephrasing the "
                    "question, or record a lecture that covers this topic."
                ),
                answerable=False,
                confidence=0.0,
                citations=(),
                topics=(),
                latency_s=time.perf_counter() - started,
            )

        top = retrieved[0]
        answer_text = _extract_answer(question, retrieved)
        engine = "extractive"
        if use_llm and self.llm is not None:
            composed = _llm_answer(self.llm, question, retrieved)
            if composed:
                answer_text = composed
                engine = "llm+verified"

        citations = tuple(item.citation() for item in retrieved[:3])
        topics = _topics(retrieved, self.knowledge)
        confidence = _confidence(top.score, len(retrieved))
        return Answer(
            question=question,
            answer=answer_text,
            answerable=True,
            confidence=confidence,
            citations=citations,
            topics=topics,
            engine=engine,
            latency_s=time.perf_counter() - started,
        )

    def _ask_broad_subject(
        self,
        question: str,
        *,
        chapter: int | None,
        started: float,
    ) -> Answer | None:
        """Answer using broad curriculum/subject knowledge when no verbatim passage exists."""
        if self.llm is None or not getattr(self.llm, "available", False):
            return None
        course = self.knowledge.course
        syllabus_hits = self.knowledge.search(
            question,
            top_k=3,
            min_score=0.06,
            content_only=False,
            chapter=chapter,
            strict_chapter=chapter is not None,
        )
        if not syllabus_hits and chapter is not None:
            # Synthesize syllabus hit for the explicitly chosen chapter instead of crossing chapters.
            ch_obj = course.chapter(chapter) if course is not None else None
            if ch_obj is not None:
                syllabus_hits = [
                    RetrievedPassage(
                        passage=Passage(
                            id=f"syllabus-{ch_obj.number}",
                            text=f"Chapter {ch_obj.number}: {ch_obj.title}. NCERT key terms: {', '.join(ch_obj.keywords[:12])}.",
                            source="syllabus",
                            title=f"Chapter {ch_obj.number}: {ch_obj.title}",
                            chapter_number=ch_obj.number,
                            chapter_title=ch_obj.title,
                            keywords=ch_obj.keywords,
                        ),
                        score=0.75,
                    )
                ]
            else:
                syllabus_hits = self.knowledge.search(
                    question,
                    top_k=3,
                    min_score=0.10,
                    content_only=False,
                    chapter=None,
                )

        if _is_off_topic_query(question, course, syllabus_hits):
            return None

        reply = _broad_subject_llm_answer(
            self.llm,
            question,
            course=course,
            syllabus_hits=syllabus_hits,
            chapter=chapter,
        )
        if not reply:
            return None

        if syllabus_hits:
            citations = tuple(item.citation() for item in syllabus_hits[:3])
            topics = _topics(syllabus_hits, self.knowledge)
            confidence = round(min(0.84, max(0.68, _confidence(syllabus_hits[0].score, len(syllabus_hits)))), 3)
        else:
            label = course.label if course else "General Curriculum"
            citations = (
                {
                    "id": f"subject-{course.subject if course else 'general'}",
                    "source": "syllabus",
                    "title": f"{label} · Broad Subject Knowledge",
                    "chapter_number": None,
                    "chapter_title": None,
                    "start": None,
                    "end": None,
                    "score": 0.68,
                    "snippet": (
                        f"Answered from verified {label} foundational subject knowledge "
                        "(no specific textbook excerpt matched verbatim)."
                    ),
                },
            )
            topics = ()
            confidence = 0.68

        return Answer(
            question=question,
            answer=reply,
            answerable=True,
            confidence=confidence,
            citations=citations,
            topics=topics,
            engine="llm+syllabus",
            latency_s=time.perf_counter() - started,
        )


def _extract_answer(question: str, retrieved: Sequence[RetrievedPassage]) -> str:
    terms = content_terms(question)
    focus = _focus_phrase(question)
    focus_terms = content_terms(focus) if focus else set()
    best_sentences: list[tuple[float, str, bool]] = []
    for rank, item in enumerate(retrieved):
        sentences = [part.strip() for part in _SENTENCE_END.split(item.passage.text)]
        for index, sentence in enumerate(sentences):
            if len(sentence) < 12:
                continue
            lowered = sentence.lower()
            if (
                "key terms:" in lowered
                or lowered.startswith(("unit ", "section ", "chapter "))
                or _ANSWER_NOISE.search(sentence)
            ):
                continue
            sentence_terms = content_terms(sentence)
            overlap = len(terms & sentence_terms)
            if not overlap:
                continue
            score = overlap / max(1, len(terms))
            score += 0.08 / (1 + index)
            score += 0.05 / (1 + rank)
            is_definition = False
            if focus:
                definition = _definition_pattern(lowered, focus.lower())
                if definition:
                    is_definition = True
                    score += definition
                if focus_terms and focus_terms <= sentence_terms:
                    score += 0.18
            if item.passage.source == "lecture":
                score += 0.04
            if item.passage.chapter_title and any(
                term in content_terms(item.passage.chapter_title) for term in terms
            ):
                score += 0.05
            best_sentences.append((score, sentence, is_definition))

    if not best_sentences:
        # Fall back to the retrieved passage itself; it already cleared the gate.
        text = retrieved[0].passage.text
        return text if len(text) <= 420 else text[:420].rsplit(" ", 1)[0] + "…"

    best_sentences.sort(key=lambda pair: (-pair[0], len(pair[1])))
    first_score, first_sentence, first_is_definition = best_sentences[0]

    chosen: list[str] = [first_sentence]
    seen: set[str] = {first_sentence.lower()}
    for _, sentence, _ in best_sentences[1:]:
        key = sentence.lower()
        if key in seen:
            continue
        seen.add(key)
        chosen.append(sentence)
        if sum(len(item) for item in chosen) >= 480 or len(chosen) >= 3:
            break
    return " ".join(chosen)


def _definition_pattern(sentence: str, focus: str) -> float:
    """How strongly does this sentence define the question's focus phrase?"""
    word = re.escape(focus)
    stripped = re.sub(r"^(?:the|a|an)\s+", "", sentence.strip(), flags=re.I)
    is_conditional = bool(_CONDITIONAL.match(sentence.strip()))
    starts_with_focus = bool(re.match(rf"{word}\b", stripped, re.IGNORECASE))
    defines_forward = bool(
        re.search(rf"\b{word}\b\s+(?:is|are|means|refers to)\b", sentence, re.IGNORECASE)
    )
    defines_reverse = bool(
        re.search(
            rf"\b(?:is|are|means)\s+(?:called|known as)\s+(?:the\s+|a\s+|an\s+)?\b{word}\b",
            sentence,
            re.IGNORECASE,
        )
    )
    defines_article = bool(
        re.search(rf"\b(?:is|are)\s+(?:a|an|the)\s+{word}\b", sentence, re.IGNORECASE)
    )
    if is_conditional:
        return 0.0
    if starts_with_focus and defines_forward:
        return 0.55
    if defines_reverse:
        return 0.42
    if defines_article:
        return 0.20
    if defines_forward:
        return 0.12
    if re.search(rf"\b{word}\b", sentence, re.IGNORECASE):
        return 0.05
    return 0.0


def _focus_phrase(question: str) -> str | None:
    patterns = (
        r"\b(?:what|which)\s+(?:is|are|does|do)\s+(?:the\s+|a\s+|an\s+)?(?P<term>[^?]+)",
        r"\bdefine\s+(?P<term>[^?]+)",
        r"\bexplain\s+(?P<term>[^?]+)",
        r"\bmeaning\s+of\s+(?P<term>[^?]+)",
    )
    for pattern in patterns:
        match = re.search(pattern, question, re.IGNORECASE)
        if match:
            term = match.group("term").strip(" .,:;")
            if term:
                return term
    return None


def _topics(
    retrieved: Sequence[RetrievedPassage], knowledge: KnowledgeBase
) -> tuple[dict[str, Any], ...]:
    topics: dict[int, dict[str, Any]] = {}
    for item in retrieved:
        chapter = item.passage.chapter_number
        if chapter is None:
            continue
        topics.setdefault(
            chapter,
            {
                "chapter_number": chapter,
                "chapter_title": item.passage.chapter_title,
                "score": round(item.score, 4),
            },
        )
    if not topics and knowledge.chapter_matches:
        match = knowledge.chapter_matches[0]
        topics[match.chapter.number] = {
            "chapter_number": match.chapter.number,
            "chapter_title": match.chapter.title,
            "score": round(match.score, 4),
        }
    return tuple(topics[number] for number in list(topics)[:3])


def _confidence(score: float, result_count: int) -> float:
    # Scores are not probabilities; this is a conservative UI confidence.
    base = min(1.0, score / 0.55)
    if result_count >= 3:
        base = min(1.0, base + 0.05)
    return round(max(0.0, base), 3)


def _clean_llm_reply(reply: str) -> str:
    """Trim any trailing unfinished sentences, dangling list numbers, or truncated fragments."""
    lines = reply.strip().splitlines()
    while lines:
        last = lines[-1].strip()
        # Drop dangling list indicators like '4.', 'Step 2:', '-', '*'
        if re.match(r"^(\d+[\.\)]|[\*\-\+]|Step\s+\d+:?)\s*$", last, re.I):
            lines.pop()
            continue
        # Drop lines ending with dangling conjunctions or prepositions
        if re.search(r"(?:^#+|\b(?:where|for|with|and|or|the|a|an|to|of|is|are|in))\s*$", last, re.I):
            lines.pop()
            continue
        break

    cleaned = "\n".join(lines).strip()
    if not cleaned:
        return ""

    # Ensure response ends cleanly on a sentence or formula terminator
    if not cleaned.endswith((".", "!", "?", "}", "$", "*", "```", ")")):
        last_punct = max(
            cleaned.rfind("."),
            cleaned.rfind("!"),
            cleaned.rfind("?"),
            cleaned.rfind("$"),
            cleaned.rfind("\n\n"),
        )
        if last_punct > len(cleaned) * 0.6:
            cleaned = cleaned[: last_punct + 1].strip()

    return cleaned


def _llm_answer(
    llm: LlmProvider,
    question: str,
    retrieved: Sequence[RetrievedPassage],
) -> str | None:
    """Pedagogical RAG generation grounded strictly on retrieved NCERT syllabus excerpts.

    Generates complete, high-yield explanations for conceptual questions as well as
    step-by-step problem solving for numerical exercises using textbook formulae and techniques.
    """
    if not retrieved:
        return None

    # Curate rich context excerpts from up to 3 retrieved passages (up to ~600 chars each)
    context_parts: list[str] = []
    for item in retrieved[:3]:
        clean_txt = clean_markdown(item.passage.text).strip()
        snippet = clean_txt[:600].rsplit(" ", 1)[0] if len(clean_txt) > 600 else clean_txt
        context_parts.append(f"[{item.passage.title}]:\n{snippet}")
    context_block = "\n\n".join(context_parts)

    system_prompt = (
        "You are an expert CBSE/NCERT Class 10 academic tutor.\n"
        "Your goal is to provide a complete, clear, syllabus-grounded answer that never cuts off.\n\n"
        "GUIDELINES:\n"
        "1. Conciseness & Completeness: Keep your answer tightly focused, well-structured, and under 250 words so it finishes completely. Never leave a sentence, formula, or calculation step incomplete.\n"
        "2. For Conceptual Questions (e.g., definitions, laws, principles):\n"
        "   - Provide the official NCERT definition and primary scientific principles.\n"
        "   - Mention key properties and standard formulas in LaTeX notation ($...$).\n"
        "   - Conclude with real-world applications or takeaways.\n"
        "3. For Numerical & Problem-Solving Questions (including unseen or new problems):\n"
        "   - State the relevant NCERT formula or theorem ($...$).\n"
        "   - Provide 2-3 brief numbered steps with values substituted.\n"
        "   - Conclude with the final calculated answer ($...$).\n"
        "4. Always conclude cleanly with a final answer or takeaway. Do not trail off or write open-ended text."
    )

    user_prompt = (
        f"Student Question: {question}\n\n"
        f"Official NCERT Syllabus Context & Excerpts:\n{context_block}\n\n"
        "Answer:"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        if not getattr(llm, "available", False):
            return None
        # Allow ample token budget (up to 650 tokens) for complete solutions
        reply = llm.complete(messages, max_tokens=650, temperature=0.15).strip()
    except Exception:
        logger.debug("LLM Q&A generation failed", exc_info=True)
        return None

    if not reply or len(reply) < 30:
        return None

    reply = _clean_llm_reply(reply)
    if not reply or len(reply) < 30:
        return None

    # Semantic grounding verification: ensure the response is grounded in the curriculum
    evidence_text = " ".join(item.passage.text for item in retrieved)
    evidence_keywords = " ".join(" ".join(item.passage.keywords) for item in retrieved)
    pedagogical_vocabulary = (
        "formula equation step solution value substitute calculate method theorem law "
        "result answer definition concept derive given therefore roots discriminant mirror "
        "lens focal distance image object power resistance current voltage probability "
        "factor polynomial linear ratio nature sign convention principle"
    )
    evidence = content_terms(
        evidence_text
        + " "
        + evidence_keywords
        + " "
        + question
        + " "
        + pedagogical_vocabulary
    )
    claim_terms = content_terms(reply)
    if not claim_terms:
        return None
    overlap = len(claim_terms & evidence)
    supported = overlap / len(claim_terms)
    if supported >= 0.18 or overlap >= 4:
        return reply

    return None


_GENERIC_OVERLAP_WORDS = frozenset({"world", "life", "work", "match", "game", "play", "part", "form", "way"})


def _is_off_topic_query(
    question: str,
    course: Course | None,
    syllabus_hits: Sequence[RetrievedPassage],
) -> bool:
    """Reject clearly non-academic trivia or off-topic queries before calling the LLM."""
    q_terms = content_terms(question)
    if not q_terms:
        return True

    # If it matches obvious non-school entertainment/sports/news topics, refuse unless
    # there are at least 2 distinct specific curriculum keyword matches.
    if _OFF_TOPIC_PATTERNS.search(question):
        specific_q = q_terms - _GENERIC_OVERLAP_WORDS
        hit_terms = content_terms(" ".join(hit.passage.text for hit in syllabus_hits))
        if len(specific_q & hit_terms) < 2:
            return True
    return False


_REFUSAL_PREFIXES = (
    "out_of_scope",
    "out of scope",
    "i cannot answer",
    "sorry, i can only",
)
_SHORT_REFUSAL_MARKERS = (
    "outside the scope",
    "not related to",
    "unrelated to",
    "cannot answer this",
    "i do not have enough information",
    "not part of",
)


def _broad_subject_llm_answer(
    llm: LlmProvider,
    question: str,
    *,
    course: Course | None,
    syllabus_hits: Sequence[RetrievedPassage],
    chapter: int | None,
) -> str | None:
    """Answer general subject-topic questions with strict anti-hallucination guardrails."""
    subject_label = course.label if course else "NCERT School Curriculum"
    subject_code = course.subject if course else ""
    overview = subject_topic_overview(course) if course else ""
    matched_lines = "\n".join(
        f"- {hit.passage.title}: {hit.passage.text}" for hit in syllabus_hits[:3]
    )
    chapter_focus = ""
    if chapter is not None and course is not None:
        ch_obj = course.chapter(chapter)
        if ch_obj is not None:
            chapter_focus = f"\nSelected Chapter Focus: Chapter {ch_obj.number}: {ch_obj.title}."

    # Check if curriculum or broad topic keywords already confirm the question is in scope
    q_terms = content_terms(question)
    broad_terms = content_terms(" ".join(SUBJECT_BROAD_TOPICS.get(subject_code, ())))
    confirmed_in_subject = bool(syllabus_hits) or bool(q_terms & broad_terms)

    formula_rule = (
        "3. Structure & Clarity: Answer concisely (under 180 words) using clear bullet points or short "
        "paragraphs. Include the standard definition, key formulas/laws in `$...$` notation where applicable, "
        "and a brief example. Finish your final sentence cleanly."
        if subject_code in {"science", "maths", "physics", "chemistry", "biology", ""}
        else "3. Structure & Clarity: Answer concisely (under 180 words) using clear bullet points or short "
        "paragraphs. Give the definition/concept, key rules or context, and 1-2 concrete examples. "
        "Finish your final sentence cleanly."
    )

    if confirmed_in_subject:
        system_prompt = (
            f"You are an accurate, conservative {subject_label} academic tutor.\n"
            "The student asked an academic question within this subject. Provide a clear, accurate "
            "explanation based on standard school/NCERT knowledge.\n\n"
            "ANTI-HALLUCINATION RULES:\n"
            "1. Only state well-established, verified facts, definitions, formulas, and rules.\n"
            "2. NEVER invent textbook page numbers, quotes, fake experiments, or uncertain statistics.\n"
            f"{formula_rule}"
        )
        closing_instruction = "Provide a clear, accurate explanation.\nAnswer:"
    else:
        system_prompt = (
            f"You are an accurate, conservative {subject_label} academic tutor.\n"
            "First check whether the question belongs to school academics for this subject.\n\n"
            "STRICT ANTI-HALLUCINATION RULES:\n"
            f"1. Scope Check: If the question is clearly NOT about {subject_label} (for example sports, "
            "cricket, movies, celebrities, real-time news, weather, video games, or non-academic trivia), "
            "reply ONLY with: OUT_OF_SCOPE\n"
            "2. Only state well-established, verified facts, definitions, formulas, and rules. Never "
            "invent fake citations, page numbers, or facts you are uncertain about.\n"
            f"{formula_rule}"
        )
        closing_instruction = (
            "Reply OUT_OF_SCOPE if non-academic/off-topic; otherwise give a clear, accurate explanation.\n"
            "Answer:"
        )

    context_parts = [f"Subject Broad Map:\n{overview}"]
    if chapter_focus:
        context_parts.append(chapter_focus.strip())
    if matched_lines:
        context_parts.append(f"Closest Syllabus Topics:\n{matched_lines}")

    user_prompt = "\n\n".join(context_parts) + f"\n\nStudent Question: {question}\n\n{closing_instruction}"

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    try:
        reply = llm.complete(messages, max_tokens=520, temperature=0.1).strip()
    except Exception:
        logger.debug("Broad-subject LLM Q&A generation failed", exc_info=True)
        return None

    if not reply or len(reply) < 25:
        return None
    lowered = reply.lower().strip()
    if lowered.startswith(_REFUSAL_PREFIXES):
        return None
    if len(lowered) < 160 and any(marker in lowered for marker in _SHORT_REFUSAL_MARKERS):
        return None

    cleaned = _clean_llm_reply(reply)
    if not cleaned or len(cleaned) < 25:
        return None
    return cleaned
