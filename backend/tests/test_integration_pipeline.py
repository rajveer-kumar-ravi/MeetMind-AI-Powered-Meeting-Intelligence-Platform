"""End-to-end integration test executing the real ML pipeline on sample_data/sample_meeting.wav."""

from pathlib import Path
import time

from tests.conftest import register_and_login

SAMPLE_WAV = Path(__file__).resolve().parents[2] / "sample_data" / "sample_meeting.wav"


def test_full_end_to_end_pipeline_with_sample_audio(client):
    assert SAMPLE_WAV.exists(), f"Missing sample audio at {SAMPLE_WAV}"
    headers = register_and_login(client, "e2e@example.com", "E2E Engineer")

    # 1. Upload real multi-speaker WAV
    with open(SAMPLE_WAV, "rb") as f:
        up = client.post(
            "/api/meetings/upload",
            headers=headers,
            data={"title": "E2E Sample Architecture Meeting"},
            files={"file": ("sample_meeting.wav", f, "audio/wav")},
        )
    assert up.status_code == 201, up.text
    meeting_id = up.json()["id"]

    # 2. Trigger local background processing (runs in TestClient background tasks)
    proc = client.post(f"/api/meetings/{meeting_id}/process", headers=headers)
    assert proc.status_code == 202, proc.text

    # 3. Poll status until completed (TestClient executes BackgroundTasks before returning,
    #    but we still verify the status endpoint cleanly)
    status_res = client.get(f"/api/meetings/{meeting_id}/status", headers=headers)
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "completed", status_res.json()
    assert status_res.json()["progress_percent"] == 100

    # 4. Verify transcript, speakers, summary, decisions, entities, analytics, action items
    tr = client.get(f"/api/meetings/{meeting_id}/transcript", headers=headers)
    assert tr.status_code == 200
    segments = tr.json()["segments"]
    assert len(segments) >= 3
    full_transcript = " ".join(s["text"].lower() for s in segments)
    assert "postgresql" in full_transcript or "database" in full_transcript

    # Edit first transcript segment
    seg_id = segments[0]["id"]
    edited = client.put(
        f"/api/transcript/{seg_id}",
        headers=headers,
        json={"text": segments[0]["text"] + " (verified)"},
    )
    assert edited.status_code == 200
    assert edited.json()["is_edited"] is True

    # Summary & Insights
    summary = client.get(f"/api/meetings/{meeting_id}/summary", headers=headers)
    assert summary.status_code == 200
    assert len(summary.json()["concise_summary"]) > 15
    assert "methodology_note" in summary.json()["sentiment_breakdown"]

    analytics = client.get(f"/api/meetings/{meeting_id}/analytics", headers=headers)
    assert analytics.status_code == 200
    assert analytics.json()["speaker_count"] >= 2
    assert analytics.json()["duration_seconds"] > 30.0

    # Conversational Semantic Search (FAISS)
    search_res = client.post(
        "/api/search",
        headers=headers,
        json={"query": "What did we decide about the backend architecture and PostgreSQL?", "top_k": 5},
    )
    assert search_res.status_code == 200
    sr = search_res.json()
    assert sr["evidence_found"] is True
    assert len(sr["hits"]) >= 1
    assert sr["hits"][0]["meeting_id"] == meeting_id

    # Negative query with no fabricated answer
    ungrounded = client.post(
        "/api/search",
        headers=headers,
        json={"query": "quantum submarine propulsion torque specifications"},
    )
    assert ungrounded.status_code == 200
    assert ungrounded.json()["evidence_found"] is False
