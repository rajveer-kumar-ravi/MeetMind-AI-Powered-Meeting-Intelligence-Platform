"""Audio extraction, resampling, normalization, noise reduction, and segmentation."""

from dataclasses import dataclass
import math
from pathlib import Path
import shutil
import subprocess
from typing import List

import numpy as np
import soundfile as sf

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class AudioChunk:
    path: Path
    offset_seconds: float
    duration_seconds: float


@dataclass
class PreprocessedAudio:
    normalized_wav_path: Path
    duration_seconds: float
    sample_rate: int
    channels: int
    chunks: List[AudioChunk]


def resolve_ffmpeg_executable() -> str:
    """Locate ffmpeg on PATH or via bundled imageio-ffmpeg binary."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception as exc:
        logger.warning("imageio-ffmpeg lookup failed: %s", exc)

    raise RuntimeError(
        "FFmpeg binary not found. Install ffmpeg on PATH or ensure imageio-ffmpeg is installed."
    )


def extract_and_normalize_audio(
    input_path: Path,
    output_dir: Path,
    target_sample_rate: int = 16000,
    enable_noise_reduction: bool = True,
    segment_duration_sec: int = 600,
) -> PreprocessedAudio:
    """
    Extract audio from any supported audio/video file using FFmpeg, resample to 16kHz mono WAV,
    normalize loudness, optionally apply spectral noise reduction, and split long files into chunks.
    """
    ffmpeg_bin = resolve_ffmpeg_executable()
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_wav = output_dir / "extracted_16k_mono.wav"
    clean_wav = output_dir / "processed_16k_mono.wav"

    # Extract, resample to target_sample_rate, convert to mono, and apply EBU R128 loudness normalization
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(target_sample_rate),
        "-af",
        "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:a",
        "pcm_s16le",
        str(raw_wav),
    ]
    logger.info("Running FFmpeg extraction/normalization: %s", input_path.name)
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not raw_wav.exists():
        # Retry without loudnorm filter in case input is ultra-short (<0.5s)
        fallback_cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(input_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(target_sample_rate),
            "-c:a",
            "pcm_s16le",
            str(raw_wav),
        ]
        proc2 = subprocess.run(fallback_cmd, capture_output=True, text=True, check=False)
        if proc2.returncode != 0 or not raw_wav.exists():
            raise RuntimeError(f"FFmpeg audio extraction failed: {proc2.stderr.strip()}")

    data, sr = sf.read(str(raw_wav), dtype="float32")
    if data.ndim > 1:
        data = np.mean(data, axis=1)

    if len(data) == 0:
        raise RuntimeError("Extracted audio stream contains zero samples.")

    # Peak normalization safeguard
    peak = float(np.max(np.abs(data)))
    if peak > 1e-6:
        data = (data / peak) * 0.92

    # Optional stationary spectral noise reduction
    if enable_noise_reduction and len(data) > sr * 0.5:
        try:
            import noisereduce as nr

            data = nr.reduce_noise(y=data, sr=sr, prop_decrease=0.65, stationary=True)
        except Exception as exc:
            logger.warning("Skipping noise reduction due to error: %s", exc)

    sf.write(str(clean_wav), data, sr, subtype="PCM_16")
    duration_seconds = float(len(data)) / float(sr)

    # Segment long recordings for memory-safe transcription
    chunks: List[AudioChunk] = []
    if duration_seconds <= segment_duration_sec:
        chunks.append(
            AudioChunk(path=clean_wav, offset_seconds=0.0, duration_seconds=duration_seconds)
        )
    else:
        chunks_dir = output_dir / "chunks"
        chunks_dir.mkdir(parents=True, exist_ok=True)
        num_chunks = math.ceil(duration_seconds / segment_duration_sec)
        for idx in range(num_chunks):
            start_sample = idx * segment_duration_sec * sr
            end_sample = min(len(data), (idx + 1) * segment_duration_sec * sr)
            chunk_data = data[start_sample:end_sample]
            chunk_path = chunks_dir / f"chunk_{idx:04d}.wav"
            sf.write(str(chunk_path), chunk_data, sr, subtype="PCM_16")
            chunks.append(
                AudioChunk(
                    path=chunk_path,
                    offset_seconds=float(start_sample) / float(sr),
                    duration_seconds=float(len(chunk_data)) / float(sr),
                )
            )

    logger.info(
        "Preprocessed audio: duration=%.2fs, sr=%dHz, chunks=%d",
        duration_seconds,
        sr,
        len(chunks),
    )
    return PreprocessedAudio(
        normalized_wav_path=clean_wav,
        duration_seconds=duration_seconds,
        sample_rate=sr,
        channels=1,
        chunks=chunks,
    )


def preprocess_meeting_audio(input_path: Path, output_dir: Path) -> PreprocessedAudio:
    settings = get_settings()
    return extract_and_normalize_audio(
        input_path=input_path,
        output_dir=output_dir,
        target_sample_rate=settings.TARGET_SAMPLE_RATE,
        enable_noise_reduction=settings.ENABLE_NOISE_REDUCTION,
        segment_duration_sec=settings.AUDIO_SEGMENT_DURATION_SEC,
    )
