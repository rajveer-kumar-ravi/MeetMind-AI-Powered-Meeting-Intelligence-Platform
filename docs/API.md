# MeetMind REST API Reference

Base URL: `http://localhost:8000/api`  
Interactive OpenAPI / Swagger UI: `http://localhost:8000/docs`

All endpoints except `/api/health`, `/api/auth/register`, and `/api/auth/login` require `Authorization: Bearer <jwt_token>`.

## Authentication
- `POST /api/auth/register` — Register a new user account (`email`, `full_name`, `password`) and return JWT token.
- `POST /api/auth/login` — Authenticate and receive JWT access token.
- `GET /api/auth/me` — Fetch current authenticated user profile.
- `PUT /api/auth/me` — Update `full_name` and user `preferences`.

## Meetings & Dashboard
- `GET /api/meetings/dashboard/stats` — KPI counts, recorded hours, recent meetings, and aggregate speaker participation.
- `POST /api/meetings/upload` — Multipart upload (`file`, `title`, optional `description`, `meeting_date`).
- `GET /api/meetings` — List user-owned meetings (`?status=...&q=...`).
- `GET /api/meetings/{meeting_id}` — Fetch meeting details, audio metadata, speakers, and latest job.
- `GET /api/meetings/{meeting_id}/audio` — Stream meeting audio for interactive transcript playback.
- `PUT /api/meetings/{meeting_id}/speakers/{speaker_id}` — Assign custom `display_name` to a detected speaker label.
- `DELETE /api/meetings/{meeting_id}` — Delete meeting, DB rows, FAISS vectors, and stored media files.

## Background Processing
- `POST /api/meetings/{meeting_id}/process` — Enqueue background pipeline (`202 Accepted`; `409 Conflict` if already active).
- `GET /api/meetings/{meeting_id}/status` — Poll job progress (`0-100%`), current stage, stage breakdown, and errors.

## Transcript
- `GET /api/meetings/{meeting_id}/transcript` — Fetch ordered transcript segments (`?q=...&speaker=...`).
- `PUT /api/transcript/{segment_id}` — Manually correct segment `text` or `speaker_label` while preserving `original_text`.

## NLP Insights & Analytics
- `GET /api/meetings/{meeting_id}/summary` — Concise & detailed summaries, key points, keywords, and sentiment breakdown.
- `GET /api/meetings/{meeting_id}/decisions` — Extracted decisions with timestamps and speakers.
- `GET /api/meetings/{meeting_id}/topics` — BERTopic clusters and keywords.
- `GET /api/meetings/{meeting_id}/entities` — Extracted NER entities (`PERSON`, `ORG`, `TECH`, `DATE`, etc.).
- `GET /api/meetings/{meeting_id}/analytics` — Per-speaker speaking time, share %, word counts, and participation timeline buckets.

## Action Items
- `GET /api/action-items` — List tasks (`?meeting_id=...&status=...&priority=...&q=...`).
- `POST /api/action-items` — Create manual action item.
- `PUT /api/action-items/{task_id}` — Update task fields, priority, or status (`pending`, `in_progress`, `completed`).
- `DELETE /api/action-items/{task_id}` — Delete action item.

## Conversational Semantic Search
- `POST /api/search` — Semantic search (`query`, optional `meeting_id`, `top_k`) returning evidence-grounded answer and cited passages.
