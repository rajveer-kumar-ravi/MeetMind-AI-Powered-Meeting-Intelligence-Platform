"""Explicit decision extraction combining linguistic markers and semantic prototype scoring."""

from dataclasses import dataclass
import re
from typing import List, Optional, Tuple

import numpy as np

from app.services.embeddings.embedder import encode_texts

DECISION_PATTERNS = [
    re.compile(r"\b(?:we|team|everyone)\s+(?:have\s+)?decided\s+(?:to|on|that)\b", re.I),
    re.compile(r"\b(?:it\s+is|that'?s)\s+(?:decided|agreed|settled|approved|finalized)\b", re.I),
    re.compile(r"\blet'?s\s+(?:go\s+with|use|adopt|move\s+forward\s+with|stick\s+with)\b", re.I),
    re.compile(r"\bwe\s+(?:agreed|confirmed|concluded|resolved)\s+(?:to|on|that)\b", re.I),
    re.compile(r"\bdecision\s+(?:is|was)\s+(?:to|that)\b", re.I),
    re.compile(r"\bwe'?ll\s+(?:go\s+with|standardize\s+on|deploy\s+on|use)\b", re.I),
]

NEGATION_OR_SPECULATION = re.compile(
    r"\b(?:haven'?t\s+decided|not\s+decided|undecided|what\s+if|maybe|perhaps|should\s+we|could\s+we)\b|\?$",
    re.I,
)

DECISION_PROTOTYPES = [
    "We have decided to adopt this technical architecture.",
    "The team agreed to proceed with this plan and finalized the choice.",
    "Let's go with this option for the production release.",
]


@dataclass
class ExtractedDecision:
    decision_text: str
    context: str
    timestamp_seconds: float
    speaker_label: str
    confidence: float


def extract_decisions(
    segments: List[Tuple[str, float, str]],
) -> List[ExtractedDecision]:
    """
    Identify explicit decisions from timestamped speaker segments.
    Input: list of (speaker_label, start_time, text).
    """
    if not segments:
        return []

    proto_embs = encode_texts(DECISION_PROTOTYPES)
    proto_mean = np.mean(proto_embs, axis=0)
    norm = np.linalg.norm(proto_mean)
    if norm > 0:
        proto_mean = proto_mean / norm

    candidate_sentences: List[Tuple[str, float, str, str, float]] = []

    for spk, ts, seg_text in segments:
        sentences = re.split(r"(?<=[.!?])\s+", seg_text.strip())
        for sent in sentences:
            cleaned = sent.strip()
            if len(cleaned.split()) < 5:
                continue
            if NEGATION_OR_SPECULATION.search(cleaned):
                continue

            pattern_hits = sum(1 for pat in DECISION_PATTERNS if pat.search(cleaned))
            if pattern_hits > 0:
                candidate_sentences.append((spk, ts, cleaned, seg_text.strip(), float(pattern_hits)))

    if not candidate_sentences:
        return []

    sent_embs = encode_texts([c[2] for c in candidate_sentences])
    decisions: List[ExtractedDecision] = []
    seen = set()

    for idx, (spk, ts, sent, ctx, hits) in enumerate(candidate_sentences):
        sim = float(np.dot(sent_embs[idx], proto_mean))
        confidence = round(min(0.98, max(0.55, 0.55 + 0.15 * hits + 0.25 * max(0.0, sim))), 3)
        norm_key = sent.lower()
        if norm_key in seen:
            continue
        seen.add(norm_key)
        decisions.append(
            ExtractedDecision(
                decision_text=sent,
                context=ctx,
                timestamp_seconds=round(ts, 2),
                speaker_label=spk,
                confidence=confidence,
            )
        )

    return decisions[:20]
