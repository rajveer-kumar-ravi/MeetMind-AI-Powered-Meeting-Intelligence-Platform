# MeetMind – Intelligent Meeting Understanding System

MeetMind is a production-oriented, end-to-end AI/ML meeting intelligence platform that transforms raw audio and video meeting recordings into timestamped, speaker-attributed transcripts, abstractive and extractive summaries, decisions, topics, named entities, action items, speaker analytics, and evidence-grounded conversational search.

---

## Architecture Overview

```mermaid
flowchart LR
    UI["React 18 + TypeScript + Tailwind UI"] -->|JWT REST API| API["FastAPI Backend"]
    API -->|Normalized ORM Models| DB["PostgreSQL / SQLite"]
    API -->|Enqueue Job| Redis["Redis Broker"]
    Redis --> Worker["Celery Background Worker"]
    Worker --> Audio["FFmpeg + Spectral Denoise (16kHz Mono WAV)"]
    Audio --> STT["faster-whisper ASR (int8 CPU / GPU)"]
    Audio --> Diar["pyannote.audio / Cosine MFCC Clustering"]
    STT --> Align["Temporal Overlap Alignment"]
    Diar --> Align
    Align --> NLP["NLP Engine: T5/BART + RoBERTa + spaCy + BERTopic"]
    NLP --> DB
    NLP --> Emb["SentenceTransformers (all-MiniLM-L6-v2)"]
    Emb --> FAISS["FAISS IndexFlatIP Vector Store"]
    UI -->|Ask Meeting Query| API
    API -->|Cosine Retrieval + Grounded Citations| FAISS
```

Detailed documentation:
- [System Architecture](docs/ARCHITECTURE.md)
- [REST API Reference](docs/API.md)
- [Developer Setup Guide](docs/SETUP.md)
- [Vercel & Render Deployment Guide](docs/DEPLOY.md)
- [Public Datasets & Sample Audio](sample_data/DATASETS.md)
- [Quantitative Evaluation Report](ml/evaluation/EVALUATION_REPORT.md)

---

## Core Capabilities

1. **Multi-Format Media Upload & Preprocessing**: Accepts `MP3`, `WAV`, `M4A`, `MP4`, and `WEBM` (validated by extension, MIME type, magic bytes, and size limits), extracts audio via FFmpeg, applies EBU R128 loudness normalization, resamples to 16 kHz mono WAV, performs spectral noise reduction, and segments long recordings.
2. **Local Speech-to-Text (`faster-whisper`)**: Produces timestamped segments, word-level timestamps, automatic language detection, and confidence scores.
3. **Speaker Diarization (`pyannote.audio` + Acoustic Fallback)**: Uses `pyannote/speaker-diarization-3.1` when `HF_TOKEN` is configured, and automatically falls back to L2-normalized MFCC + spectral centroid `AgglomerativeClustering` (cosine metric) when running without an HF token. Uses `Speaker 1`, `Speaker 2`, ... labels and lets users manually assign real names.
4. **Modular Open-Source NLP Pipeline**:
   - **Summarization**: Concise summary, detailed summary, and embedding-centrality key discussion points.
   - **Named Entity Recognition**: `spaCy` (`en_core_web_sm`) augmented with a technical domain `EntityRuler` (`TECH`, `PERSON`, `ORG`, `DATE`, `TIME`, `GPE`, `LOC`, `PRODUCT`).
   - **Topic Modeling**: `BERTopic` with SentenceTransformer embeddings and adaptive small-sample dimensionality reduction/clustering.
   - **Sentiment Analysis**: `cardiffnlp/twitter-roberta-base-sentiment-latest` segment polarity (`positive`, `neutral`, `negative`), explicitly distinguishing linguistic text tone from speakers' internal emotional states.
   - **Decision & Action Item Extraction**: Grounded extraction of decisions, task descriptions, owners, deadlines, and timestamps without fabricating unstated owners or deadlines.
   - **Keyword Extraction**: N-gram candidate scoring with Maximal Marginal Relevance (MMR).
5. **Conversational Semantic Search (`FAISS` + `SentenceTransformers`)**: Retrieves relevant transcript segments and summaries scoped strictly to the authenticated user's meetings, returning evidence-cited answers with clickable timestamps and zero hallucinated facts.
6. **Interactive SaaS Dashboard (React + TypeScript + Tailwind + Recharts)**:
   - Light & Dark themes
   - Interactive audio-synced Transcript Viewer (click segment to seek audio, inline manual transcript corrections, speaker label assignment)
   - Recharts Speaker Participation Analytics (speaking time, share %, segment breakdown, participation timeline, sentiment distribution)
   - Full Action Item Task Manager & Background Pipeline Monitor

---

## Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React, Axios, Vitest + React Testing Library
- **Backend**: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL (with SQLite standalone support), Celery, Redis, JWT (`python-jose`), `bcrypt`
- **AI/ML/NLP**: `faster-whisper`, `pyannote.audio`, `transformers` (BART / Flan-T5 / RoBERTa), `spacy`, `bertopic`, `sentence-transformers`, `faiss-cpu`, `scikit-learn`, `noisereduce`, `imageio-ffmpeg`, `torch`
- **Infrastructure**: Docker, Docker Compose, Nginx

---

## Quick Start

### Option 1: Docker Compose (Recommended for Production Stack)
```bash
cd meetmind
cp .env.example .env
docker-compose up --build
```
- Frontend UI: `http://localhost:3000`
- Backend API & Swagger Docs: `http://localhost:8000/docs`

### Option 2: Local Standalone Setup (macOS / Linux)
```bash
# 1. Backend virtual environment
cd meetmind/backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm

# 2. Configure environment
cd ..
cp .env.example .env
# Edit .env for local standalone mode if Postgres/Redis are not running:
# DATABASE_URL=sqlite:///./meetmind.db
# PROCESSING_MODE=local

# 3. Pre-download open-source AI/ML models (~2.5 GB)
backend/.venv/bin/python ml/models/download_models.py

# 4. Run database migrations & start FastAPI
cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 5. Start React frontend (in a second terminal)
cd meetmind/frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Example End-to-End Workflow

1. Register or sign in on `/auth`.
2. Go to **Upload Meeting** (`/upload`) and upload `sample_data/sample_meeting.wav` (42.9s, 3 speakers).
3. Monitor progress in **Processing Queue** (`/processing`) across Audio Preprocessing -> Whisper ASR -> Diarization -> NLP -> FAISS Indexing.
4. Open the meeting workspace (`/meetings/{id}`):
   - **Transcript**: Click any segment to jump audio playback to that timestamp, search text, rename `Speaker 1`..`Speaker 3`, or edit transcript corrections.
   - **Summary**: Inspect concise/detailed summaries, key points, decisions, BERTopic clusters, NER entities, keywords, and sentiment breakdown.
   - **Action Items**: Review extracted tasks, update statuses (`pending` -> `in_progress` -> `completed`), edit owners/deadlines, or add new tasks.
   - **Analytics**: View speaking time, share %, and timeline participation charts.
   - **Ask Meeting**: Query `"What did we decide about PostgreSQL?"` and click retrieved timestamp citations.

---

## Testing

### Backend (`pytest`)
```bash
cd meetmind/backend
.venv/bin/pytest -c pytest.ini -v
```
Includes unit tests for JWT auth & cross-user authorization, upload validation, FFmpeg MP4 video-to-audio extraction & segmentation, NER/decision/action-item extraction, FAISS user isolation, Celery task execution, and a full end-to-end integration test on `sample_data/sample_meeting.wav`.

### Frontend (`Vitest` + React Testing Library)
```bash
cd meetmind/frontend
npm test
npm run build
```

---

## Model Evaluation

Run the automated quantitative benchmark:
```bash
meetmind/backend/.venv/bin/python meetmind/ml/evaluation/evaluate.py
```
Outputs `ml/evaluation/EVALUATION_REPORT.md` and `ml/evaluation/EVALUATION_REPORT.json`.

Latest measured results on `sample_data/sample_meeting.wav` (42.91s, 3 speakers) and the 15-utterance sentiment benchmark:
- **Speech Recognition (`faster-whisper base`)**: WER = `0.1262` (RTF `0.08x` on CPU int8)
- **Speaker Diarization (`local_acoustic_clustering`)**: DER = `0.0458` (3/3 speakers detected)
- **Summarization (`philschmid/flan-t5-base-samsum`)**: ROUGE-1 F1 = `0.3947`, ROUGE-2 F1 = `0.1892`, ROUGE-L F1 = `0.3684`
- **NER (`en_core_web_sm` + Tech EntityRuler)**: Precision = `0.4444`, Recall = `0.3636`, F1 = `0.4000` (exact match against reference entities; affected by ASR jargon spelling)
- **Sentiment Classification (`twitter-roberta-base-sentiment-latest`)**: Accuracy = `0.9333`, Macro-F1 = `0.9394`
- **Action Item Extraction**: Task Precision = `0.6667`, Task Recall = `1.0000`, Owner Accuracy = `1.0000`, Deadline Accuracy = `0.5000`

---

## Screenshots

Capture screenshots after running the local dev server (`http://localhost:5173`) and place them under `docs/screenshots/`:
- `docs/screenshots/dashboard.png` — Main Intelligence Dashboard
- `docs/screenshots/transcript_viewer.png` — Audio-Synced Transcript Viewer
- `docs/screenshots/analytics.png` — Speaker Participation Recharts Analytics
- `docs/screenshots/semantic_search.png` — FAISS Conversational Search

---

## Hardware, Authentication & Known Limitations

- **CPU & Memory**: Configured for 8 GB RAM CPU execution (`WHISPER_MODEL_SIZE=base`, `WHISPER_COMPUTE_TYPE=int8`). Larger Whisper models (`medium`/`large-v3`) improve ASR accuracy on accented or domain-heavy jargon (e.g., `"PostgreSQL"`, `"FAISS"`) at higher memory/latency cost.
- **pyannote.audio Authentication**: `pyannote/speaker-diarization-3.1` is a gated Hugging Face model. Accept its terms on Hugging Face and set `HF_TOKEN` in `.env` to enable neural diarization; without `HF_TOKEN`, MeetMind uses local cosine MFCC agglomerative clustering.
- **Overlapping Speech**: Transcript segments align to the dominant overlapping diarized speaker turn; simultaneous crosstalk cannot be separated into dual streams without source separation.
- **Optional LLM Layer**: Conversational search works 100% locally via SentenceTransformers + FAISS extractive evidence grounding. Setting `ENABLE_LLM_ANSWER_SYNTHESIS=true` with `OPENAI_API_KEY` enables optional synthesis over retrieved passages.
