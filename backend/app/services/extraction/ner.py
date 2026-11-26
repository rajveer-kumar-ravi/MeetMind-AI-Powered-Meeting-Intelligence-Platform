"""Named Entity Recognition service using spaCy + technical domain EntityRuler."""

from dataclasses import dataclass
import threading
from typing import Dict, List, Optional, Tuple

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_nlp_lock = threading.Lock()
_spacy_nlp = None

TECH_TERMS = [
    "Python", "TypeScript", "JavaScript", "React", "FastAPI", "Django", "Flask",
    "PostgreSQL", "Postgres", "MySQL", "SQLite", "Redis", "Celery", "RabbitMQ",
    "Kafka", "Docker", "Kubernetes", "Terraform", "AWS", "GCP", "Azure",
    "PyTorch", "TensorFlow", "Whisper", "faster-whisper", "pyannote", "spaCy",
    "BERT", "RoBERTa", "BART", "T5", "BERTopic", "FAISS", "Hugging Face",
    "SentenceTransformers", "GraphQL", "REST API", "gRPC", "Nginx", "GitHub",
    "CI/CD", "OAuth", "JWT", "Tailwind CSS", "Vite", "Alembic", "SQLAlchemy",
]

ALLOWED_NER_LABELS = {
    "PERSON", "ORG", "TECH", "DATE", "TIME", "GPE", "LOC", "PRODUCT", "MONEY", "EVENT"
}


@dataclass
class ExtractedEntity:
    text: str
    label: str
    mention_count: int
    first_timestamp: Optional[float]


def get_spacy_nlp():
    global _spacy_nlp
    settings = get_settings()
    with _nlp_lock:
        if _spacy_nlp is None:
            import spacy

            try:
                nlp = spacy.load(settings.SPACY_MODEL)
            except OSError as exc:
                raise RuntimeError(
                    f"spaCy model '{settings.SPACY_MODEL}' is not installed. "
                    f"Run: python -m spacy download {settings.SPACY_MODEL}"
                ) from exc

            if "tech_ruler" not in nlp.pipe_names:
                ruler = nlp.add_pipe("entity_ruler", name="tech_ruler", before="ner")
                patterns = [{"label": "TECH", "pattern": term} for term in TECH_TERMS]
                ruler.add_patterns(patterns)

            _spacy_nlp = nlp
    return _spacy_nlp


def extract_entities(
    timestamped_segments: List[Tuple[float, str]],
) -> List[ExtractedEntity]:
    """Extract and aggregate named entities across meeting transcript segments."""
    if not timestamped_segments:
        return []

    nlp = get_spacy_nlp()
    aggregated: Dict[Tuple[str, str], ExtractedEntity] = {}

    for start_ts, text in timestamped_segments:
        if not text.strip():
            continue
        doc = nlp(text)
        for ent in doc.ents:
            label = ent.label_
            if label not in ALLOWED_NER_LABELS:
                continue
            cleaned = ent.text.strip()
            if len(cleaned) < 2:
                continue
            key = (cleaned.lower(), label)
            if key not in aggregated:
                aggregated[key] = ExtractedEntity(
                    text=cleaned,
                    label=label,
                    mention_count=1,
                    first_timestamp=round(start_ts, 2),
                )
            else:
                aggregated[key].mention_count += 1

    results = sorted(
        aggregated.values(),
        key=lambda e: (e.mention_count, e.label == "TECH", e.label == "PERSON"),
        reverse=True,
    )
    return results[:50]
