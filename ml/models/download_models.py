"""Pre-download and cache all open-source local AI/ML models used by MeetMind."""

import argparse
from pathlib import Path
import sys

# Ensure backend app is importable
BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings


def download_all(include_pyannote: bool = False) -> None:
    settings = get_settings()
    print(f"[1/4] Downloading faster-whisper model: {settings.WHISPER_MODEL_SIZE}")
    from faster_whisper import WhisperModel
    WhisperModel(
        settings.WHISPER_MODEL_SIZE,
        device=settings.WHISPER_DEVICE,
        compute_type=settings.WHISPER_COMPUTE_TYPE,
    )

    print(f"[2/4] Downloading SentenceTransformer model: {settings.EMBEDDING_MODEL}")
    from sentence_transformers import SentenceTransformer
    SentenceTransformer(settings.EMBEDDING_MODEL, device="cpu")

    print(f"[3/4] Downloading Summarization model: {settings.SUMMARIZER_MODEL}")
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    AutoTokenizer.from_pretrained(settings.SUMMARIZER_MODEL)
    AutoModelForSeq2SeqLM.from_pretrained(settings.SUMMARIZER_MODEL)

    print(f"[4/4] Downloading Sentiment model: {settings.SENTIMENT_MODEL}")
    from transformers import AutoModelForSequenceClassification
    AutoTokenizer.from_pretrained(settings.SENTIMENT_MODEL)
    AutoModelForSequenceClassification.from_pretrained(settings.SENTIMENT_MODEL)

    if include_pyannote:
        if not settings.HF_TOKEN:
            print("Skipping pyannote.audio download: HF_TOKEN not set.")
        else:
            print(f"[Optional] Downloading pyannote model: {settings.PYANNOTE_MODEL}")
            from pyannote.audio import Pipeline
            Pipeline.from_pretrained(settings.PYANNOTE_MODEL, use_auth_token=settings.HF_TOKEN)

    print("All local open-source models cached successfully.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--with-pyannote", action="store_true")
    args = parser.parse_args()
    download_all(include_pyannote=args.with_pyannote)
