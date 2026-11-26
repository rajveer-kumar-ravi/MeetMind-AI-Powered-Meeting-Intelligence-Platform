"""Modular NLP orchestrator combining summarization, NER, BERTopic, sentiment, decisions, action items, and keywords."""

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from app.core.logging import get_logger
from app.services.extraction.action_items import ExtractedActionItem, extract_action_items
from app.services.extraction.decisions import ExtractedDecision, extract_decisions
from app.services.extraction.keywords import extract_keywords
from app.services.extraction.ner import ExtractedEntity, extract_entities
from app.services.extraction.sentiment import SentimentResult, analyze_segments_sentiment
from app.services.extraction.topics import ExtractedTopic, extract_topics
from app.services.summarization.summarizer import SummarizationOutput, summarize_meeting

logger = get_logger(__name__)


@dataclass
class NLPAnalysisBundle:
    summary: SummarizationOutput
    sentiment_per_segment: List[SentimentResult]
    overall_sentiment: str
    sentiment_breakdown: Dict[str, Any]
    entities: List[ExtractedEntity]
    topics: List[ExtractedTopic]
    decisions: List[ExtractedDecision]
    action_items: List[ExtractedActionItem]
    keywords: List[Dict[str, Any]]


def run_nlp_pipeline(
    aligned_segments: List[Tuple[int, str, float, float, str]],
) -> NLPAnalysisBundle:
    """
    Execute all NLP extraction modules over speaker-attributed segments.

    Args:
        aligned_segments: list of (segment_index, speaker_label, start_time, end_time, text)
    """
    logger.info("Starting NLP pipeline over %d transcript segments", len(aligned_segments))

    texts = [text for _, _, _, _, text in aligned_segments]
    full_text = " ".join(texts)

    # 1. Segment-level & overall sentiment
    sentiment_results, overall_sentiment, sentiment_breakdown = analyze_segments_sentiment(texts)

    # 2. Summarization + key discussion points
    summary_out = summarize_meeting([(spk, txt) for _, spk, _, _, txt in aligned_segments])

    # 3. Named Entity Recognition (spaCy + domain TECH rules)
    entities = extract_entities([(start, txt) for _, _, start, _, txt in aligned_segments])

    # 4. Topic Modeling (BERTopic)
    topics = extract_topics([(start, end, txt) for _, _, start, end, txt in aligned_segments])

    # 5. Decision Extraction
    decisions = extract_decisions([(spk, start, txt) for _, spk, start, _, txt in aligned_segments])

    # 6. Action Item Extraction
    action_items = extract_action_items(
        [(idx, spk, start, txt) for idx, spk, start, _, txt in aligned_segments]
    )

    # 7. Semantic Keyword Extraction
    keywords = extract_keywords(full_text, top_n=12)

    logger.info(
        "NLP pipeline completed: entities=%d, topics=%d, decisions=%d, action_items=%d, keywords=%d",
        len(entities),
        len(topics),
        len(decisions),
        len(action_items),
        len(keywords),
    )

    return NLPAnalysisBundle(
        summary=summary_out,
        sentiment_per_segment=sentiment_results,
        overall_sentiment=overall_sentiment,
        sentiment_breakdown=sentiment_breakdown,
        entities=entities,
        topics=topics,
        decisions=decisions,
        action_items=action_items,
        keywords=keywords,
    )
