"""Persistent FAISS vector index and metadata store for meeting semantic search."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import threading
from typing import List, Optional, Tuple

import faiss
import numpy as np

try:
    faiss.omp_set_num_threads(1)
except Exception:
    pass

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.embeddings.embedder import encode_texts

logger = get_logger(__name__)


@dataclass
class IndexedChunk:
    chunk_id: str
    user_id: str
    meeting_id: str
    meeting_title: str
    source_type: str  # "transcript_segment" or "summary"
    speaker_label: Optional[str]
    start_time: Optional[float]
    end_time: Optional[float]
    text: str


class MeetingVectorStore:
    """Thread-safe FAISS IndexFlatIP store with persistent disk serialization."""

    def __init__(self, index_dir: Optional[Path] = None):
        settings = get_settings()
        self.index_dir = index_dir or settings.faiss_path
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.index_file = self.index_dir / "meetmind.faiss"
        self.meta_file = self.index_dir / "metadata.json"
        self._lock = threading.RLock()
        self._index: Optional[faiss.IndexFlatIP] = None
        self._metadata: List[IndexedChunk] = []
        self._dim: Optional[int] = None
        self._load()

    def _load(self) -> None:
        with self._lock:
            if self.index_file.exists() and self.meta_file.exists():
                try:
                    self._index = faiss.read_index(str(self.index_file))
                    raw = json.loads(self.meta_file.read_text(encoding="utf-8"))
                    self._metadata = [IndexedChunk(**item) for item in raw]
                    self._dim = self._index.d
                    return
                except Exception as exc:
                    logger.warning("Failed to load FAISS index (%s); starting fresh.", exc)
            self._index = None
            self._metadata = []
            self._dim = None

    def _save(self) -> None:
        with self._lock:
            if self._index is not None:
                faiss.write_index(self._index, str(self.index_file))
            elif self.index_file.exists():
                self.index_file.unlink(missing_ok=True)

            self.meta_file.write_text(
                json.dumps([asdict(m) for m in self._metadata], indent=2),
                encoding="utf-8",
            )

    def _rebuild_from_kept(self, kept: List[IndexedChunk]) -> None:
        self._metadata = []
        self._index = None
        if kept:
            vectors = encode_texts([c.text for c in kept])
            self._dim = int(vectors.shape[1])
            self._index = faiss.IndexFlatIP(self._dim)
            self._index.add(vectors)
            self._metadata = kept
        self._save()

    def add_meeting_chunks(self, meeting_id: str, chunks: List[IndexedChunk]) -> int:
        """Replace any existing chunks for meeting_id and index new chunks into FAISS."""
        with self._lock:
            kept = [c for c in self._metadata if c.meeting_id != meeting_id]
            combined = kept + chunks
            if not chunks:
                self._rebuild_from_kept(kept)
                return 0

            if len(kept) != len(self._metadata) or self._index is None:
                self._rebuild_from_kept(combined)
            else:
                vectors = encode_texts([c.text for c in chunks])
                if self._index is None:
                    self._dim = int(vectors.shape[1])
                    self._index = faiss.IndexFlatIP(self._dim)
                self._index.add(vectors)
                self._metadata.extend(chunks)
                self._save()
            return len(chunks)

    def remove_meeting(self, meeting_id: str) -> None:
        with self._lock:
            kept = [c for c in self._metadata if c.meeting_id != meeting_id]
            if len(kept) != len(self._metadata):
                self._rebuild_from_kept(kept)

    def search(
        self,
        query: str,
        user_id: str,
        meeting_id: Optional[str] = None,
        top_k: int = 5,
    ) -> List[Tuple[IndexedChunk, float]]:
        """Semantic cosine similarity search scoped strictly to user_id (and optional meeting_id)."""
        with self._lock:
            if self._index is None or self._index.ntotal == 0:
                return []

            q_vec = encode_texts([query])
            fetch_k = min(self._index.ntotal, max(top_k * 8, 50))
            scores, indices = self._index.search(q_vec, fetch_k)

            results: List[Tuple[IndexedChunk, float]] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(self._metadata):
                    continue
                chunk = self._metadata[idx]
                if chunk.user_id != user_id:
                    continue
                if meeting_id and chunk.meeting_id != meeting_id:
                    continue
                results.append((chunk, float(score)))
                if len(results) >= top_k:
                    break
            return results


_store_instance: Optional[MeetingVectorStore] = None
_store_lock = threading.Lock()


def get_vector_store() -> MeetingVectorStore:
    global _store_instance
    with _store_lock:
        if _store_instance is None:
            _store_instance = MeetingVectorStore()
    return _store_instance
