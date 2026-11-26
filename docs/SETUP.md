# Developer Setup Guide

## Hardware & Memory Requirements
- **Minimum**: 8 GB RAM, 4 CPU cores, ~4 GB free disk space for Python packages and open-source Hugging Face models (`faster-whisper base`, `distilbart-cnn-12-6`, `twitter-roberta-base-sentiment-latest`, `all-MiniLM-L6-v2`, `en_core_web_sm`).
- **GPU (Optional)**: NVIDIA CUDA GPU accelerates Whisper and BART inference; CPU with `int8` quantization (`WHISPER_COMPUTE_TYPE=int8`) runs reliably out of the box on macOS Apple Silicon and standard Linux CPUs.

## Option A: Local Standalone Development (No Docker Required)

1. **Backend Setup**
```bash
cd meetmind/backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

2. **Configure Environment**
```bash
cd meetmind
cp .env.example .env
# For local standalone dev without PostgreSQL/Celery running separately:
# Set DATABASE_URL=sqlite:///./meetmind.db
# Set PROCESSING_MODE=local
```

3. **Pre-cache Models (Recommended)**
```bash
meetmind/backend/.venv/bin/python meetmind/ml/models/download_models.py
```

4. **Run Migrations & Start Backend**
```bash
cd meetmind/backend
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

5. **(Optional) Start Redis + Celery Worker**
If using `PROCESSING_MODE=celery`:
```bash
redis-server
celery -A app.workers.celery_app worker --loglevel=info
```

6. **Start Frontend**
```bash
cd meetmind/frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

## Option B: Docker Compose (PostgreSQL + Redis + Celery + FastAPI + Nginx)
```bash
cd meetmind
docker compose up --build
```
Open `http://localhost:3000`.
