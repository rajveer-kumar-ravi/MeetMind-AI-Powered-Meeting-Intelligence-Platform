"""Semantic keyword extraction using SentenceTransformer embeddings + MMR diversity."""

from typing import Dict, List

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer

from app.services.embeddings.embedder import encode_texts


def extract_keywords(
    full_text: str,
    top_n: int = 12,
    diversity: float = 0.45,
) -> List[Dict[str, float | str]]:
    """
    Extract diverse, relevant keywords/keyphrases from full meeting text using
    candidate n-grams scored against document embedding with Maximal Marginal Relevance (MMR).
    """
    cleaned = full_text.strip()
    if len(cleaned.split()) < 5:
        return []

    try:
        vectorizer = CountVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            max_features=80,
            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9\-]{2,}\b",
        )
        vectorizer.fit([cleaned])
        candidates = list(vectorizer.get_feature_names_out())
    except ValueError:
        return []

    if not candidates:
        return []

    doc_emb = encode_texts([cleaned])[0]
    cand_embs = encode_texts(candidates)

    doc_sims = np.dot(cand_embs, doc_emb)
    cand_sims = np.dot(cand_embs, cand_embs.T)

    # MMR selection
    selected_idx = [int(np.argmax(doc_sims))]
    remaining_idx = [i for i in range(len(candidates)) if i != selected_idx[0]]

    while len(selected_idx) < min(top_n, len(candidates)) and remaining_idx:
        mmr_scores = []
        for i in remaining_idx:
            sim_to_doc = float(doc_sims[i])
            max_sim_to_selected = max(float(cand_sims[i, j]) for j in selected_idx)
            score = (1.0 - diversity) * sim_to_doc - diversity * max_sim_to_selected
            mmr_scores.append((i, score))
        best_i = max(mmr_scores, key=lambda x: x[1])[0]
        selected_idx.append(best_i)
        remaining_idx.remove(best_i)

    results = [
        {
            "keyword": candidates[idx],
            "score": round(max(0.0, float(doc_sims[idx])), 4),
        }
        for idx in selected_idx
    ]
    results.sort(key=lambda x: x["score"], reverse=True)
    return results
