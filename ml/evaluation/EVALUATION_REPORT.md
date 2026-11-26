# MeetMind Model Evaluation Report

Evaluated at: `2026-11-26T16:07:09.529314+00:00`  
Sample Audio: `sample_meeting.wav` (42.911s, 3 speakers, 16kHz mono WAV)  
Diarization Engine Used: `local_acoustic_clustering`

## 1. Speech Recognition (ASR)
- **Model**: `faster-whisper-base`
- **Word Error Rate (WER)**: **0.1262** (102 predicted words vs 103 reference words)

## 2. Speaker Diarization
- **Diarization Error Rate (DER)**: **0.0458**
- **Detected Speakers**: 3 (Reference: 3)

## 3. Abstractive Summarization
- **Model**: `philschmid/flan-t5-base-samsum`
- **ROUGE-1 F1**: **0.3947**
- **ROUGE-2 F1**: **0.1892**
- **ROUGE-L F1**: **0.3684**
- **Human Factual Consistency Rubric**: Verify (1) architectural decisions match transcript, (2) assigned owners match speaker/named-person statements, and (3) no hallucinated deadlines are introduced.

## 4. Named Entity Recognition (spaCy + Technical EntityRuler)
- **Precision**: **0.4444**
- **Recall**: **0.3636**
- **F1-Score**: **0.4000** (4/11 reference entities matched)

## 5. Sentiment Classification (RoBERTa, 15 Utterances)
- **Accuracy**: **0.9333**
- **Macro Precision**: **0.9444**
- **Macro Recall**: **0.9444**
- **Macro F1-Score**: **0.9394**
- **Confusion Matrix** (rows=true, cols=pred for `['negative', 'neutral', 'positive']`):
```
[[4, 0, 0], [0, 5, 1], [0, 0, 5]]
```

## 6. Action Item Extraction
- **Task Precision**: **0.6667**
- **Task Recall**: **1.0000**
- **Owner Extraction Accuracy**: **1.0000**
- **Deadline Extraction Accuracy**: **0.5000**

## Dataset & Evaluation Limitations
1. **Synthetic TTS Acoustics**: `sample_meeting.wav` uses multi-voice TTS synthesis without room reverberation, crosstalk, or microphone clipping; real conference recordings (such as the AMI Meeting Corpus) exhibit higher WER and DER due to overlapping speech and background noise.
2. **Sample Size**: This automated benchmark evaluates a single 43-second multi-speaker meeting plus a 9-sentence sentiment benchmark for fast local reproducibility. Full-scale benchmarking requires running on AMI Meeting Corpus and DialogSum/MeetingBank test splits (see `sample_data/DATASETS.md`).
3. **Diarization Fallback**: Without `HF_TOKEN` configured for `pyannote/speaker-diarization-3.1`, local MFCC + Agglomerative Clustering is evaluated; `pyannote.audio` typically lowers DER on overlapping real-world audio.
