"""Abstractive meeting summarization (BART/T5) and extractive key-point ranking."""

from dataclasses import dataclass
import re
import threading
from typing import List, Tuple

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.embeddings.embedder import encode_texts

logger = get_logger(__name__)

_sum_lock = threading.Lock()
_sum_tokenizer = None
_sum_model = None
_sum_model_name = None


@dataclass
class SummarizationOutput:
    concise_summary: str
    detailed_summary: str
    key_points: List[str]
    model_used: str


def _get_summarizer():
    global _sum_tokenizer, _sum_model, _sum_model_name
    settings = get_settings()
    model_name = settings.SUMMARIZER_MODEL

    with _sum_lock:
        if _sum_model is None or _sum_model_name != model_name:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
            import torch

            logger.info("Loading summarization model: %s", model_name)
            _sum_tokenizer = AutoTokenizer.from_pretrained(model_name)
            _sum_model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
            device = "cuda" if torch.cuda.is_available() else "cpu"
            _sum_model.to(device)
            _sum_model.eval()
            _sum_model_name = model_name
    return _sum_tokenizer, _sum_model, model_name


def _generate_summary_text(
    text: str,
    tokenizer,
    model,
    max_length: int = 160,
    min_length: int = 40,
) -> str:
    import torch

    device = next(model.parameters()).device
    inputs = tokenizer(
        text,
        max_length=1024,
        truncation=True,
        return_tensors="pt",
    ).to(device)

    input_len = int(inputs["input_ids"].shape[1])
    if input_len < 12:
        return text.strip()

    adj_max = min(max_length, max(24, int(input_len * 0.85)))
    adj_min = min(min_length, max(12, adj_max // 4))

    with torch.no_grad():
        output_ids = model.generate(
            inputs["input_ids"],
            attention_mask=inputs["attention_mask"],
            max_length=adj_max,
            min_length=adj_min,
            num_beams=4,
            length_penalty=1.0,
            early_stopping=True,
            no_repeat_ngram_size=3,
        )
    return tokenizer.decode(output_ids[0], skip_special_tokens=True).strip()


def _chunk_text_by_words(text: str, max_words: int = 450, overlap_words: int = 40) -> List[str]:
    words = text.split()
    if len(words) <= max_words:
        return [text]
    chunks = []
    start = 0
    while start < len(words):
        end = min(len(words), start + max_words)
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(0, end - overlap_words)
    return chunks


def _extract_key_points(
    segments_text: List[Tuple[str, str]],
    top_k: int = 6,
) -> List[str]:
    """
    Extract salient discussion points using semantic centrality (SentenceTransformer embeddings)
    combined with decision/fact/milestone salience bonuses.
    """
    candidates: List[str] = []
    for speaker, text in segments_text:
        sents = re.split(r"(?<=[.!?])\s+", text.strip())
        for s in sents:
            cleaned = s.strip()
            if len(cleaned.split()) >= 6:
                candidates.append(f"{speaker}: {cleaned}")

    if not candidates:
        return []
    if len(candidates) <= top_k:
        return candidates

    embeddings = encode_texts(candidates)
    doc_centroid = np.mean(embeddings, axis=0)
    norm = np.linalg.norm(doc_centroid)
    if norm > 0:
        doc_centroid = doc_centroid / norm

    salience_terms = (
        "decided",
        "decision",
        "agreed",
        "architecture",
        "deadline",
        "launch",
        "release",
        "risk",
        "blocker",
        "budget",
        "migrate",
        "action",
        "priority",
        "schedule",
        "confirm",
    )

    scores = []
    for idx, cand in enumerate(candidates):
        sim = float(np.dot(embeddings[idx], doc_centroid))
        lower = cand.lower()
        bonus = 0.08 if any(t in lower for t in salience_terms) else 0.0
        scores.append((idx, sim + bonus))

    scores.sort(key=lambda x: x[1], reverse=True)
    selected_indices = sorted(idx for idx, _ in scores[:top_k])
    return [candidates[i] for i in selected_indices]


def summarize_meeting(
    speaker_segments: List[Tuple[str, str]],
) -> SummarizationOutput:
    """
    Generate concise summary, detailed summary, and key discussion points from speaker-attributed segments.
    """
    if not speaker_segments:
        return SummarizationOutput(
            concise_summary="No speech content was detected in the recording.",
            detailed_summary="No speech content was detected in the recording.",
            key_points=[],
            model_used="none",
        )

    formatted_lines = [f"{spk}: {txt.strip()}" for spk, txt in speaker_segments if txt.strip()]
    full_dialogue = "\n".join(formatted_lines)
    tokenizer, model, model_name = _get_summarizer()

    chunks = _chunk_text_by_words(full_dialogue, max_words=420, overlap_words=35)
    chunk_summaries: List[str] = []
    for chunk in chunks:
        s = _generate_summary_text(chunk, tokenizer, model, max_length=150, min_length=35)
        if s:
            chunk_summaries.append(s)

    detailed_summary = " ".join(chunk_summaries).strip()
    if len(chunk_summaries) > 1:
        concise_summary = _generate_summary_text(
            detailed_summary, tokenizer, model, max_length=110, min_length=30
        )
    else:
        concise_summary = _generate_summary_text(
            full_dialogue, tokenizer, model, max_length=95, min_length=25
        )

    key_points = _extract_key_points(speaker_segments, top_k=6)

    return SummarizationOutput(
        concise_summary=concise_summary or detailed_summary,
        detailed_summary=detailed_summary or concise_summary,
        key_points=key_points,
        model_used=model_name,
    )
