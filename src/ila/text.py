"""Transcript text cleanup.

Whisper occasionally emits non-speech artefacts when a window is quiet or
ambiguous: block glyphs, zero-width characters, stray control codes. Those must
never reach the note/Q&A stages, so every caption is normalized here.
"""

from __future__ import annotations

import re
import unicodedata

from ila.events import CaptionEvent

#: Unicode blocks that model hallucinations tend to land in.
_ARTEFACT_RANGES = (
    (0x2500, 0x257F),  # box drawing
    (0x2580, 0x259F),  # block elements
)

# Whisper base frequently hallucinates Perso-Arabic or East Asian characters on noisy speech.
_OFF_SCRIPT_CHARS = re.compile(
    r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF"
    r"\u3040-\u30FF\u31F0-\u31FF\u4E00-\u9FFF\uAC00-\uD7AF]"
)
_CHAR_RUN_RE = re.compile(r"(.)\1{5,}")
_PHRASE_LOOP_RE = re.compile(r"(.{2,40}?)(?:(?:[\s,\-]+|\s+(?:and|or)\s+)+\1){3,}", re.IGNORECASE)
_HYPHEN_LOOP_RE = re.compile(r"(?:\b[a-zA-Z0-9]{1,3}-){5,}[a-zA-Z0-9]{0,3}")


def _collapse_word_loops(text: str) -> str:
    """Remove 3+ consecutive repeated 1..8-word n-grams (even with 'and'/comma glue)."""
    words = text.split()
    n_words = len(words)
    if n_words < 6:
        return text
    # Check phrase lengths from 8 down to 1 so multi-word phrases collapse before single words.
    for size in range(min(8, n_words // 3), 0, -1):
        out: list[str] = []
        i = 0
        while i < len(words):
            if i + size * 3 <= len(words):
                base = [w.strip(",.;:-").lower() for w in words[i : i + size]]
                if any(base):
                    step = size
                    # Check direct concatenation or 1-word 'and'/'or' connector between repetitions.
                    reps_direct = 1
                    j = i + size
                    while j + size <= len(words) and [w.strip(",.;:-").lower() for w in words[j : j + size]] == base:
                        reps_direct += 1
                        j += size
                    if reps_direct >= 3:
                        i = j
                        continue
                    reps_glued = 1
                    k = i + size
                    while (
                        k + 1 + size <= len(words)
                        and words[k].strip(",.;:-").lower() in {"and", "or"}
                        and [w.strip(",.;:-").lower() for w in words[k + 1 : k + 1 + size]] == base
                    ):
                        reps_glued += 1
                        k += 1 + size
                    if reps_glued >= 3:
                        i = k
                        continue
            out.append(words[i])
            i += 1
        words = out
        if len(words) < 6:
            break
    return " ".join(words)


def _is_artefact(char: str) -> bool:
    code = ord(char)
    if unicodedata.category(char) in {"Cc", "Cf", "Cs", "Co", "Cn"}:
        return True
    return any(low <= code <= high for low, high in _ARTEFACT_RANGES)


def normalize_transcript(text: str) -> str:
    """Collapse whitespace and strip model artefacts (keeps normal punctuation)."""
    if not text:
        return ""
    kept: list[str] = []
    for char in text:
        if char.isspace():
            kept.append(" ")
        elif not _is_artefact(char):
            kept.append(char)
    return " ".join("".join(kept).split())


def has_content(text: str) -> bool:
    """True when the text carries real words, not just punctuation or symbols."""
    return any(char.isalnum() for char in text)


def clean_asr_segment(
    text: str,
    *,
    language: str | None = None,
    compression_ratio: float = 0.0,
) -> str:
    """Reject or collapse Whisper repetition loops and off-script hallucinations."""
    if compression_ratio and compression_ratio > 2.2:
        return ""
    cleaned = normalize_transcript(text)
    if not cleaned:
        return ""

    letters = [ch for ch in cleaned if ch.isalpha()]
    if letters:
        off_script = _OFF_SCRIPT_CHARS.findall(cleaned)
        lang = (language or "").strip().lower()
        if lang in {"", "en", "hi", "kn"} and len(off_script) >= 2 and (len(off_script) / len(letters)) > 0.15:
            return ""

    pre_tokens = re.findall(r"[^\s,;]+", cleaned.casefold())
    if len(pre_tokens) >= 8 and (len(set(pre_tokens)) / len(pre_tokens)) < 0.42:
        return ""

    cleaned = _CHAR_RUN_RE.sub(lambda m: m.group(1), cleaned)
    cleaned = _HYPHEN_LOOP_RE.sub("", cleaned)
    cleaned = _collapse_word_loops(cleaned)
    cleaned = _PHRASE_LOOP_RE.sub("", cleaned)
    cleaned = " ".join(cleaned.split()).strip(" ,;-")
    if not has_content(cleaned):
        return ""
    return cleaned


def clean_caption(event: CaptionEvent) -> CaptionEvent | None:
    """Return a normalized event, or ``None`` if nothing meaningful is left."""
    text = normalize_transcript(event.text)
    if not text or not has_content(text):
        return None
    if text == event.text:
        return event
    return CaptionEvent(
        utterance_id=event.utterance_id,
        text=text,
        start=event.start,
        end=event.end,
        final=event.final,
        language=event.language,
        avg_logprob=event.avg_logprob,
        no_speech_prob=event.no_speech_prob,
        latency_ms=event.latency_ms,
        audio_s=event.audio_s,
    )
