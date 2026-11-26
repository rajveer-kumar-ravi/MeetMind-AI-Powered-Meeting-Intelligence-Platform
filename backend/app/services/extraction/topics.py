"""Topic modeling service using BERTopic + SentenceTransformer embeddings."""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.feature_extraction.text import CountVectorizer

from app.core.logging import get_logger
from app.services.embeddings.embedder import get_sentence_transformer

logger = get_logger(__name__)


@dataclass
class ExtractedTopic:
    topic_index: int
    name: str
    keywords: List[str]
    relevance_score: float
    segment_count: int
    start_time: Optional[float]
    end_time: Optional[float]


def extract_topics(
    segments: List[Tuple[float, float, str]],
    max_topics: int = 6,
) -> List[ExtractedTopic]:
    """
    Identify major discussion topics using BERTopic.
    Uses adaptive dimensionality reduction & clustering for shorter meetings so BERTopic
    operates reliably across both short standups and long multi-topic meetings.
    """
    docs = [txt.strip() for _, _, txt in segments if len(txt.strip().split()) >= 4]
    valid_spans = [(s, e, txt.strip()) for s, e, txt in segments if len(txt.strip().split()) >= 4]

    if not docs:
        return []

    if len(docs) < 3:
        # Single consolidated topic via TF-IDF keywords when fewer than 3 substantial utterances
        vec = CountVectorizer(stop_words="english", ngram_range=(1, 2), max_features=5)
        try:
            mat = vec.fit_transform(docs)
            words = list(vec.get_feature_names_out())
        except ValueError:
            words = []
        if not words:
            return []
        return [
            ExtractedTopic(
                topic_index=0,
                name=" / ".join(w.title() for w in words[:3]),
                keywords=words,
                relevance_score=1.0,
                segment_count=len(docs),
                start_time=round(valid_spans[0][0], 2),
                end_time=round(valid_spans[-1][1], 2),
            )
        ]

    from bertopic import BERTopic

    embedding_model = get_sentence_transformer()
    n_clusters = min(max_topics, max(2, len(docs) // 3))
    n_components = min(5, max(2, len(docs) - 1))

    # Small-sample safe dimensionality reduction & clustering inside BERTopic
    dim_model = PCA(n_components=n_components)
    cluster_model = KMeans(n_clusters=n_clusters, random_state=42, n_init="auto")
    vectorizer = CountVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1)

    topic_model = BERTopic(
        embedding_model=embedding_model,
        umap_model=dim_model,
        hdbscan_model=cluster_model,
        vectorizer_model=vectorizer,
        top_n_words=5,
        calculate_probabilities=False,
        verbose=False,
    )

    topics_assigned, _ = topic_model.fit_transform(docs)
    topic_info = topic_model.get_topic_info()

    grouped_spans: Dict[int, List[Tuple[float, float]]] = {}
    for t_id, (s_ts, e_ts, _) in zip(topics_assigned, valid_spans):
        grouped_spans.setdefault(int(t_id), []).append((s_ts, e_ts))

    total_docs = float(len(docs))
    extracted: List[ExtractedTopic] = []

    for _, row in topic_info.iterrows():
        t_id = int(row["Topic"])
        if t_id == -1:
            continue
        topic_words_scores = topic_model.get_topic(t_id) or []
        keywords = [w for w, _ in topic_words_scores[:5] if w]
        if not keywords:
            continue
        spans = grouped_spans.get(t_id, [])
        seg_count = len(spans) if spans else int(row.get("Count", 1))
        avg_weight = (
            sum(float(score) for _, score in topic_words_scores[:3]) / max(1, len(topic_words_scores[:3]))
        )
        relevance = round(min(1.0, (seg_count / total_docs) * 0.7 + min(0.3, avg_weight)), 4)

        extracted.append(
            ExtractedTopic(
                topic_index=len(extracted),
                name=" & ".join(k.title() for k in keywords[:3]),
                keywords=keywords,
                relevance_score=relevance,
                segment_count=seg_count,
                start_time=round(min(s for s, _ in spans), 2) if spans else None,
                end_time=round(max(e for _, e in spans), 2) if spans else None,
            )
        )

    extracted.sort(key=lambda t: t.segment_count, reverse=True)
    for idx, t in enumerate(extracted):
        t.topic_index = idx
    return extracted
