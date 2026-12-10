"""faster-whisper (CTranslate2) implementation of the ASR provider."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from ila.asr.base import AsrInfo, TranscriptResult
from ila.config import AsrSettings
from ila.text import clean_asr_segment

if TYPE_CHECKING:  # pragma: no cover
    from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)


MULTILINGUAL_LANGUAGES = frozenset({"hi", "kn"})
SUPPORTED_LANGUAGES = frozenset({"en", "hi", "kn"})


_MODEL_CACHE_DIRS = {
    "large-v3-turbo": "models--mobiuslabsgmbh--faster-whisper-large-v3-turbo",
    "turbo": "models--mobiuslabsgmbh--faster-whisper-large-v3-turbo",
    "large-v3": "models--Systran--faster-whisper-large-v3",
    "large": "models--Systran--faster-whisper-large-v3",
    "medium": "models--Systran--faster-whisper-medium",
    "small": "models--Systran--faster-whisper-small",
    "base": "models--Systran--faster-whisper-base",
    "base.en": "models--Systran--faster-whisper-base.en",
}


def asr_model_cached(model_name: str, model_dir: str | Path) -> bool:
    """Return True if a faster-whisper checkpoint folder exists under ``model_dir``."""
    root = Path(model_dir).expanduser()
    folder = _MODEL_CACHE_DIRS.get(model_name, f"models--Systran--faster-whisper-{model_name}")
    return (root / folder).is_dir()


def resolve_asr_model(configured_model: str, language: str | None, model_dir: str | Path | None = None) -> str:
    """Choose a multilingual Whisper checkpoint automatically when non-English speech is requested."""
    normalized = (configured_model or "base.en").strip()
    lang = (language or "").strip().lower() or None
    if lang == "en":
        return normalized
    if lang is None or lang in MULTILINGUAL_LANGUAGES or normalized.endswith(".en"):
        # English-only ".en" models cannot output Devanagari (Hindi) or Kannada scripts.
        candidate = normalized[:-3] if normalized.endswith(".en") else normalized
        if model_dir is not None:
            for name in ("large-v3-turbo", "large-v3", "medium", "small"):
                if asr_model_cached(name, model_dir):
                    return name
            if asr_model_cached(candidate, model_dir):
                return candidate
        return candidate or "base"
    return normalized


def _cuda_available() -> bool:
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count() > 0
    except Exception:  # pragma: no cover - depends on the local runtime
        return False


def resolve_device(requested: str) -> str:
    if requested == "auto":
        return "cuda" if _cuda_available() else "cpu"
    return requested


class FasterWhisperProvider:
    """Runs Whisper locally through CTranslate2 (no network, no API keys)."""

    def __init__(self, settings: AsrSettings) -> None:
        self._settings = settings
        self._batched: Any = None
        self._info = self._load_model()

    # ------------------------------------------------------------------ loading
    def _candidates(self) -> list[tuple[str, str]]:
        """Ordered (device, compute_type) pairs to try."""
        settings = self._settings
        device = resolve_device(settings.device)

        candidates: list[tuple[str, str]] = [(device, settings.compute_type)]
        if device == "cuda":
            # Broken/partial CUDA installs are common: keep a CPU path ready.
            cpu_type = "float32" if settings.compute_type == "float32" else "int8"
            candidates.append(("cpu", cpu_type))
        if settings.compute_type != "float32":
            candidates.append((device, "float32"))
        return list(dict.fromkeys(candidates))

    def _validate(self, model: WhisperModel, device_name: str) -> None:
        """Force one real inference so a half-installed CUDA runtime fails here."""
        if device_name != "cuda":
            return
        probe = np.zeros(int(16_000 * 0.5), dtype=np.float32)
        segments, _ = model.transcribe(probe, beam_size=1, without_timestamps=True)
        list(segments)

    def _load_model(self) -> AsrInfo:
        from faster_whisper import WhisperModel

        settings = self._settings
        model_dir = Path(settings.model_dir).expanduser()
        model_dir.mkdir(parents=True, exist_ok=True)
        cpu_threads = settings.cpu_threads or min(max(os.cpu_count() or 4, 4), 12)

        last_error: Exception | None = None
        for device_name, compute_type in self._candidates():
            try:
                logger.info(
                    "loading whisper model=%s device=%s compute=%s threads=%d dir=%s",
                    settings.model,
                    device_name,
                    compute_type,
                    cpu_threads,
                    model_dir,
                )
                model = WhisperModel(
                    settings.model,
                    device=device_name,
                    compute_type=compute_type,
                    cpu_threads=cpu_threads,
                    download_root=str(model_dir),
                    local_files_only=settings.local_files_only,
                )
                self._validate(model, device_name)
            except (ValueError, RuntimeError, OSError) as exc:
                last_error = exc
                logger.warning("model load failed (%s/%s): %s", device_name, compute_type, exc)
                continue
            self._model = model
            return AsrInfo(
                engine="faster-whisper",
                model=settings.model,
                device=device_name,
                compute_type=compute_type,
            )

        hint = "Run `ila download-model <name>` while online, or check ILA_ASR__MODEL."
        if settings.local_files_only and not asr_model_cached(settings.model, model_dir):
            hint = (
                f"Model {settings.model!r} is not cached in {model_dir}. "
                "Download it once while online with `ila download-model "
                f"{settings.model}` (use `base`/`small` for Kannada/Hindi on low-end PCs), "
                "or set ILA_ASR__LOCAL_FILES_ONLY=false for first download."
            )
        raise RuntimeError(
            f"Could not load Whisper model {settings.model!r}. {hint}"
        ) from last_error

    @property
    def info(self) -> AsrInfo:
        return self._info

    # --------------------------------------------------------------- inference
    def transcribe(
        self,
        audio: np.ndarray,
        *,
        initial_prompt: str | None = None,
        language: str | None = None,
        task: str = "transcribe",
    ) -> TranscriptResult:
        settings = self._settings
        samples = np.ascontiguousarray(audio, dtype=np.float32).reshape(-1)
        if samples.size == 0:
            return TranscriptResult(text="")

        target_lang = language if language is not None else settings.language
        filter_lang = "en" if task == "translate" else target_lang
        is_indic = (filter_lang or "") in MULTILINGUAL_LANGUAGES
        cr_limit = 2.85 if is_indic else 2.25
        ngram_block = 0 if is_indic else 4
        rep_penalty = 1.10 if is_indic else 1.15
        beam = settings.beam_size
        if self._info.device == "cpu":
            beam = min(beam, 2)
        segments, info = self._model.transcribe(
            samples,
            language=target_lang,
            task=task,
            beam_size=beam,
            repetition_penalty=rep_penalty,
            no_repeat_ngram_size=ngram_block,
            compression_ratio_threshold=cr_limit,
            initial_prompt=initial_prompt or None,
            condition_on_previous_text=False,
            vad_filter=False,  # segmentation already happened upstream
            without_timestamps=True,
            word_timestamps=False,
        )

        texts: list[str] = []
        logprobs: list[float] = []
        no_speech: list[float] = []
        for segment in segments:
            text = clean_asr_segment(
                segment.text,
                language=filter_lang,
                compression_ratio=float(getattr(segment, "compression_ratio", 0.0)),
            )
            if text:
                texts.append(text)
            logprobs.append(float(segment.avg_logprob))
            no_speech.append(float(segment.no_speech_prob))

        return TranscriptResult(
            text=" ".join(texts).strip(),
            language=getattr(info, "language", None),
            avg_logprob=float(np.mean(logprobs)) if logprobs else -10.0,
            no_speech_prob=max(no_speech) if no_speech else 1.0,
            duration_s=samples.size / 16_000,
        )

    def transcribe_stream(
        self,
        audio: np.ndarray,
        *,
        initial_prompt: str | None = None,
        language: str | None = None,
        task: str = "transcribe",
        final: bool = True,
    ) -> TranscriptResult:
        """Optimized single-window decode for real-time mic streaming.

        Uses Silero VAD (matching the batch file path) plus greedy ``beam_size=1``
        for fast partials and capped beam search for finals so CPU inference keeps
        pace with live microphone audio.
        """
        settings = self._settings
        samples = np.ascontiguousarray(audio, dtype=np.float32).reshape(-1)
        if samples.size == 0:
            return TranscriptResult(text="")

        if not final and samples.size > 16_000 * 12:
            samples = samples[-16_000 * 12 :]

        beam = min(settings.beam_size, 3) if final else 1
        target_lang = language if language is not None else settings.language
        filter_lang = "en" if task == "translate" else target_lang
        is_indic = (filter_lang or "") in MULTILINGUAL_LANGUAGES
        cr_limit = 2.85 if is_indic else 2.25
        ngram_block = 0 if is_indic else 4
        rep_penalty = 1.10 if is_indic else 1.15
        segments, info = self._model.transcribe(
            samples,
            language=target_lang,
            task=task,
            beam_size=beam,
            repetition_penalty=rep_penalty,
            no_repeat_ngram_size=ngram_block,
            compression_ratio_threshold=cr_limit,
            initial_prompt=initial_prompt or None,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 350, "speech_pad_ms": 200},
            without_timestamps=True,
            word_timestamps=False,
        )

        texts: list[str] = []
        logprobs: list[float] = []
        no_speech: list[float] = []
        for segment in segments:
            text = clean_asr_segment(
                segment.text,
                language=filter_lang,
                compression_ratio=float(getattr(segment, "compression_ratio", 0.0)),
            )
            if text:
                texts.append(text)
            logprobs.append(float(segment.avg_logprob))
            no_speech.append(float(segment.no_speech_prob))

        return TranscriptResult(
            text=" ".join(texts).strip(),
            language=getattr(info, "language", None),
            avg_logprob=float(np.mean(logprobs)) if logprobs else -10.0,
            no_speech_prob=max(no_speech) if no_speech else 1.0,
            duration_s=samples.size / 16_000,
        )

    def transcribe_file_batched(
        self,
        path: str | Path,
        *,
        batch_size: int = 8,
        language: str | None = None,
        task: str = "transcribe",
    ) -> tuple[list[tuple[str, float, float]], float]:
        """Transcribe an uploaded audio/video file on CPU in parallel VAD batches."""
        from faster_whisper import BatchedInferencePipeline
        from ila.audio import decode_audio

        samples = decode_audio(path, sample_rate=16_000)
        duration_s = float(samples.size) / 16_000.0
        if samples.size == 0:
            return [], 0.0

        if self._batched is None:
            self._batched = BatchedInferencePipeline(model=self._model)

        settings = self._settings
        target_lang = language if language is not None else settings.language
        filter_lang = "en" if task == "translate" else target_lang
        is_indic = (filter_lang or "") in MULTILINGUAL_LANGUAGES
        cr_limit = 2.85 if is_indic else 2.25
        # UTF-8 multi-byte Devanagari/Kannada syllables span multiple BPE tokens;
        # disabling BPE n-gram blocking prevents truncating valid Indic words mid-phrase.
        ngram_block = 0 if is_indic else 4
        rep_penalty = 1.10 if is_indic else 1.15
        # Greedy decoding is the biggest single speed win on CPU (especially low-end i3).
        # Quality loss is small for lecture/audio-note speech; users can raise beam via config.
        if self._info.device == "cpu":
            batched_beam = 1 if settings.beam_size <= 1 else min(settings.beam_size, 2)
        else:
            batched_beam = 1 if settings.beam_size <= 1 else min(settings.beam_size, 5)
        # Multi-byte Indic scripts can use more BPE tokens; keep chunks moderate for safety.
        # English can use Whisper's native 30s window to reduce per-chunk overhead.
        chunk_s = 24 if is_indic else 30
        effective_batch = max(1, batch_size)
        # On CPU, larger batches improve CTranslate2 throughput up to memory limits.
        if self._info.device == "cpu":
            effective_batch = max(effective_batch, 32)
        segments, _ = self._batched.transcribe(
            samples,
            language=target_lang,
            task=task,
            beam_size=batched_beam,
            batch_size=effective_batch,
            chunk_length=chunk_s,
            repetition_penalty=rep_penalty,
            no_repeat_ngram_size=ngram_block,
            compression_ratio_threshold=cr_limit,
            vad_filter=True,
            vad_parameters={
                "min_silence_duration_ms": 400,
                "speech_pad_ms": 100,
                "max_speech_duration_s": chunk_s,
            },
            without_timestamps=False,
            word_timestamps=False,
            condition_on_previous_text=False,
            no_speech_threshold=settings.no_speech_threshold,
            log_prob_threshold=settings.logprob_threshold,
        )

        lines: list[tuple[str, float, float]] = []
        for segment in segments:
            no_speech = float(getattr(segment, "no_speech_prob", 0.0))
            avg_logprob = float(getattr(segment, "avg_logprob", 0.0))
            if no_speech >= settings.no_speech_threshold and avg_logprob <= settings.logprob_threshold:
                continue
            compression_ratio = float(getattr(segment, "compression_ratio", 0.0))
            text = clean_asr_segment(
                segment.text,
                language=filter_lang,
                compression_ratio=compression_ratio,
            )
            if not text:
                continue
            lines.append((text, round(float(segment.start), 2), round(float(segment.end), 2)))

        return lines, duration_s
