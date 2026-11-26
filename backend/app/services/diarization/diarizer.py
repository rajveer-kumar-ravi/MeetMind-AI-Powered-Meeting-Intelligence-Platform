"""Speaker diarization using pyannote.audio with local acoustic clustering fallback."""

from dataclasses import dataclass
from pathlib import Path
import threading
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.fftpack import dct
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler, normalize
import soundfile as sf

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.transcription.whisper_service import TranscribedSegment

logger = get_logger(__name__)

SPEAKER_PALETTE = [
    "#6366f1",  # Indigo
    "#10b981",  # Emerald
    "#f59e0b",  # Amber
    "#ec4899",  # Pink
    "#06b6d4",  # Cyan
    "#8b5cf6",  # Violet
    "#ef4444",  # Red
    "#14b8a6",  # Teal
]

_pyannote_lock = threading.Lock()
_pyannote_pipeline = None


@dataclass
class DiarizationTurn:
    start_time: float
    end_time: float
    raw_speaker: str


@dataclass
class SpeakerStats:
    speaker_label: str
    color: str
    total_speaking_time: float
    speaking_percentage: float
    segment_count: int
    word_count: int


def _get_pyannote_pipeline():
    global _pyannote_pipeline
    settings = get_settings()
    if not settings.HF_TOKEN:
        return None

    with _pyannote_lock:
        if _pyannote_pipeline is None:
            try:
                from pyannote.audio import Pipeline
                import torch

                logger.info("Loading pyannote.audio pipeline: %s", settings.PYANNOTE_MODEL)
                pipeline = Pipeline.from_pretrained(
                    settings.PYANNOTE_MODEL,
                    use_auth_token=settings.HF_TOKEN,
                )
                device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
                pipeline.to(device)
                _pyannote_pipeline = pipeline
            except Exception as exc:
                logger.warning(
                    "Could not load pyannote.audio pipeline (%s). Falling back to local acoustic diarization.",
                    exc,
                )
                return None
    return _pyannote_pipeline


def _compute_mfcc(frame: np.ndarray, sr: int, n_mfcc: int = 13, n_mels: int = 26) -> np.ndarray:
    """Compute lightweight MFCCs using numpy/scipy without requiring librosa."""
    n_fft = min(512, len(frame))
    if n_fft < 64:
        return np.zeros(n_mfcc, dtype=np.float32)

    windowed = frame[:n_fft] * np.hamming(n_fft)
    mag = np.abs(np.fft.rfft(windowed, n=512))
    pow_spec = (mag ** 2) / 512.0

    low_mel = 0.0
    high_mel = 2595.0 * np.log10(1.0 + (sr / 2.0) / 700.0)
    mel_points = np.linspace(low_mel, high_mel, n_mels + 2)
    hz_points = 700.0 * (10.0 ** (mel_points / 2595.0) - 1.0)
    bins = np.floor((512 + 1) * hz_points / sr).astype(int)

    fbank = np.zeros((n_mels, len(pow_spec)))
    for m in range(1, n_mels + 1):
        f_left, f_center, f_right = bins[m - 1], bins[m], bins[m + 1]
        if f_center > f_left:
            for k in range(f_left, f_center):
                fbank[m - 1, k] = (k - f_left) / (f_center - f_left)
        if f_right > f_center:
            for k in range(f_center, min(f_right, len(pow_spec))):
                fbank[m - 1, k] = (f_right - k) / (f_right - f_center)

    filter_energies = np.dot(pow_spec, fbank.T)
    filter_energies = np.where(filter_energies == 0, np.finfo(float).eps, filter_energies)
    log_mel = np.log(filter_energies)
    mfcc = dct(log_mel, type=2, norm="ortho")[:n_mfcc]
    return mfcc.astype(np.float32)


def _extract_segment_embedding(audio: np.ndarray, sr: int, start: float, end: float) -> np.ndarray:
    """Extract acoustic summary vector (mean + std of MFCCs, pitch/ZCR, spectral centroid)."""
    s_idx = max(0, int(start * sr))
    e_idx = min(len(audio), int(end * sr))
    seg = audio[s_idx:e_idx]
    if len(seg) < int(0.08 * sr):
        return np.zeros(30, dtype=np.float32)

    frame_len = int(0.025 * sr)
    hop_len = int(0.010 * sr)
    mfccs = []
    zcrs = []
    centroids = []

    for pos in range(0, max(1, len(seg) - frame_len), hop_len):
        frame = seg[pos : pos + frame_len]
        if np.sqrt(np.mean(frame ** 2)) < 0.005:
            continue
        mfccs.append(_compute_mfcc(frame, sr))
        zcr = float(np.mean(np.abs(np.diff(np.signbit(frame).astype(int)))))
        zcrs.append(zcr)
        spec = np.abs(np.fft.rfft(frame))
        freqs = np.fft.rfftfreq(len(frame), d=1.0 / sr)
        centroid = float(np.sum(freqs * spec) / (np.sum(spec) + 1e-9))
        centroids.append(centroid)

    if not mfccs:
        mfccs.append(_compute_mfcc(seg, sr))
        zcrs.append(0.0)
        centroids.append(0.0)

    mfcc_arr = np.vstack(mfccs)
    mean_mfcc = np.mean(mfcc_arr, axis=0)
    std_mfcc = np.std(mfcc_arr, axis=0)
    extra = np.array(
        [
            np.mean(zcrs),
            np.std(zcrs),
            np.mean(centroids) / 4000.0,
            np.std(centroids) / 4000.0,
        ],
        dtype=np.float32,
    )
    return np.concatenate([mean_mfcc, std_mfcc, extra])


def _acoustic_diarization_fallback(
    wav_path: Path,
    segments: List[TranscribedSegment],
) -> List[DiarizationTurn]:
    """
    Open-source local speaker diarization fallback using MFCC/spectral acoustic embeddings
    and Agglomerative Clustering with silhouette-selected speaker count.
    """
    if not segments:
        return []
    if len(segments) == 1:
        return [DiarizationTurn(segments[0].start_time, segments[0].end_time, "SPK_0")]

    audio, sr = sf.read(str(wav_path), dtype="float32")
    if audio.ndim > 1:
        audio = np.mean(audio, axis=1)

    features = np.vstack(
        [_extract_segment_embedding(audio, sr, s.start_time, s.end_time) for s in segments]
    )

    # Check if all segments have near-identical embeddings (single speaker)
    standardized = StandardScaler().fit_transform(features)
    if np.allclose(standardized, 0):
        return [DiarizationTurn(s.start_time, s.end_time, "SPK_0") for s in segments]

    scaled = normalize(standardized)
    max_k = min(6, len(segments))
    best_k = 1
    best_score = 0.20  # Require clear cosine separation before splitting into multiple speakers
    best_labels = np.zeros(len(segments), dtype=int)

    for k in range(2, max_k + 1):
        try:
            labels = AgglomerativeClustering(
                n_clusters=k, metric="cosine", linkage="average"
            ).fit_predict(scaled)
            if len(set(labels)) < 2:
                continue
            score = float(silhouette_score(scaled, labels, metric="cosine"))
            if score > best_score:
                best_score = score
                best_k = k
                best_labels = labels
        except Exception:
            continue

    logger.info(
        "Local acoustic diarization selected k=%d speakers (silhouette=%.3f)",
        best_k,
        best_score,
    )
    return [
        DiarizationTurn(s.start_time, s.end_time, f"SPK_{int(lbl)}")
        for s, lbl in zip(segments, best_labels)
    ]


def diarize_and_align(
    wav_path: Path,
    segments: List[TranscribedSegment],
) -> Tuple[List[Tuple[TranscribedSegment, str]], List[SpeakerStats], str]:
    """
    Run pyannote.audio diarization (if HF_TOKEN is configured) or local acoustic clustering,
    then align transcript segments with sequential labels ("Speaker 1", "Speaker 2", ...).

    Returns:
        (aligned_segments, speaker_stats_list, diarization_mode)
    """
    if not segments:
        return [], [], "none"

    turns: List[DiarizationTurn] = []
    mode = "local_acoustic_clustering"

    pipeline = _get_pyannote_pipeline()
    if pipeline is not None:
        try:
            diarization = pipeline(str(wav_path))
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                turns.append(
                    DiarizationTurn(
                        start_time=float(turn.start),
                        end_time=float(turn.end),
                        raw_speaker=str(speaker),
                    )
                )
            if turns:
                mode = "pyannote.audio"
        except Exception as exc:
            logger.warning("pyannote inference failed (%s), using acoustic fallback.", exc)
            turns = []

    if not turns:
        turns = _acoustic_diarization_fallback(wav_path, segments)

    # Align each transcript segment to the turn with maximum overlap
    raw_assignments: List[str] = []
    for seg in segments:
        overlap_by_speaker: Dict[str, float] = {}
        for turn in turns:
            ov = min(seg.end_time, turn.end_time) - max(seg.start_time, turn.start_time)
            if ov > 0:
                overlap_by_speaker[turn.raw_speaker] = (
                    overlap_by_speaker.get(turn.raw_speaker, 0.0) + ov
                )
        if overlap_by_speaker:
            chosen = max(overlap_by_speaker.items(), key=lambda kv: kv[1])[0]
        else:
            # Nearest turn midpoint fallback
            seg_mid = 0.5 * (seg.start_time + seg.end_time)
            nearest = min(
                turns,
                key=lambda t: abs(0.5 * (t.start_time + t.end_time) - seg_mid),
            )
            chosen = nearest.raw_speaker
        raw_assignments.append(chosen)

    # Normalize speaker IDs in order of first appearance -> "Speaker 1", "Speaker 2", ...
    label_map: Dict[str, str] = {}
    aligned: List[Tuple[TranscribedSegment, str]] = []
    for seg, raw_spk in zip(segments, raw_assignments):
        if raw_spk not in label_map:
            label_map[raw_spk] = f"Speaker {len(label_map) + 1}"
        aligned.append((seg, label_map[raw_spk]))

    # Compute speaker participation analytics from actual aligned segments
    totals: Dict[str, Dict[str, float]] = {}
    for seg, spk_label in aligned:
        dur = max(0.0, seg.end_time - seg.start_time)
        words = len(seg.text.split())
        if spk_label not in totals:
            totals[spk_label] = {"time": 0.0, "segments": 0, "words": 0}
        totals[spk_label]["time"] += dur
        totals[spk_label]["segments"] += 1
        totals[spk_label]["words"] += words

    total_speech_time = sum(v["time"] for v in totals.values()) or 1.0
    speaker_stats: List[SpeakerStats] = []
    for idx, (spk_label, metrics) in enumerate(totals.items()):
        speaker_stats.append(
            SpeakerStats(
                speaker_label=spk_label,
                color=SPEAKER_PALETTE[idx % len(SPEAKER_PALETTE)],
                total_speaking_time=round(metrics["time"], 2),
                speaking_percentage=round((metrics["time"] / total_speech_time) * 100.0, 2),
                segment_count=int(metrics["segments"]),
                word_count=int(metrics["words"]),
            )
        )

    return aligned, speaker_stats, mode
