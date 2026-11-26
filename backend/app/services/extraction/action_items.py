"""Action item extraction with strict evidence-grounded owner and deadline resolution."""

from dataclasses import dataclass
import re
from typing import List, Optional, Tuple

from app.services.extraction.ner import get_spacy_nlp

COMMITMENT_PATTERNS = [
    re.compile(r"\b(?:I'll|I\s+will|I'm\s+going\s+to|I\s+can)\s+([a-zA-Z].+)", re.I),
    re.compile(r"\b(?:we\s+need\s+to|we\s+should|we\s+must|let's\s+make\s+sure\s+to)\s+(.+)", re.I),
    re.compile(
        r"\b([A-Z][a-z]+)\s+(?:will|should|needs\s+to|is\s+going\s+to|can)\s+([a-zA-Z].+)"
    ),
    re.compile(r"\baction\s+item\s*[:\-]?\s*(.+)", re.I),
    re.compile(r"\b(?:assigned\s+to|responsible\s+for|owner\s+is)\s+(.+)", re.I),
    re.compile(r"\b(?:please|can\s+you|could\s+you)\s+(?:handle|prepare|create|update|send|test|review|fix|write|schedule)\s+(.+)", re.I),
]

NON_ACTION_QUESTIONS = re.compile(r"^(?:what|why|how|when|where|did|do|are|is)\b.*\?$", re.I)

DEADLINE_PATTERNS = [
    re.compile(
        r"\b((?:by|before|until|on|due)\s+(?:next\s+|this\s+)?(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|tomorrow|today|end\s+of\s+(?:the\s+)?(?:day|week|month)|EOD|EOW|\d{1,2}(?:st|nd|rd|th)?(?:\s+[A-Z][a-z]+)?))\b",
        re.I,
    ),
    re.compile(r"\b((?:next|this)\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|week|month))\b", re.I),
]

HIGH_PRIORITY_WORDS = re.compile(
    r"\b(?:urgent|asap|immediately|critical|blocker|high\s+priority|today|eod)\b", re.I
)
LOW_PRIORITY_WORDS = re.compile(r"\b(?:eventually|low\s+priority|when\s+you\s+have\s+time|nice\s+to\s+have)\b", re.I)


@dataclass
class ExtractedActionItem:
    title: str
    description: str
    assigned_to: Optional[str]  # Never invented; None when insufficient evidence
    deadline: Optional[str]  # Never invented; None when not explicitly mentioned
    priority: str
    related_discussion: str
    timestamp_seconds: float
    segment_index: int


def _extract_deadline(sentence: str, nlp) -> Optional[str]:
    for pat in DEADLINE_PATTERNS:
        m = pat.search(sentence)
        if m:
            return m.group(1).strip()

    doc = nlp(sentence)
    for ent in doc.ents:
        if ent.label_ in {"DATE", "TIME"}:
            val = ent.text.strip()
            # Filter vague durations like "a few minutes"
            if len(val) >= 3 and not re.match(r"^(?:a\s+few|some|several)\b", val, re.I):
                return val
    return None


def _extract_owner(sentence: str, speaker_label: str, nlp) -> Optional[str]:
    # 1. Explicit named person before commitment verb: "Sarah will write the tests"
    m = re.match(
        r"^\s*([A-Z][a-z]{1,20})\s+(?:will|should|needs\s+to|is\s+going\s+to|can)\b",
        sentence,
    )
    if m:
        candidate = m.group(1)
        if candidate.lower() not in {"we", "they", "it", "this", "that", "someone", "everyone", "team"}:
            return candidate

    # 2. Check spaCy PERSON entities in task assignment phrases
    doc = nlp(sentence)
    persons = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"]
    if persons:
        return persons[0]

    # 3. Explicit first-person commitment ("I'll ...", "I will ...") attributes to the speaking label
    if re.search(r"\b(?:I'll|I\s+will|I'm\s+going\s+to)\b", sentence, re.I):
        return speaker_label

    # 4. Otherwise do NOT invent an owner
    return None


def _build_concise_title(sentence: str) -> str:
    cleaned = re.sub(
        r"^(?:okay|so|alright|yeah|well|also|and|then)[,\s]+", "", sentence.strip(), flags=re.I
    )
    cleaned = re.sub(r"[.!?]+$", "", cleaned).strip()
    if len(cleaned) <= 85:
        return cleaned[:1].upper() + cleaned[1:] if cleaned else "Follow-up task"
    return cleaned[:82].rsplit(" ", 1)[0] + "..."


def extract_action_items(
    segments: List[Tuple[int, str, float, str]],
) -> List[ExtractedActionItem]:
    """
    Extract grounded action items from transcript segments.
    Input: list of (segment_index, speaker_label, start_time, text).
    """
    if not segments:
        return []

    nlp = get_spacy_nlp()
    items: List[ExtractedActionItem] = []
    seen_titles = set()

    for seg_idx, speaker_label, start_ts, seg_text in segments:
        sentences = re.split(r"(?<=[.!?])\s+", seg_text.strip())
        for sent in sentences:
            s = sent.strip()
            if len(s.split()) < 4:
                continue
            if NON_ACTION_QUESTIONS.match(s):
                continue

            matched = any(pat.search(s) for pat in COMMITMENT_PATTERNS)
            if not matched:
                continue

            owner = _extract_owner(s, speaker_label, nlp)
            deadline = _extract_deadline(s, nlp)

            if HIGH_PRIORITY_WORDS.search(s):
                priority = "high"
            elif LOW_PRIORITY_WORDS.search(s):
                priority = "low"
            else:
                priority = "medium"

            title = _build_concise_title(s)
            key = title.lower()
            if key in seen_titles:
                continue
            seen_titles.add(key)

            items.append(
                ExtractedActionItem(
                    title=title,
                    description=s,
                    assigned_to=owner,
                    deadline=deadline,
                    priority=priority,
                    related_discussion=seg_text.strip(),
                    timestamp_seconds=round(start_ts, 2),
                    segment_index=seg_idx,
                )
            )

    return items[:25]
