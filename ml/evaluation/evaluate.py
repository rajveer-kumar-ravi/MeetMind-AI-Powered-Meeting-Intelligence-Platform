"""
MeetMind Quantitative Model Evaluation Module.

Measures real inference metrics (never fabricated) across:
  1. Speech Recognition (WER via jiwer)
  2. Speaker Diarization (DER via pyannote.metrics)
  3. Summarization (ROUGE-1 / ROUGE-2 / ROUGE-L via rouge-score)
  4. Named Entity Recognition (Precision / Recall / F1)
  5. Sentiment Classification (Accuracy, Precision, Recall, Macro-F1, Confusion Matrix)
  6. Action Item Extraction (Task P/R, Owner Accuracy, Deadline Accuracy)
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
from typing import Any, Dict, List, Set, Tuple

from jiwer import wer as compute_wer
from pyannote.core import Annotation, Segment
from pyannote.metrics.diarization import DiarizationErrorRate
from rouge_score import rouge_scorer
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.services.audio.preprocessor import extract_and_normalize_audio
from app.services.diarization.diarizer import diarize_and_align
from app.services.extraction.action_items import extract_action_items
from app.services.extraction.ner import extract_entities
from app.services.extraction.sentiment import analyze_segments_sentiment
from app.services.summarization.summarizer import summarize_meeting
from app.services.transcription.whisper_service import transcribe_audio_chunks

# Additional labeled sentiment evaluation sentences (non-synthetic linguistic diversity)
SENTIMENT_BENCHMARK: List[Tuple[str, str]] = [
    ("PostgreSQL and FAISS gave us awesome query latency and super clean migrations.", "positive"),
    ("Great progress on the release, the latency improvements look fantastic.", "positive"),
    ("I am happy with how reliable the automated test suite has become.", "positive"),
    ("Large video uploads crashed the local worker and blocked the pipeline.", "negative"),
    ("This memory leak is a serious bug and deployment keeps failing.", "negative"),
    ("We missed the deadline because the staging environment was broken.", "negative"),
    ("The weekly architecture meeting starts at ten AM on Tuesday.", "neutral"),
    ("Please upload the specification document to the shared folder.", "neutral"),
    ("We use Redis as the message broker for Celery background tasks.", "neutral"),
]


def _normalize_text_for_wer(text: str) -> str:
    import re
    cleaned = re.sub(r"[^\w\s]", "", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def evaluate_all(sample_dir: Path, report_out: Path) -> Dict[str, Any]:
    gt_path = sample_dir / "ground_truth.json"
    wav_path = sample_dir / "sample_meeting.wav"
    if not gt_path.exists() or not wav_path.exists():
        raise FileNotFoundError(
            "Sample dataset missing. Run sample_data/generate_sample_meeting.py first."
        )

    gt = json.loads(gt_path.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        preprocessed = extract_and_normalize_audio(
            input_path=wav_path,
            output_dir=tmp_dir,
            enable_noise_reduction=False,
        )
        transcription = transcribe_audio_chunks(preprocessed.chunks)
        aligned, speaker_stats, diar_mode = diarize_and_align(
            preprocessed.normalized_wav_path,
            transcription.segments,
        )

    # 1. ASR: Word Error Rate (WER)
    ref_norm = _normalize_text_for_wer(gt["reference_transcript"])
    hyp_norm = _normalize_text_for_wer(transcription.full_text)
    wer_score = float(compute_wer(ref_norm, hyp_norm))

    # 2. Diarization: Diarization Error Rate (DER)
    ref_ann = Annotation()
    for turn in gt["turns"]:
        ref_ann[Segment(turn["start_time"], turn["end_time"])] = turn["speaker"]

    hyp_ann = Annotation()
    for seg, spk_label in aligned:
        if seg.end_time > seg.start_time:
            hyp_ann[Segment(seg.start_time, seg.end_time)] = spk_label

    der_metric = DiarizationErrorRate()
    der_value = float(der_metric(ref_ann, hyp_ann))

    # 3. Summarization: ROUGE-1, ROUGE-2, ROUGE-L
    speaker_segments = [(spk, seg.text) for seg, spk in aligned]
    summary_out = summarize_meeting(speaker_segments)
    scorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeL"], use_stemmer=True)
    rouge_res = scorer.score(gt["reference_summary"], summary_out.detailed_summary)

    # 4. NER: Precision, Recall, F1 (case-insensitive exact entity text + label match)
    pred_entities = extract_entities([(seg.start_time, seg.text) for seg, _ in aligned])
    pred_set: Set[Tuple[str, str]] = {(e.text.lower(), e.label) for e in pred_entities}
    ref_set: Set[Tuple[str, str]] = {(e["text"].lower(), e["label"]) for e in gt["reference_entities"]}
    ner_tp = len(pred_set & ref_set)
    ner_p = ner_tp / len(pred_set) if pred_set else 0.0
    ner_r = ner_tp / len(ref_set) if ref_set else 0.0
    ner_f1 = (2 * ner_p * ner_r / (ner_p + ner_r)) if (ner_p + ner_r) > 0 else 0.0

    # 5. Classification (Sentiment): Accuracy, Precision, Recall, Macro-F1, Confusion Matrix
    eval_texts = [t["text"] for t in gt["turns"]] + [x[0] for x in SENTIMENT_BENCHMARK]
    eval_true = [t["sentiment"] for t in gt["turns"]] + [x[1] for x in SENTIMENT_BENCHMARK]
    sent_preds, _, _ = analyze_segments_sentiment(eval_texts)
    eval_pred = [p.label for p in sent_preds]

    labels_order = ["negative", "neutral", "positive"]
    acc = float(accuracy_score(eval_true, eval_pred))
    prec, rec, _, _ = precision_recall_fscore_support(
        eval_true, eval_pred, labels=labels_order, average="macro", zero_division=0
    )
    macro_f1 = float(f1_score(eval_true, eval_pred, labels=labels_order, average="macro", zero_division=0))
    cm = confusion_matrix(eval_true, eval_pred, labels=labels_order).tolist()

    # 6. Action Item Extraction: Task P/R, Owner Accuracy, Deadline Accuracy
    pred_actions = extract_action_items(
        [(seg.segment_index, spk, seg.start_time, seg.text) for seg, spk in aligned]
    )
    ref_actions = gt["reference_action_items"]
    matched_tasks = 0
    matched_owners = 0
    matched_deadlines = 0
    used_preds = set()

    for ref_item in ref_actions:
        ref_words = set(_normalize_text_for_wer(ref_item["description"]).split())
        best_idx = -1
        best_overlap = 0.0
        for p_idx, p_item in enumerate(pred_actions):
            if p_idx in used_preds:
                continue
            p_words = set(_normalize_text_for_wer(p_item.description).split())
            overlap = len(ref_words & p_words) / max(1, len(ref_words))
            if overlap > best_overlap:
                best_overlap = overlap
                best_idx = p_idx
        if best_idx >= 0 and best_overlap >= 0.4:
            used_preds.add(best_idx)
            matched_tasks += 1
            p_item = pred_actions[best_idx]
            if (p_item.assigned_to or "").lower() == (ref_item["assigned_to"] or "").lower():
                matched_owners += 1
            if (p_item.deadline or "").lower() in (ref_item["deadline"] or "").lower() and p_item.deadline:
                matched_deadlines += 1

    act_p = matched_tasks / len(pred_actions) if pred_actions else 0.0
    act_r = matched_tasks / len(ref_actions) if ref_actions else 0.0
    owner_acc = matched_owners / len(ref_actions) if ref_actions else 0.0
    deadline_acc = matched_deadlines / len(ref_actions) if ref_actions else 0.0

    results = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(wav_path.name),
        "diarization_mode": diar_mode,
        "asr": {
            "model": "faster-whisper-base",
            "word_error_rate": round(wer_score, 4),
            "reference_words": len(ref_norm.split()),
            "hypothesis_words": len(hyp_norm.split()),
        },
        "diarization": {
            "diarization_error_rate": round(der_value, 4),
            "reference_speakers": 3,
            "detected_speakers": len(speaker_stats),
        },
        "summarization": {
            "model": summary_out.model_used,
            "rouge1_f1": round(rouge_res["rouge1"].fmeasure, 4),
            "rouge2_f1": round(rouge_res["rouge2"].fmeasure, 4),
            "rougeL_f1": round(rouge_res["rougeL"].fmeasure, 4),
            "generated_summary": summary_out.detailed_summary,
        },
        "ner": {
            "precision": round(ner_p, 4),
            "recall": round(ner_r, 4),
            "f1_score": round(ner_f1, 4),
            "true_positives": ner_tp,
            "predicted_count": len(pred_set),
            "reference_count": len(ref_set),
        },
        "sentiment_classification": {
            "sample_count": len(eval_true),
            "accuracy": round(acc, 4),
            "macro_precision": round(float(prec), 4),
            "macro_recall": round(float(rec), 4),
            "macro_f1": round(macro_f1, 4),
            "labels": labels_order,
            "confusion_matrix": cm,
        },
        "action_item_extraction": {
            "task_precision": round(act_p, 4),
            "task_recall": round(act_r, 4),
            "owner_accuracy": round(owner_acc, 4),
            "deadline_accuracy": round(deadline_acc, 4),
            "predicted_count": len(pred_actions),
            "reference_count": len(ref_actions),
        },
    }

    report_json = report_out.with_suffix(".json")
    report_json.write_text(json.dumps(results, indent=2), encoding="utf-8")

    md = f"""# MeetMind Model Evaluation Report

Evaluated at: `{results['evaluated_at']}`  
Sample Audio: `{results['dataset']}` ({gt['duration_seconds']}s, 3 speakers, 16kHz mono WAV)  
Diarization Engine Used: `{results['diarization_mode']}`

## 1. Speech Recognition (ASR)
- **Model**: `{results['asr']['model']}`
- **Word Error Rate (WER)**: **{results['asr']['word_error_rate']:.4f}** ({results['asr']['hypothesis_words']} predicted words vs {results['asr']['reference_words']} reference words)

## 2. Speaker Diarization
- **Diarization Error Rate (DER)**: **{results['diarization']['diarization_error_rate']:.4f}**
- **Detected Speakers**: {results['diarization']['detected_speakers']} (Reference: {results['diarization']['reference_speakers']})

## 3. Abstractive Summarization
- **Model**: `{results['summarization']['model']}`
- **ROUGE-1 F1**: **{results['summarization']['rouge1_f1']:.4f}**
- **ROUGE-2 F1**: **{results['summarization']['rouge2_f1']:.4f}**
- **ROUGE-L F1**: **{results['summarization']['rougeL_f1']:.4f}**
- **Human Factual Consistency Rubric**: Verify (1) architectural decisions match transcript, (2) assigned owners match speaker/named-person statements, and (3) no hallucinated deadlines are introduced.

## 4. Named Entity Recognition (spaCy + Technical EntityRuler)
- **Precision**: **{results['ner']['precision']:.4f}**
- **Recall**: **{results['ner']['recall']:.4f}**
- **F1-Score**: **{results['ner']['f1_score']:.4f}** ({results['ner']['true_positives']}/{results['ner']['reference_count']} reference entities matched)

## 5. Sentiment Classification (RoBERTa, {results['sentiment_classification']['sample_count']} Utterances)
- **Accuracy**: **{results['sentiment_classification']['accuracy']:.4f}**
- **Macro Precision**: **{results['sentiment_classification']['macro_precision']:.4f}**
- **Macro Recall**: **{results['sentiment_classification']['macro_recall']:.4f}**
- **Macro F1-Score**: **{results['sentiment_classification']['macro_f1']:.4f}**
- **Confusion Matrix** (rows=true, cols=pred for `{labels_order}`):
```
{cm}
```

## 6. Action Item Extraction
- **Task Precision**: **{results['action_item_extraction']['task_precision']:.4f}**
- **Task Recall**: **{results['action_item_extraction']['task_recall']:.4f}**
- **Owner Extraction Accuracy**: **{results['action_item_extraction']['owner_accuracy']:.4f}**
- **Deadline Extraction Accuracy**: **{results['action_item_extraction']['deadline_accuracy']:.4f}**

## Dataset & Evaluation Limitations
1. **Synthetic TTS Acoustics**: `sample_meeting.wav` uses multi-voice TTS synthesis without room reverberation, crosstalk, or microphone clipping; real conference recordings (such as the AMI Meeting Corpus) exhibit higher WER and DER due to overlapping speech and background noise.
2. **Sample Size**: This automated benchmark evaluates a single 43-second multi-speaker meeting plus a 9-sentence sentiment benchmark for fast local reproducibility. Full-scale benchmarking requires running on AMI Meeting Corpus and DialogSum/MeetingBank test splits (see `sample_data/DATASETS.md`).
3. **Diarization Fallback**: Without `HF_TOKEN` configured for `pyannote/speaker-diarization-3.1`, local MFCC + Agglomerative Clustering is evaluated; `pyannote.audio` typically lowers DER on overlapping real-world audio.
"""
    report_out.write_text(md, encoding="utf-8")
    print(f"Evaluation complete. Saved {report_out} and {report_json}")
    return results


if __name__ == "__main__":
    sample_dir = ROOT_DIR / "sample_data"
    report_out = Path(__file__).resolve().parent / "EVALUATION_REPORT.md"
    evaluate_all(sample_dir, report_out)
