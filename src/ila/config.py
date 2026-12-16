"""Application settings.

Every value can be overridden with ``ILA_*`` environment variables or a
``.env`` file. Use ``__`` to address nested sections::

    ILA_ASR__MODEL=small.en
    ILA_VAD__MIN_SILENCE_MS=600
    ILA_PARTIALS__ENABLED=false
    ILA_LLM__PROFILE=potato

Models and session data live under ``ILA_HOME`` (default ``~/.ila``) so the
whole application folder stays portable and git-friendly.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def ila_home() -> Path:
    """Root folder for downloaded models and session data."""
    override = os.environ.get("ILA_HOME")
    if override:
        return Path(override).expanduser()

    project_ila = Path(__file__).resolve().parents[2] / ".ila"
    global_ila = Path.home() / ".ila"

    def _has_models(root: Path) -> bool:
        model_dir = root / "models"
        if not model_dir.is_dir():
            return False
        return any(p.name.startswith("models--") or p.suffix == ".gguf" for p in model_dir.iterdir())

    # Prefer project-local .ila when it already has models (portable installs).
    if _has_models(project_ila) and not _has_models(global_ila):
        return project_ila

    candidate = global_ila
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        test_file = candidate / ".write_test"
        test_file.touch(exist_ok=True)
        test_file.unlink(missing_ok=True)
        return candidate
    except Exception:
        project_ila.mkdir(parents=True, exist_ok=True)
        return project_ila


def default_model_dir() -> Path:
    return ila_home() / "models"


def default_data_dir() -> Path:
    return ila_home() / "data"


def default_llm_dir() -> Path:
    bundled = Path(__file__).resolve().parents[2] / ".ila/models/llm"
    if not os.environ.get("ILA_HOME") and (bundled / "Qwen3.5-2B-Q4_K_M.gguf").is_file():
        return bundled
    local_dir = Path("models") / "llm"
    if local_dir.is_dir() and any(local_dir.glob("*.gguf")):
        return local_dir.resolve()
    return default_model_dir() / "llm"


class AudioSettings(BaseModel):
    """Audio capture / playback configuration."""

    sample_rate: int = 16_000
    block_ms: int = 40
    #: Input device index. ``None`` uses the system default microphone.
    device: int | None = None
    #: Pace file playback at real time (useful for demos of "live" behaviour).
    realtime: bool = False


class VadSettings(BaseModel):
    """Energy-based voice activity detection and utterance segmentation."""

    frame_ms: int = 30
    #: Speech starts when a frame is this far above the adaptive noise floor.
    start_margin_db: float = 8.0
    #: Speech continues while frames stay this far above the noise floor.
    end_margin_db: float = 3.0
    min_silence_ms: int = 450
    pre_roll_ms: int = 240
    post_roll_ms: int = 240
    #: Minimum voiced (speech) audio required to keep an utterance.
    min_speech_ms: int = 350
    #: Hard cap on a single utterance; longer speech is cut at a quiet point.
    max_segment_s: float = 20.0


class PartialSettings(BaseModel):
    """Live "typing" captions for speech that is still in progress."""

    enabled: bool = True
    #: Do not transcribe a partial utterance before it is this long.
    after_s: float = 1.2
    #: Re-transcribe the in-progress utterance at this interval.
    interval_s: float = 2.0


class AsrSettings(BaseModel):
    """faster-whisper (CTranslate2 Whisper) configuration."""

    model: str = "base.en"
    device: Literal["auto", "cpu", "cuda"] = "cpu"
    compute_type: str = "int8"
    cpu_threads: int = 0
    beam_size: int = 1
    batch_size: int = 32
    #: ``None`` lets Whisper auto-detect the language (slower, multilingual).
    language: str | None = "en"
    #: Drop segments that are both likely non-speech and low confidence.
    no_speech_threshold: float = 0.6
    logprob_threshold: float = -1.0
    model_dir: Path = Field(default_factory=default_model_dir)
    #: Set to true once models are downloaded for a fully offline deployment.
    local_files_only: bool = True


class LlmSettings(BaseModel):
    """Local GGUF model used to rewrite selected transcript content into notes.

    Note generation is extractive-first: TextRank chooses the sentences that
    carry the lecture, and the model only rewrites those short excerpts. That
    keeps prompt sizes small enough for a 2B model on a 4-core CPU.
    """

    enabled: bool = True
    #: ``auto`` picks potato / balanced / full from detected hardware.
    profile: str = "auto"
    #: Explicit GGUF path; overrides ``profile`` when set.
    model_path: Path | None = None
    model_dir: Path = Field(default_factory=default_llm_dir)
    n_ctx: int = 4096
    #: ``0`` uses physical cores minus one.
    n_threads: int = 0
    n_batch: int = 256
    max_tokens: int = 320
    temperature: float = 0.2
    top_p: float = 0.9
    #: Wall-clock budget for all LLM calls on one lecture. The remaining chunks
    #: fall back to extractive notes instead of making the user wait.
    budget_s: float = 90.0
    #: Transcript characters sent per call; fits ~28 selected sentences cleanly in one call.
    chunk_chars: int = 3400
    #: Refuse to load a model file smaller than this (catches broken downloads).
    min_model_bytes: int = 20_000_000


class CurriculumSettings(BaseModel):
    """Default NCERT course used when a request does not name one explicitly."""

    class_level: int = Field(default=10, ge=8, le=10)
    subject: Literal["science", "maths"] = "science"
    #: Match chapters from the transcript and steer the notes prompt.
    auto_match: bool = True


class ServerSettings(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8765


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ILA_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    audio: AudioSettings = Field(default_factory=AudioSettings)
    vad: VadSettings = Field(default_factory=VadSettings)
    partials: PartialSettings = Field(default_factory=PartialSettings)
    asr: AsrSettings = Field(default_factory=AsrSettings)
    llm: LlmSettings = Field(default_factory=LlmSettings)
    curriculum: CurriculumSettings = Field(default_factory=CurriculumSettings)
    server: ServerSettings = Field(default_factory=ServerSettings)
    #: Where transcripts / JSONL event logs are written by default.
    data_dir: Path = Field(default_factory=default_data_dir)


def load_settings() -> Settings:
    return Settings()
