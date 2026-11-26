"""Tests for secure meeting upload validation, speaker renaming, and action item CRUD."""

import io
import struct
import wave

from tests.conftest import register_and_login


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(struct.pack("<" + "h" * 3200, *([0] * 3200)))
    return buf.getvalue()


def test_upload_validation_rejects_invalid_and_spoofed_files(client):
    headers = register_and_login(client, "uploader@example.com")

    # Unsupported extension
    bad_ext = client.post(
        "/api/meetings/upload",
        headers=headers,
        data={"title": "Invalid File"},
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_ext.status_code == 422

    # Spoofed extension (text disguised as .wav)
    spoof = client.post(
        "/api/meetings/upload",
        headers=headers,
        data={"title": "Spoofed WAV"},
        files={"file": ("fake.wav", b"NOT_A_RIFF_HEADER_12345", "audio/wav")},
    )
    assert spoof.status_code == 422


def test_action_items_crud_and_dashboard_stats(client):
    headers = register_and_login(client, "pm@example.com", "Product Manager")

    up = client.post(
        "/api/meetings/upload",
        headers=headers,
        data={"title": "Sprint Planning"},
        files={"file": ("sprint.wav", _make_wav_bytes(), "audio/wav")},
    )
    assert up.status_code == 201
    meeting_id = up.json()["id"]

    # Create action item
    create_resp = client.post(
        "/api/action-items",
        headers=headers,
        json={
            "meeting_id": meeting_id,
            "title": "Verify PostgreSQL migrations",
            "description": "Run alembic upgrade head in staging",
            "assigned_to": "Alex",
            "deadline": "Friday",
            "priority": "high",
        },
    )
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]

    # List & filter
    listed = client.get("/api/action-items", headers=headers, params={"status": "pending"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # Update status
    upd = client.put(
        f"/api/action-items/{task_id}",
        headers=headers,
        json={"status": "completed"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "completed"

    # Dashboard stats reflect meeting & task counts
    stats = client.get("/api/meetings/dashboard/stats", headers=headers)
    assert stats.status_code == 200
    s = stats.json()
    assert s["total_meetings"] == 1
    assert s["total_action_items"] == 1
    assert s["completed_action_items"] == 1

    # Delete task & meeting
    assert client.delete(f"/api/action-items/{task_id}", headers=headers).status_code == 204
    assert client.delete(f"/api/meetings/{meeting_id}", headers=headers).status_code == 204
    assert client.get(f"/api/meetings/{meeting_id}", headers=headers).status_code == 404


def test_ffmpeg_video_to_audio_extraction_and_segmentation(tmp_path):
    import subprocess
    import numpy as np
    import soundfile as sf
    from app.services.audio.preprocessor import extract_and_normalize_audio, resolve_ffmpeg_executable

    ffmpeg_bin = resolve_ffmpeg_executable()
    src_wav = tmp_path / "tone.wav"
    mp4_file = tmp_path / "meeting_video.mp4"

    sr = 22050
    t = np.linspace(0, 2.5, int(sr * 2.5), endpoint=False, dtype=np.float32)
    wave_data = 0.25 * np.sin(2 * np.pi * 440.0 * t)
    sf.write(str(src_wav), wave_data, sr)

    # Mux a synthetic silent video stream + audio stream into .mp4
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=160x120:d=2.5",
            "-i",
            str(src_wav),
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4_file),
        ],
        check=True,
        capture_output=True,
    )

    prep = extract_and_normalize_audio(
        input_path=mp4_file,
        output_dir=tmp_path / "out",
        target_sample_rate=16000,
        enable_noise_reduction=True,
        segment_duration_sec=1,
    )
    assert prep.sample_rate == 16000
    assert prep.channels == 1
    assert prep.duration_seconds >= 2.0
    assert len(prep.chunks) >= 2
    assert prep.normalized_wav_path.exists()

