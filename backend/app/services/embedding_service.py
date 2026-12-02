from typing import List
import numpy as np
from sentence_transformers import SentenceTransformer


_MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    """Lazy-load the Sentence-BERT model once on first use."""
    global _model
    if _model is None:
        _model = SentenceTransformer(_MODEL_NAME)
    return _model


def get_embedding_dimension() -> int:
    """Return embedding vector dimension (384 for all-MiniLM-L6-v2)."""
    return 384


def chunk_text(
    text: str,
    chunk_words: int = 180,
    overlap_words: int = 40,
    max_chunks: int = 25,
) -> List[str]:
    """
    Split a long document into overlapping word chunks so Sentence-BERT
    captures semantics beyond its 256-token window.
    """
    if not text or not text.strip():
        return []

    words = text.split()
    if len(words) <= chunk_words:
        return [" ".join(words)]

    chunks: List[str] = []
    step = max(1, chunk_words - overlap_words)
    for start in range(0, len(words), step):
        slice_words = words[start : start + chunk_words]
        if not slice_words:
            break
        chunks.append(" ".join(slice_words))
        if len(chunks) >= max_chunks or start + chunk_words >= len(words):
            break

    return chunks


def generate_embedding(text: str) -> List[float]:
    """Convert text into a normalized Sentence-BERT embedding list."""
    model = get_embedding_model()
    embedding = model.encode(
        text or "",
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    return embedding.astype(np.float32).tolist()


def generate_embeddings_batch(texts: List[str]) -> np.ndarray:
    """Batch-encode texts into L2-normalized float32 vectors for FAISS."""
    if not texts:
        return np.zeros((0, get_embedding_dimension()), dtype=np.float32)

    model = get_embedding_model()
    vectors = model.encode(
        texts,
        batch_size=32,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(vectors, dtype=np.float32)