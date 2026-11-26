"""Tests for background job lifecycle, duplicate job prevention, and Celery task configuration."""

import io
import struct
import wave
from unittest.mock import patch

from app.models.models import ProcessingJob
from app.workers.tasks import process_meeting_task
from tests.conftest import register_and_login


def _make_wav() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(struct.pack("<" + "h" * 1600, *([0] * 1600)))
    return buf.getvalue()


def test_duplicate_processing_job_returns_conflict(client, db_session):
    headers = register_and_login(client, "queue@example.com")
    up = client.post(
        "/api/meetings/upload",
        headers=headers,
        data={"title": "Queue Guard Test"},
        files={"file": ("q.wav", _make_wav(), "audio/wav")},
    )
    meeting_id = up.json()["id"]

    # Insert an active running job directly to simulate an in-progress worker
    active = ProcessingJob(
        meeting_id=meeting_id,
        status="running",
        current_stage="transcription",
        progress_percent=35,
    )
    db_session.add(active)
    db_session.commit()

    dup = client.post(f"/api/meetings/{meeting_id}/process", headers=headers)
    assert dup.status_code == 409


def test_celery_task_invokes_pipeline_and_closes_session():
    with patch("app.workers.tasks.execute_meeting_pipeline") as mock_exec, patch(
        "app.workers.tasks.SessionLocal"
    ) as mock_session_cls:
        mock_db = mock_session_cls.return_value
        res = process_meeting_task.run("meeting-123", "job-456")
        mock_exec.assert_called_once_with(
            meeting_id="meeting-123", job_id="job-456", db=mock_db
        )
        mock_db.close.assert_called_once()
        assert res["status"] == "completed"
