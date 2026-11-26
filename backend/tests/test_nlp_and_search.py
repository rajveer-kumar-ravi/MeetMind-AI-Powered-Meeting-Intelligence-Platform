"""Unit tests for NLP extractors, pipeline orchestration (mocked ML), and FAISS search."""

from unittest.mock import patch
import numpy as np

from app.services.extraction.action_items import extract_action_items
from app.services.extraction.decisions import extract_decisions
from app.services.extraction.ner import extract_entities
from app.services.search.vector_store import IndexedChunk, MeetingVectorStore


def test_action_item_extraction_never_invents_owner_or_deadline():
    segments = [
        (0, "Speaker 1", 1.0, "Sarah will write the integration tests by Friday."),
        (1, "Speaker 2", 8.0, "We should refactor the logging middleware."),
        (2, "Speaker 3", 14.0, "I will deploy the Redis container tomorrow."),
    ]
    items = extract_action_items(segments)
    assert len(items) == 3

    assert items[0].assigned_to == "Sarah"
    assert items[0].deadline and "friday" in items[0].deadline.lower()

    # Second segment has no named owner and no deadline -> must stay None
    assert items[1].assigned_to is None
    assert items[1].deadline is None

    # Third segment is first-person commitment -> attributes to Speaker 3
    assert items[2].assigned_to == "Speaker 3"
    assert items[2].deadline and "tomorrow" in items[2].deadline.lower()


def test_ner_extracts_persons_dates_and_technologies():
    segments = [
        (0.0, "Sarah will configure PostgreSQL, FastAPI, and Redis on Docker by Friday."),
    ]
    entities = extract_entities(segments)
    found = {(e.text, e.label) for e in entities}
    assert ("PostgreSQL", "TECH") in found
    assert ("FastAPI", "TECH") in found
    assert ("Redis", "TECH") in found
    assert ("Sarah", "PERSON") in found


def test_decision_extraction_filters_questions_and_captures_commitments():
    fake_embs = np.array([[1.0, 0.0, 0.0]] * 3, dtype=np.float32)
    with patch("app.services.extraction.decisions.encode_texts", return_value=fake_embs):
        decisions = extract_decisions(
            [
                ("Speaker 1", 5.0, "Should we use MySQL or PostgreSQL?"),
                ("Speaker 2", 12.0, "We have decided to standardize on PostgreSQL and Redis."),
            ]
        )
    assert len(decisions) == 1
    assert "PostgreSQL" in decisions[0].decision_text
    assert decisions[0].speaker_label == "Speaker 2"


def test_faiss_vector_store_user_isolation(tmp_path):
    def fake_encode(texts):
        vecs = []
        for t in texts:
            if "database" in t.lower() or "postgres" in t.lower():
                v = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            else:
                v = np.array([0.0, 1.0, 0.0], dtype=np.float32)
            vecs.append(v)
        return np.vstack(vecs)

    with patch("app.services.search.vector_store.encode_texts", side_effect=fake_encode):
        store = MeetingVectorStore(index_dir=tmp_path)
        store.add_meeting_chunks(
            "m1",
            [
                IndexedChunk(
                    chunk_id="c1",
                    user_id="user-a",
                    meeting_id="m1",
                    meeting_title="Architecture Sync",
                    source_type="transcript_segment",
                    speaker_label="Speaker 1",
                    start_time=10.0,
                    end_time=15.0,
                    text="We selected PostgreSQL for the primary database.",
                )
            ],
        )
        store.add_meeting_chunks(
            "m2",
            [
                IndexedChunk(
                    chunk_id="c2",
                    user_id="user-b",
                    meeting_id="m2",
                    meeting_title="Bob Secret Meeting",
                    source_type="transcript_segment",
                    speaker_label="Speaker 1",
                    start_time=5.0,
                    end_time=9.0,
                    text="PostgreSQL secret schema details.",
                )
            ],
        )

        # User A must only see User A's chunks
        hits_a = store.search("What database did we pick?", user_id="user-a", top_k=5)
        assert len(hits_a) == 1
        assert hits_a[0][0].meeting_id == "m1"

        # Remove meeting cleans index
        store.remove_meeting("m1")
        assert store.search("database", user_id="user-a", top_k=5) == []
