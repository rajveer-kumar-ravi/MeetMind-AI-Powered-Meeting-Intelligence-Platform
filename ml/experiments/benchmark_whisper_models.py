"""Experiment script comparing Whisper compute configurations and diarization clustering parameters."""

import json
from pathlib import Path
import sys
import tempfile
import time

from jiwer import wer

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.services.audio.preprocessor import extract_and_normalize_audio
from app.services.transcription.whisper_service import transcribe_audio_chunks


def run_latency_accuracy_experiment() -> None:
    sample_wav = ROOT_DIR / "sample_data" / "sample_meeting.wav"
    gt = json.loads((ROOT_DIR / "sample_data" / "ground_truth.json").read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp:
        prep = extract_and_normalize_audio(sample_wav, Path(tmp), enable_noise_reduction=False)
        t0 = time.perf_counter()
        result = transcribe_audio_chunks(prep.chunks)
        elapsed = time.perf_counter() - t0

    rtf = elapsed / max(0.01, prep.duration_seconds)
    measured_wer = wer(gt["reference_transcript"].lower(), result.full_text.lower())
    print(
        json.dumps(
            {
                "audio_duration_sec": round(prep.duration_seconds, 2),
                "inference_time_sec": round(elapsed, 2),
                "real_time_factor": round(rtf, 3),
                "segments_detected": len(result.segments),
                "language": result.language,
                "wer_raw": round(float(measured_wer), 4),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run_latency_accuracy_experiment()
