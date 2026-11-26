"""End-to-end background meeting processing pipeline with stage progress tracking."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.models import (
    ActionItem,
    Decision,
    Entity,
    Meeting,
    MeetingSummary,
    ProcessingJob,
    Speaker,
    Topic,
    TranscriptSegment,
)
from app.services.audio.preprocessor import preprocess_meeting_audio
from app.services.diarization.diarizer import diarize_and_align
from app.services.nlp.orchestrator import run_nlp_pipeline
from app.services.search.qa_service import index_meeting_in_faiss
from app.services.transcription.whisper_service import transcribe_audio_chunks

logger = get_logger(__name__)


def _update_job_stage(
    db: Session,
    job: ProcessingJob,
    stage: str,
    progress: int,
    stage_status: str = "running",
    note: str | None = None,
) -> None:
    details = dict(job.stage_details or {})
    entry: Dict[str, str] = {"status": stage_status}
    if note:
        entry["note"] = note
    details[stage] = entry
    job.current_stage = stage
    job.progress_percent = progress
    job.stage_details = details
    db.commit()


def _clear_previous_derived_results(db: Session, meeting_id: str) -> None:
    """Ensure idempotent re-processing by clearing previous derived tables for the meeting."""
    db.query(TranscriptSegment).filter(TranscriptSegment.meeting_id == meeting_id).delete()
    db.query(Speaker).filter(Speaker.meeting_id == meeting_id).delete()
    db.query(MeetingSummary).filter(MeetingSummary.meeting_id == meeting_id).delete()
    db.query(Decision).filter(Decision.meeting_id == meeting_id).delete()
    db.query(Topic).filter(Topic.meeting_id == meeting_id).delete()
    db.query(Entity).filter(Entity.meeting_id == meeting_id).delete()
    db.query(ActionItem).filter(
        ActionItem.meeting_id == meeting_id,
        ActionItem.source_segment_id.isnot(None),
    ).delete()
    db.commit()


def execute_meeting_pipeline(meeting_id: str, job_id: str, db: Session) -> None:
    """
    Execute all meeting processing stages and persist outputs to PostgreSQL/SQLite + FAISS.
    Stages:
      1. audio_preprocessing (10% -> 25%)
      2. transcription (25% -> 50%)
      3. diarization (50% -> 65%)
      4. nlp_processing (65% -> 90%)
      5. indexing (90% -> 100%)
    """
    settings = get_settings()
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()

    if not meeting or not job:
        logger.error("Meeting (%s) or ProcessingJob (%s) not found.", meeting_id, job_id)
        return

    if not meeting.audio_file:
        job.status = "failed"
        job.current_stage = "failed"
        job.error_message = "No uploaded audio file associated with this meeting."
        meeting.status = "failed"
        meeting.error_message = job.error_message
        db.commit()
        return

    try:
        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        job.error_message = None
        meeting.status = "processing"
        meeting.error_message = None
        db.commit()

        _clear_previous_derived_results(db, meeting.id)

        # STAGE 1: Audio Preprocessing
        _update_job_stage(db, job, "audio_preprocessing", 10, "running")
        raw_path = Path(meeting.audio_file.file_path)
        meeting_dir = settings.upload_path / meeting.id
        preprocessed = preprocess_meeting_audio(raw_path, meeting_dir)

        meeting.audio_file.processed_audio_path = str(preprocessed.normalized_wav_path)
        meeting.audio_file.sample_rate = preprocessed.sample_rate
        meeting.audio_file.channels = preprocessed.channels
        meeting.audio_file.duration_seconds = round(preprocessed.duration_seconds, 2)
        meeting.duration_seconds = round(preprocessed.duration_seconds, 2)
        _update_job_stage(
            db,
            job,
            "audio_preprocessing",
            25,
            "completed",
            note=f"{preprocessed.duration_seconds:.1f}s @ {preprocessed.sample_rate}Hz",
        )

        # STAGE 2: Speech-to-Text
        _update_job_stage(db, job, "transcription", 30, "running")
        transcription = transcribe_audio_chunks(preprocessed.chunks)
        meeting.language = transcription.language
        _update_job_stage(
            db,
            job,
            "transcription",
            50,
            "completed",
            note=f"lang={transcription.language}, segments={len(transcription.segments)}",
        )

        # STAGE 3: Speaker Diarization
        _update_job_stage(db, job, "diarization", 55, "running")
        aligned, speaker_stats_list, diar_mode = diarize_and_align(
            preprocessed.normalized_wav_path,
            transcription.segments,
        )

        speaker_records: Dict[str, Speaker] = {}
        for sp_stat in speaker_stats_list:
            sp_row = Speaker(
                meeting_id=meeting.id,
                speaker_label=sp_stat.speaker_label,
                color=sp_stat.color,
                total_speaking_time=sp_stat.total_speaking_time,
                speaking_percentage=sp_stat.speaking_percentage,
                segment_count=sp_stat.segment_count,
                word_count=sp_stat.word_count,
            )
            db.add(sp_row)
            db.flush()
            speaker_records[sp_stat.speaker_label] = sp_row

        meeting.speaker_count = len(speaker_records)
        _update_job_stage(
            db,
            job,
            "diarization",
            65,
            "completed",
            note=f"{len(speaker_records)} speakers via {diar_mode}",
        )

        # STAGE 4: NLP Pipeline
        _update_job_stage(db, job, "nlp_processing", 70, "running")
        nlp_input = [
            (seg.segment_index, spk_label, seg.start_time, seg.end_time, seg.text)
            for seg, spk_label in aligned
        ]
        nlp_bundle = run_nlp_pipeline(nlp_input)

        # Persist transcript segments with sentiment scores
        seg_id_by_index: Dict[int, str] = {}
        for idx, (seg, spk_label) in enumerate(aligned):
            sent = (
                nlp_bundle.sentiment_per_segment[idx]
                if idx < len(nlp_bundle.sentiment_per_segment)
                else None
            )
            sp_obj = speaker_records.get(spk_label)
            seg_row = TranscriptSegment(
                meeting_id=meeting.id,
                speaker_id=sp_obj.id if sp_obj else None,
                speaker_label=spk_label,
                segment_index=seg.segment_index,
                start_time=seg.start_time,
                end_time=seg.end_time,
                text=seg.text,
                original_text=seg.text,
                is_edited=False,
                confidence=seg.confidence,
                sentiment_label=sent.label if sent else "neutral",
                sentiment_score=sent.score if sent else None,
                word_timestamps=seg.word_timestamps,
            )
            db.add(seg_row)
            db.flush()
            seg_id_by_index[seg.segment_index] = seg_row.id

        # Persist summary
        db.add(
            MeetingSummary(
                meeting_id=meeting.id,
                concise_summary=nlp_bundle.summary.concise_summary,
                detailed_summary=nlp_bundle.summary.detailed_summary,
                key_points=nlp_bundle.summary.key_points,
                keywords=nlp_bundle.keywords,
                overall_sentiment=nlp_bundle.overall_sentiment,
                sentiment_breakdown=nlp_bundle.sentiment_breakdown,
                model_used=nlp_bundle.summary.model_used,
            )
        )

        # Persist decisions
        for dec in nlp_bundle.decisions:
            db.add(
                Decision(
                    meeting_id=meeting.id,
                    decision_text=dec.decision_text,
                    context=dec.context,
                    timestamp_seconds=dec.timestamp_seconds,
                    speaker_label=dec.speaker_label,
                    confidence=dec.confidence,
                )
            )

        # Persist topics
        for top in nlp_bundle.topics:
            db.add(
                Topic(
                    meeting_id=meeting.id,
                    topic_index=top.topic_index,
                    name=top.name,
                    keywords=top.keywords,
                    relevance_score=top.relevance_score,
                    segment_count=top.segment_count,
                    start_time=top.start_time,
                    end_time=top.end_time,
                )
            )

        # Persist entities
        for ent in nlp_bundle.entities:
            db.add(
                Entity(
                    meeting_id=meeting.id,
                    text=ent.text,
                    label=ent.label,
                    mention_count=ent.mention_count,
                    first_timestamp=ent.first_timestamp,
                )
            )

        # Persist action items
        for item in nlp_bundle.action_items:
            db.add(
                ActionItem(
                    meeting_id=meeting.id,
                    user_id=meeting.user_id,
                    title=item.title,
                    description=item.description,
                    assigned_to=item.assigned_to,
                    deadline=item.deadline,
                    priority=item.priority,
                    status="pending",
                    related_discussion=item.related_discussion,
                    timestamp_seconds=item.timestamp_seconds,
                    source_segment_id=seg_id_by_index.get(item.segment_index),
                )
            )

        db.commit()
        _update_job_stage(db, job, "nlp_processing", 90, "completed")

        # STAGE 5: FAISS Vector Indexing
        _update_job_stage(db, job, "indexing", 92, "running")
        indexed_count = index_meeting_in_faiss(meeting.id, db)
        _update_job_stage(
            db,
            job,
            "indexing",
            100,
            "completed",
            note=f"{indexed_count} chunks indexed",
        )

        job.status = "completed"
        job.current_stage = "completed"
        job.progress_percent = 100
        job.completed_at = datetime.now(timezone.utc)
        meeting.status = "completed"
        db.commit()
        logger.info("Pipeline completed successfully for meeting=%s", meeting_id)

    except Exception as exc:
        logger.exception("Pipeline failed for meeting=%s: %s", meeting_id, exc)
        db.rollback()
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
        err_msg = str(exc)
        if job:
            details = dict(job.stage_details or {})
            details[job.current_stage] = {"status": "failed", "error": err_msg}
            job.stage_details = details
            job.status = "failed"
            job.error_message = err_msg
            job.completed_at = datetime.now(timezone.utc)
        if meeting:
            meeting.status = "failed"
            meeting.error_message = err_msg
        db.commit()
        raise
