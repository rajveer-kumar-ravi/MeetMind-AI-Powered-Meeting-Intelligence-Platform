"""Tests for authentication, JWT protection, and cross-user authorization."""

import io
import struct
import wave

from tests.conftest import register_and_login


def _make_tiny_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(struct.pack("<" + "h" * 1600, *([0] * 1600)))
    return buf.getvalue()


def test_register_login_and_me(client):
    reg = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "full_name": "Alice Smith", "password": "Password123!"},
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["email"] == "alice@example.com"
    assert "access_token" in data

    # Duplicate registration blocked
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "full_name": "Alice", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login & /me
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Password123!"},
    )
    assert ok_login.status_code == 200
    token = ok_login.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alice Smith"


def test_cross_user_meeting_authorization(client):
    alice_headers = register_and_login(client, "alice2@example.com", "Alice")
    bob_headers = register_and_login(client, "bob@example.com", "Bob")

    wav_bytes = _make_tiny_wav_bytes()
    upload = client.post(
        "/api/meetings/upload",
        headers=alice_headers,
        data={"title": "Alice Private Sync"},
        files={"file": ("sync.wav", wav_bytes, "audio/wav")},
    )
    assert upload.status_code == 201
    meeting_id = upload.json()["id"]

    # Bob cannot read, process, stream, or delete Alice's meeting
    assert client.get(f"/api/meetings/{meeting_id}", headers=bob_headers).status_code == 403
    assert client.post(f"/api/meetings/{meeting_id}/process", headers=bob_headers).status_code == 403
    assert client.get(f"/api/meetings/{meeting_id}/audio", headers=bob_headers).status_code == 403
    assert client.delete(f"/api/meetings/{meeting_id}", headers=bob_headers).status_code == 403

    # Unauthenticated request rejected
    assert client.get(f"/api/meetings/{meeting_id}").status_code == 401


def test_settings_normalizes_render_postgres_urls():
    from app.core.config import Settings

    s1 = Settings(DATABASE_URL="postgres://user:pass@db.internal:5432/meetmind")
    s2 = Settings(DATABASE_URL="postgresql://user:pass@db.internal:5432/meetmind")
    assert s1.DATABASE_URL == "postgresql+psycopg2://user:pass@db.internal:5432/meetmind"
    assert s2.DATABASE_URL == "postgresql+psycopg2://user:pass@db.internal:5432/meetmind"
