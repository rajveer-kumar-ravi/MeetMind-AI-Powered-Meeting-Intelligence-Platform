# Public Datasets & Sample Audio Guide

## 1. Included Sample Meeting Audio

`sample_data/sample_meeting.wav` (42.9s, 16 kHz mono PCM WAV) and `sample_data/ground_truth.json` are included for instant local testing and automated integration/evaluation verification. You can regenerate them at any time on macOS via:

```bash
python sample_data/generate_sample_meeting.py
```

---

## 2. Public Benchmarks for Full-Scale Evaluation

### A. AMI Meeting Corpus (ASR + Speaker Diarization + Summarization)
- **Use case**: Real multi-speaker headset/room conference recordings with human transcripts, RTTM diarization annotations, and abstractive summaries.
- **Official Portal**: https://groups.inf.ed.ac.uk/ami/corpus/
- **Hugging Face Dataset**: `edinburghcstr/ami` (`ihm` or `sdm` split)
```python
from datasets import load_dataset
ami = load_dataset("edinburghcstr/ami", "ihm", split="test")
```

### B. MeetingBank / DialogSum / SAMSum (Summarization)
- **MeetingBank**: City council meeting transcripts + summaries (`huuuyeah/meetingbank`).
- **DialogSum**: Multi-turn dialogue summarization (`knkarthick/dialogsum`).
```python
from datasets import load_dataset
dialogsum = load_dataset("knkarthick/dialogsum", split="test")
```

### C. TweetEval / GoEmotions / Financial PhraseBank (Sentiment Classification)
- `cardiffnlp/tweet_eval` (`sentiment` configuration) matches the RoBERTa 3-class sentiment baseline (`negative`, `neutral`, `positive`).

### D. CoNLL-2003 / OntoNotes 5 (Named Entity Recognition)
- `eriktks/conll2003` for evaluating `PERSON`, `ORG`, and `LOC` NER F1-score.
