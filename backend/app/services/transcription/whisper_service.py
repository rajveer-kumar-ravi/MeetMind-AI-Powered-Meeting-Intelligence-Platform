"""Speech-to-text service powered by faster-whisper."""

from dataclasses import dataclass, field
import math
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.audio.preprocessor import AudioChunk

logger = get_logger(__name__)

_whisper_lock = threading.Lock()
_whisper_model = None
_loaded_model_key: Optional[str] = None


@dataclass
class TranscribedSegment:
    segment_index: int
    start_time: float
    end_time: float
    text: str
    confidence: Optional[float] = None
    word_timestamps: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class TranscriptionResult:
    language: str
    language_probability: float
    full_text: str
    segments: List[TranscribedSegment]


def _get_whisper_model():
    global _whisper_model, _loaded_model_key
    settings = get_settings()
    key = f"{settings.WHISPER_MODEL_SIZE}:{settings.WHISPER_DEVICE}:{settings.WHISPER_COMPUTE_TYPE}"

    with _whisper_lock:
        if _whisper_model is None or _loaded_model_key != key:
            from faster_whisper import WhisperModel

            logger.info(
                "Loading faster-whisper model '%s' (device=%s, compute=%s)",
                settings.WHISPER_MODEL_SIZE,
                settings.WHISPER_DEVICE,
                settings.WHISPER_COMPUTE_TYPE,
            )
            _whisper_model = WhisperModel(
                settings.WHISPER_MODEL_SIZE,
                device=settings.WHISPER_DEVICE,
                compute_type=settings.WHISPER_COMPUTE_TYPE,
            )
            _loaded_model_key = key
    return _whisper_model


def transcribe_audio_chunks(chunks: List[AudioChunk]) -> TranscriptionResult:
    """Transcribe preprocessed audio chunks into timestamped segments with confidence scores."""
    if not chunks:
        raise ValueError("No audio chunks provided for transcription.")

    model = _get_whisper_model()
    all_segments: List[TranscribedSegment] = []
    detected_lang = "en"
    lang_prob = 0.0
    seg_idx = 0

    for chunk_idx, chunk in enumerate(chunks):
        if not Path(chunk.path).exists():
            raise FileNotFoundError(f"Audio chunk not found: {chunk.path}")

        segments_iter, info = model.transcribe(
            str(chunk.path),
            beam_size=5,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
        )

        if chunk_idx == 0 and info is not None:
            detected_lang = getattr(info, "language", "en") or "en"
            lang_prob = float(getattr(info, "language_probability", 0.0) or 0.0)

        for seg in segments_iter:
            text = (seg.text or "").strip()
            if not text:
                continue

            avg_logprob = getattr(seg, "avg_logprob", None)
            confidence = None
            if avg_logprob is not None:
                confidence = round(max(0.0, min(1.0, math.exp(float(avg_logprob)))), 4)

            words = []
            for w in getattr(seg, "words", None) or []:
                words.append(
                    {
                        "word": (w.word or "").strip(),
                        "start": round(float(w.start) + chunk.offset_seconds, 3),
                        "end": round(float(w.end) + chunk.offset_seconds, 3),
                        "probability": round(float(getattr(w, "probability", 0.0) or 0.0), 4),
                    }
                )

            all_segments.append(
                TranscribedSegment(
                    segment_index=seg_idx,
                    start_time=round(float(seg.start) + chunk.offset_seconds, 3),
                    end_time=round(float(seg.end) + chunk.offset_seconds, 3),
                    text=text,
                    confidence=confidence,
                    word_timestamps=words,
                )
            )
            seg_idx += 1

    full_text = " ".join(s.text for s in all_segments)
    logger.info(
        "Transcription complete: language=%s (%.2f), segments=%d",
        detected_lang,
        lang_prob,
        len(all_segments),
    )
    return TranscriptionResult(
        language=detected_lang,
        language_probability=round(lang_prob, 4),
        full_text=full_text,
        segments=all_segments,
    )
