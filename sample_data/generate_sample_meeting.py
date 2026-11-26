"""Generate a realistic multi-speaker sample meeting WAV and ground-truth annotation JSON."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
import soundfile as sf

SAMPLE_TURNS = [
    {
        "speaker": "Speaker 1",
        "voice": "Daniel",
        "text": "Good morning everyone. Today we need to finalize the backend architecture for MeetMind and confirm our API testing schedule.",
        "sentiment": "neutral",
    },
    {
        "speaker": "Speaker 2",
        "voice": "Karen",
        "text": "I reviewed the database benchmarks. PostgreSQL with SQLAlchemy and FAISS vector indexing gave us fast query latency and clean migrations.",
        "sentiment": "positive",
    },
    {
        "speaker": "Speaker 1",
        "voice": "Daniel",
        "text": "Great, then we have decided to standardize on PostgreSQL and Redis with Celery for background audio jobs.",
        "sentiment": "positive",
    },
    {
        "speaker": "Speaker 3",
        "voice": "Rishi",
        "text": "One concern is that long video uploads over two hundred megabytes slowed down the local worker during peak load.",
        "sentiment": "negative",
    },
    {
        "speaker": "Speaker 2",
        "voice": "Karen",
        "text": "Sarah will write the automated API testing suite and load tests by Friday.",
        "sentiment": "neutral",
    },
    {
        "speaker": "Speaker 3",
        "voice": "Rishi",
        "text": "I will configure the Docker Compose pipeline and verify FFmpeg audio extraction before next Monday.",
        "sentiment": "neutral",
    },
]

GROUND_TRUTH_SUMMARY = (
    "The team reviewed database benchmarks and decided to standardize on PostgreSQL, Redis, and Celery "
    "for MeetMind's backend architecture while noting performance concerns for large uploads. "
    "Sarah was assigned API and load testing by Friday, and Speaker 3 will configure Docker Compose and FFmpeg by next Monday."
)

GROUND_TRUTH_ENTITIES = [
    {"text": "MeetMind", "label": "ORG"},
    {"text": "PostgreSQL", "label": "TECH"},
    {"text": "SQLAlchemy", "label": "TECH"},
    {"text": "FAISS", "label": "TECH"},
    {"text": "Redis", "label": "TECH"},
    {"text": "Celery", "label": "TECH"},
    {"text": "Sarah", "label": "PERSON"},
    {"text": "Friday", "label": "DATE"},
    {"text": "Docker", "label": "TECH"},
    {"text": "FFmpeg", "label": "TECH"},
    {"text": "next Monday", "label": "DATE"},
]

GROUND_TRUTH_DECISIONS = [
    "Standardize on PostgreSQL and Redis with Celery for background audio jobs."
]

GROUND_TRUTH_ACTION_ITEMS = [
    {
        "description": "Write the automated API testing suite and load tests",
        "assigned_to": "Sarah",
        "deadline": "by Friday",
    },
    {
        "description": "Configure the Docker Compose pipeline and verify FFmpeg audio extraction",
        "assigned_to": "Speaker 3",
        "deadline": "before next Monday",
    },
]


def _get_ffmpeg() -> str:
    sys_ff = shutil.which("ffmpeg")
    if sys_ff:
        return sys_ff
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def generate_sample(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    wav_out = out_dir / "sample_meeting.wav"
    gt_out = out_dir / "ground_truth.json"

    sr = 16000
    silence = np.zeros(int(0.45 * sr), dtype=np.float32)
    chunks = []
    annotated_turns = []
    cursor = 0.0

    ffmpeg_bin = _get_ffmpeg()
    say_bin = shutil.which("say")

    if not say_bin:
        raise RuntimeError("macOS 'say' binary is required to synthesize multi-voice speech sample.")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for idx, turn in enumerate(SAMPLE_TURNS):
            aiff_path = tmp_dir / f"turn_{idx}.aiff"
            wav_path = tmp_dir / f"turn_{idx}.wav"

            subprocess.run(
                [say_bin, "-v", turn["voice"], "-o", str(aiff_path), turn["text"]],
                check=True,
            )
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(aiff_path),
                    "-ac",
                    "1",
                    "-ar",
                    str(sr),
                    "-c:a",
                    "pcm_s16le",
                    str(wav_path),
                ],
                capture_output=True,
                check=True,
            )

            audio_data, _ = sf.read(str(wav_path), dtype="float32")
            dur = len(audio_data) / float(sr)
            annotated_turns.append(
                {
                    "index": idx,
                    "speaker": turn["speaker"],
                    "start_time": round(cursor, 3),
                    "end_time": round(cursor + dur, 3),
                    "text": turn["text"],
                    "sentiment": turn["sentiment"],
                }
            )
            chunks.append(audio_data)
            chunks.append(silence)
            cursor += dur + (len(silence) / float(sr))

    full_audio = np.concatenate(chunks)
    sf.write(str(wav_out), full_audio, sr, subtype="PCM_16")

    gt_payload = {
        "audio_file": wav_out.name,
        "sample_rate": sr,
        "duration_seconds": round(len(full_audio) / float(sr), 3),
        "reference_transcript": " ".join(t["text"] for t in SAMPLE_TURNS),
        "turns": annotated_turns,
        "reference_summary": GROUND_TRUTH_SUMMARY,
        "reference_entities": GROUND_TRUTH_ENTITIES,
        "reference_decisions": GROUND_TRUTH_DECISIONS,
        "reference_action_items": GROUND_TRUTH_ACTION_ITEMS,
    }
    gt_out.write_text(json.dumps(gt_payload, indent=2), encoding="utf-8")
    print(f"Generated {wav_out} ({gt_payload['duration_seconds']}s) and {gt_out}")


if __name__ == "__main__":
    generate_sample(Path(__file__).resolve().parent)
