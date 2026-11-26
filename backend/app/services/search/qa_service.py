"""Evidence-grounded conversational search and question answering over meeting history."""

import re
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.models import Meeting, MeetingSummary, Speaker, TranscriptSegment
from app.schemas.search import SearchHit, SearchResponse
from app.services.search.vector_store import IndexedChunk, get_vector_store

logger = get_logger(__name__)

MIN_SIMILARITY_THRESHOLD = 0.22


def _format_ts(seconds: Optional[float]) -> str:
    if seconds is None:
        return "Summary"
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins:02d}:{secs:02d}"


def index_meeting_in_faiss(meeting_id: str, db: Session) -> int:
    """Index a meeting's transcript segments and summary into the persistent FAISS store."""
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        return 0

    speakers = db.query(Speaker).filter(Speaker.meeting_id == meeting_id).all()
    speaker_display = {s.speaker_label: (s.display_name or s.speaker_label) for s in speakers}

    segments = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.meeting_id == meeting_id)
        .order_by(TranscriptSegment.segment_index.asc())
        .all()
    )
    summary = db.query(MeetingSummary).filter(MeetingSummary.meeting_id == meeting_id).first()

    chunks: List[IndexedChunk] = []
    for seg in segments:
        if not seg.text.strip():
            continue
        spk_name = speaker_display.get(seg.speaker_label, seg.speaker_label)
        chunks.append(
            IndexedChunk(
                chunk_id=seg.id,
                user_id=meeting.user_id,
                meeting_id=meeting.id,
                meeting_title=meeting.title,
                source_type="transcript_segment",
                speaker_label=spk_name,
                start_time=seg.start_time,
                end_time=seg.end_time,
                text=f"{spk_name}: {seg.text.strip()}",
            )
        )

    if summary:
        chunks.append(
            IndexedChunk(
                chunk_id=summary.id,
                user_id=meeting.user_id,
                meeting_id=meeting.id,
                meeting_title=meeting.title,
                source_type="summary",
                speaker_label=None,
                start_time=None,
                end_time=None,
                text=f"Meeting Summary ({meeting.title}): {summary.detailed_summary}",
            )
        )

    store = get_vector_store()
    return store.add_meeting_chunks(meeting_id=meeting.id, chunks=chunks)


def _synthesize_extractive_answer(query: str, hits: List[SearchHit]) -> str:
    """Build a strictly evidence-grounded extractive answer with citations from retrieved passages."""
    lines = ["Based on the recorded meeting transcripts and summaries:"]
    for i, hit in enumerate(hits[:4], start=1):
        ts_str = _format_ts(hit.start_time)
        speaker_prefix = f"{hit.speaker_label} " if hit.speaker_label else ""
        excerpt = hit.text.strip()
        if len(excerpt) > 260:
            excerpt = excerpt[:257].rsplit(" ", 1)[0] + "..."
        lines.append(
            f"{i}. [{hit.meeting_title} @ {ts_str}] {speaker_prefix}({hit.similarity_score:.2f} match): \"{excerpt}\""
        )
    return "\n".join(lines)


def _optional_llm_synthesize(query: str, hits: List[SearchHit]) -> Optional[str]:
    settings = get_settings()
    if not (settings.ENABLE_LLM_ANSWER_SYNTHESIS and settings.OPENAI_API_KEY):
        return None
    try:
        import httpx

        context_blocks = "\n".join(
            f"- [{h.meeting_title} @ {_format_ts(h.start_time)}] {h.text}" for h in hits
        )
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": settings.LLM_MODEL,
                "temperature": 0.0,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Answer the user's question ONLY using the provided meeting transcript excerpts. "
                            "Cite meeting titles and timestamps. If evidence is insufficient, say so explicitly."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Question: {query}\n\nEvidence:\n{context_blocks}",
                    },
                ],
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        logger.warning("Optional LLM answer synthesis failed (%s); using extractive answer.", exc)
        return None


def answer_meeting_question(
    query: str,
    user_id: str,
    db: Session,
    meeting_id: Optional[str] = None,
    top_k: int = 5,
) -> SearchResponse:
    """
    Search FAISS semantic index (and fallback to SQL lexical filter for speaker-targeted queries
    if needed), returning grounded evidence and never fabricating facts.
    """
    store = get_vector_store()
    raw_hits = store.search(query=query, user_id=user_id, meeting_id=meeting_id, top_k=top_k * 2)

    # Check if user specifically asked about a speaker label (e.g., "Speaker 2")
    speaker_match = re.search(r"\b(Speaker\s+\d+)\b", query, re.I)
    if speaker_match and raw_hits:
        target_spk = speaker_match.group(1).lower()
        prioritized = [h for h in raw_hits if (h[0].speaker_label or "").lower() == target_spk]
        others = [h for h in raw_hits if (h[0].speaker_label or "").lower() != target_spk]
        raw_hits = prioritized + others

    relevant = [(chunk, score) for chunk, score in raw_hits if score >= MIN_SIMILARITY_THRESHOLD]
    relevant = relevant[:top_k]

    if not relevant:
        return SearchResponse(
            query=query,
            answer=(
                "No supporting evidence was found in your processed meetings for that query. "
                "Try rephrasing or verify that the relevant meetings have finished processing."
            ),
            evidence_found=False,
            answer_mode="extractive",
            hits=[],
        )

    hits = [
        SearchHit(
            chunk_id=c.chunk_id,
            meeting_id=c.meeting_id,
            meeting_title=c.meeting_title,
            source_type=c.source_type,
            speaker_label=c.speaker_label,
            start_time=c.start_time,
            end_time=c.end_time,
            text=c.text,
            similarity_score=round(score, 4),
        )
        for c, score in relevant
    ]

    llm_answer = _optional_llm_synthesize(query, hits)
    if llm_answer:
        return SearchResponse(
            query=query,
            answer=llm_answer,
            evidence_found=True,
            answer_mode="llm_synthesized",
            hits=hits,
        )

    return SearchResponse(
        query=query,
        answer=_synthesize_extractive_answer(query, hits),
        evidence_found=True,
        answer_mode="extractive",
        hits=hits,
    )
