"""Segment-level sentiment classification using RoBERTa (distinguished from speaker emotional state)."""

from dataclasses import dataclass
import threading
from typing import Any, Dict, List, Tuple

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_sent_lock = threading.Lock()
_sent_tokenizer = None
_sent_model = None
_sent_model_name = None


@dataclass
class SentimentResult:
    label: str  # "positive", "negative", "neutral"
    score: float


def _get_sentiment_model():
    global _sent_tokenizer, _sent_model, _sent_model_name
    settings = get_settings()
    model_name = settings.SENTIMENT_MODEL

    with _sent_lock:
        if _sent_model is None or _sent_model_name != model_name:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            import torch

            logger.info("Loading RoBERTa sentiment model: %s", model_name)
            _sent_tokenizer = AutoTokenizer.from_pretrained(model_name)
            _sent_model = AutoModelForSequenceClassification.from_pretrained(model_name)
            device = "cuda" if torch.cuda.is_available() else "cpu"
            _sent_model.to(device)
            _sent_model.eval()
            _sent_model_name = model_name
    return _sent_tokenizer, _sent_model


def _normalize_label(raw_label: str) -> str:
    lower = raw_label.lower()
    if "pos" in lower or lower == "label_2":
        return "positive"
    if "neg" in lower or lower == "label_0":
        return "negative"
    return "neutral"


def analyze_segments_sentiment(
    texts: List[str],
) -> Tuple[List[SentimentResult], str, Dict[str, Any]]:
    """
    Classify linguistic sentiment (positive/negative/neutral) for each transcript segment.
    Explicitly separates lexical/discourse sentiment polarity from inferred internal emotional state.
    """
    if not texts:
        return [], "neutral", {
            "positive": 0,
            "neutral": 0,
            "negative": 0,
            "positive_pct": 0.0,
            "neutral_pct": 0.0,
            "negative_pct": 0.0,
            "methodology_note": (
                "Sentiment reflects linguistic tone of transcript text only, "
                "not the speaker's actual internal emotional state."
            ),
        }

    import torch

    tokenizer, model = _get_sentiment_model()
    device = next(model.parameters()).device
    id2label = getattr(model.config, "id2label", {0: "negative", 1: "neutral", 2: "positive"})

    results: List[SentimentResult] = []
    batch_size = 16
    for i in range(0, len(texts), batch_size):
        batch = [t[:1000] if t.strip() else " " for t in texts[i : i + batch_size]]
        enc = tokenizer(
            batch,
            padding=True,
            truncation=True,
            max_length=256,
            return_tensors="pt",
        ).to(device)

        with torch.no_grad():
            logits = model(**enc).logits
            probs = torch.softmax(logits, dim=-1).cpu().numpy()

        for row in probs:
            best_idx = int(row.argmax())
            raw_lbl = str(id2label.get(best_idx, "neutral"))
            results.append(
                SentimentResult(
                    label=_normalize_label(raw_lbl),
                    score=round(float(row[best_idx]), 4),
                )
            )

    counts = {"positive": 0, "neutral": 0, "negative": 0}
    for r in results:
        counts[r.label] += 1

    total = float(len(results))
    pos_pct = round((counts["positive"] / total) * 100.0, 1)
    neu_pct = round((counts["neutral"] / total) * 100.0, 1)
    neg_pct = round((counts["negative"] / total) * 100.0, 1)

    if counts["positive"] > counts["negative"] and pos_pct >= 30.0:
        overall = "positive"
    elif counts["negative"] > counts["positive"] and neg_pct >= 30.0:
        overall = "negative"
    elif counts["positive"] > 0 and counts["negative"] > 0 and abs(pos_pct - neg_pct) < 10.0:
        overall = "mixed"
    else:
        overall = "neutral"

    breakdown = {
        **counts,
        "positive_pct": pos_pct,
        "neutral_pct": neu_pct,
        "negative_pct": neg_pct,
        "methodology_note": (
            "Lexical sentiment classification measures positive, neutral, or negative language tone "
            "in transcript text and does not represent speakers' actual internal emotional states."
        ),
    }
    return results, overall, breakdown
