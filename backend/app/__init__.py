"""MeetMind backend package initialization with thread-safe ML runtime defaults."""

import os

# Prevent OpenMP/tokenizers thread-pool conflicts across PyTorch, FAISS, CTranslate2, and HuggingFace on macOS/Linux.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
