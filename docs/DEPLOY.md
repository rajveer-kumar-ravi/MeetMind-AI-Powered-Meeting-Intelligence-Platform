# Deploying MeetMind on Render (Backend) & Vercel (Frontend)

MeetMind splits cleanly into:
- **Backend API + AI/ML Pipeline + PostgreSQL** on **Render** (`render.yaml` Blueprint)
- **React + TypeScript SPA** on **Vercel** (`frontend/vercel.json`)

---

## 1. Deploy Backend + PostgreSQL on Render

1. Go to [Render Dashboard](https://dashboard.render.com/) -> **New +** -> **Blueprint** (or **Web Service**).
2. Connect your GitHub repository:
   `rajveer-kumar-ravi/MeetMind-AI-Powered-Meeting-Intelligence-Platform`
3. Render automatically detects `render.yaml` at the repo root and provisions:
   - **`meetmind-db`** (Managed PostgreSQL database)
   - **`meetmind-api`** (Python 3.11 FastAPI web service, root directory `backend`)
4. **If deploying manually without Blueprint (`New Web Service`)**:
   - **Root Directory**: `backend`
   - **Runtime**: `Python 3`
   - **Build Command**:
     ```bash
     pip install --upgrade pip && pip install -r requirements.txt && python -m spacy download en_core_web_sm
     ```
   - **Start Command**:
     ```bash
     alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
     ```
   - **Health Check Path**: `/api/health`
   - **Environment Variables**:
     - `PYTHON_VERSION=3.11.11`
     - `DATABASE_URL=<Render Postgres Internal Database URL>` (`postgres://` is automatically converted to `postgresql+psycopg2://`)
     - `SECRET_KEY=<strong random 64-char secret>`
     - `PROCESSING_MODE=local`
     - `CORS_ORIGIN_REGEX=^https://.*\.vercel\.app$`
     - `CORS_ORIGINS=https://<your-custom-domain-if-any>`
     - `OMP_NUM_THREADS=1`
     - `TOKENIZERS_PARALLELISM=false`
     - Optional: `HF_TOKEN=<huggingface_token>` for `pyannote/speaker-diarization-3.1`

> **Important Render Memory & Storage Notes**:
> - **RAM**: Render's Free tier (`512 MB` RAM) is insufficient to hold PyTorch, `faster-whisper`, `flan-t5-base-samsum`, `RoBERTa`, and `SentenceTransformers` simultaneously. Use at least Render **Standard (`2 GB` RAM)** or **Pro (`4 GB` RAM)** for full audio + NLP inference.
> - **Persistent Disk**: Uploaded recordings (`./uploads`) and FAISS indices (`./faiss_indices`) live on local disk unless you attach a Render Persistent Disk mounted at `/opt/render/project/src/backend/data` and point `UPLOAD_DIR` / `FAISS_INDEX_DIR` there.

5. Verify deployment by visiting:
   `https://<your-render-service>.onrender.com/api/health`

---

## 2. Deploy Frontend on Vercel

1. Go to [Vercel Dashboard](https://vercel.com/new) -> **Import Git Repository**.
2. Select `rajveer-kumar-ravi/MeetMind-AI-Powered-Meeting-Intelligence-Platform`.
3. Configure Project Settings:
   - **Framework Preset**: `Vite`
   - **Root Directory**: `frontend`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
4. Add **Environment Variable**:
   - **Name**: `VITE_API_BASE_URL`
   - **Value**: `https://<your-render-service>.onrender.com/api`
5. Click **Deploy**.
6. `frontend/vercel.json` handles React Router SPA fallback rewrites so direct URLs (`/meetings/:id`, `/upload`, `/search`) work on page refresh.

---

## 3. Connect Custom Domain (Optional)
If you attach a custom domain on Vercel (e.g., `https://meetmind.yourdomain.com`), add it to `CORS_ORIGINS` in Render's Environment Variables and redeploy `meetmind-api`.
