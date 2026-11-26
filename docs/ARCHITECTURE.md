# MeetMind System Architecture

## High-Level Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Tailwind UI"] -->|JWT REST API| API["FastAPI Backend"]
    API -->|Metadata & Insights| DB["PostgreSQL / SQLite"]
    API -->|Queue Job| Redis["Redis Broker"]
    Redis --> Worker["Celery Background Worker"]
    Worker --> Audio["FFmpeg + Spectral Denoise (16kHz Mono WAV)"]
    Audio --> STT["faster-whisper ASR"]
    Audio --> Diar["pyannote.audio / MFCC Clustering"]
    STT --> Align["Speaker-Transcript Alignment"]
    Diar --> Align
    Align --> NLP["NLP Engine: BART + RoBERTa + spaCy + BERTopic"]
    NLP --> DB
    NLP --> Embed["SentenceTransformers (all-MiniLM-L6-v2)"]
    Embed --> FAISS["FAISS IndexFlatIP Vector Store"]
    UI -->|Ask Meeting Query| API
    API -->|Cosine Similarity Retrieval| FAISS
```

## Processing Stages
1. **Upload & Validation**: Validates file extension (`.mp3`, `.wav`, `.m4a`, `.mp4`, `.webm`), MIME type, magic bytes, and size limits (`MAX_UPLOAD_SIZE_MB`), storing files inside per-meeting isolated directories with SHA-256 checksums.
2. **Audio Preprocessing**: Extracts audio streams from video/audio containers via FFmpeg, applies EBU R128 loudness normalization (`loudnorm`), resamples to 16 kHz mono PCM WAV, applies optional spectral noise reduction (`noisereduce`), and splits long recordings into memory-safe chunks.
3. **Speech-to-Text**: Runs `faster-whisper` with VAD filtering and word-level timestamps, recording language detection and exponential log-probability segment confidence.
4. **Speaker Diarization**: Uses `pyannote/speaker-diarization-3.1` when `HF_TOKEN` is configured, or falls back to local MFCC + spectral centroid `AgglomerativeClustering` with Silhouette speaker count selection. Labels speakers sequentially (`Speaker 1`, `Speaker 2`, ...) and never infers real identities from audio.
5. **Modular NLP Engine**:
   - **Summarization**: Hierarchical chunk-and-reduce abstractive summarization (`sshleifer/distilbart-cnn-12-6`) + embedding-centrality key discussion points.
   - **Sentiment**: `cardiffnlp/twitter-roberta-base-sentiment-latest` segment polarity (`positive`, `neutral`, `negative`), explicitly documented as lexical tone rather than speaker emotion.
   - **NER**: `spaCy` (`en_core_web_sm`) augmented with a technical domain `EntityRuler` (`TECH`).
   - **Topics**: `BERTopic` with SentenceTransformer embeddings and adaptive PCA + KMeans for short and long meetings.
   - **Decisions & Action Items**: Grounded rule + semantic scoring that preserves `None` / `"Unassigned"` when owners or deadlines lack transcript evidence.
   - **Keywords**: Candidate n-gram selection ranked with Maximal Marginal Relevance (MMR).
6. **Semantic Search & QA**: Indexes transcript segments and summaries into a persistent `FAISS IndexFlatIP` store, strictly filtered by `user_id` (and optional `meeting_id`) and returning evidence-cited answers.
