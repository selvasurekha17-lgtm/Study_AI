"""Text similarity & duplicate detection (Sentence Transformers with TF-IDF fallback)."""

import re
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

_EMBEDDER = None
_EMBEDDER_FAILED = False


def normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\s+\-*/=^().]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _get_sentence_transformer():
    """Lazily load SentenceTransformer ONLY when explicitly enabled (fast TF-IDF default)."""
    import os

    if os.getenv("USE_SENTENCE_TRANSFORMERS", "false").lower() != "true":
        return None
    global _EMBEDDER, _EMBEDDER_FAILED
    if _EMBEDDER is not None:
        return _EMBEDDER
    if _EMBEDDER_FAILED:
        return None
    try:
        from sentence_transformers import SentenceTransformer

        from app.config import settings

        _EMBEDDER = SentenceTransformer(settings.EMBEDDING_MODEL, local_files_only=True)
        return _EMBEDDER
    except Exception:
        _EMBEDDER_FAILED = True
        return None


def compute_text_similarities(query_text: str, candidates: list[str]) -> list[float]:
    """Return cosine similarity scores in [0, 1] between query_text and each candidate."""
    if not query_text.strip() or not candidates:
        return [0.0 for _ in candidates]

    norm_query = normalize_text(query_text)
    norm_candidates = [normalize_text(c) for c in candidates]

    model = _get_sentence_transformer()
    if model is not None:
        try:
            embeddings = model.encode([norm_query] + norm_candidates, normalize_embeddings=True)
            sims = np.dot(embeddings[1:], embeddings[0])
            return [float(max(0.0, min(1.0, s))) for s in sims]
        except Exception:
            pass

    # Reliable offline fallback: scikit-learn TF-IDF (word + bigram)
    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        matrix = vec.fit_transform([norm_query] + norm_candidates)
        sims = cosine_similarity(matrix[0:1], matrix[1:])[0]
        return [float(max(0.0, min(1.0, s))) for s in sims]
    except Exception:
        return [0.0 for _ in candidates]


def find_best_duplicate(
    question_text: str, existing_questions: list[tuple[int, str]], threshold: float = 0.78
) -> tuple[int | None, float]:
    """Return (matching_question_id, similarity_score) if above threshold."""
    if not existing_questions:
        return None, 0.0
    ids = [q_id for q_id, _ in existing_questions]
    texts = [q_txt for _, q_txt in existing_questions]
    sims = compute_text_similarities(question_text, texts)
    best_idx = int(np.argmax(sims))
    best_score = round(sims[best_idx], 4)
    if best_score >= threshold:
        return ids[best_idx], best_score
    return None, best_score
