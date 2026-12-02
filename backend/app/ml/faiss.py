import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import faiss
import numpy as np


BASE_DIR = Path(__file__).resolve().parent.parent.parent
MODELS_SAVED_DIR = BASE_DIR / "models_saved"
MODELS_SAVED_DIR.mkdir(parents=True, exist_ok=True)


class FAISSVectorStore:
    """
    Persistent, thread-safe FAISS cosine-similarity vector store.
    Uses IndexFlatIP over L2-normalized vectors so inner product equals cosine similarity.
    """

    def __init__(
        self,
        name: str,
        dimension: int = 384,
        storage_dir: Optional[Path] = None,
    ) -> None:
        self.name = name
        self.dimension = dimension
        self.storage_dir = Path(storage_dir) if storage_dir else MODELS_SAVED_DIR
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        self.index_path = self.storage_dir / f"{name}_index.faiss"
        self.meta_path = self.storage_dir / f"{name}_meta.json"

        self._lock = threading.RLock()
        self._index = faiss.IndexFlatIP(self.dimension)
        self._metadata: List[Dict[str, Any]] = []
        self._loaded = False

    def ensure_loaded(self) -> None:
        """Load persisted index and metadata from disk once if available."""
        with self._lock:
            if self._loaded:
                return
            if self.index_path.exists() and self.meta_path.exists():
                try:
                    loaded_index = faiss.read_index(str(self.index_path))
                    with open(self.meta_path, "r", encoding="utf-8") as fh:
                        loaded_meta = json.load(fh)
                    if loaded_index.ntotal == len(loaded_meta) and loaded_index.d == self.dimension:
                        self._index = loaded_index
                        self._metadata = loaded_meta
                except Exception:
                    # Fallback to empty index if persisted artifacts are corrupted
                    self._index = faiss.IndexFlatIP(self.dimension)
                    self._metadata = []
            self._loaded = True

    def save(self) -> None:
        """Persist FAISS index and aligned chunk metadata to disk."""
        with self._lock:
            faiss.write_index(self._index, str(self.index_path))
            with open(self.meta_path, "w", encoding="utf-8") as fh:
                json.dump(self._metadata, fh, ensure_ascii=False)

    def clear(self, persist: bool = True) -> None:
        """Reset the FAISS index and metadata."""
        with self._lock:
            self._index = faiss.IndexFlatIP(self.dimension)
            self._metadata = []
            self._loaded = True
            if persist:
                self.save()

    def has_document(self, doc_id: str) -> bool:
        """Check whether a document ID is already indexed."""
        self.ensure_loaded()
        with self._lock:
            return any(m.get("doc_id") == doc_id for m in self._metadata)

    def add_document_chunks(
        self,
        doc_id: str,
        chunks: List[str],
        embeddings: np.ndarray,
        doc_metadata: Dict[str, Any],
        replace_existing: bool = True,
        persist: bool = True,
    ) -> int:
        """
        Add chunk vectors for a document to the FAISS index.
        Returns the number of chunks added.
        """
        self.ensure_loaded()
        if not chunks or embeddings is None or len(embeddings) == 0:
            return 0

        vectors = np.asarray(embeddings, dtype=np.float32)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)
        if vectors.shape[1] != self.dimension:
            raise ValueError(
                f"Expected embedding dim {self.dimension}, got {vectors.shape[1]}"
            )

        faiss.normalize_L2(vectors)

        with self._lock:
            if replace_existing and self.has_document(doc_id):
                self._remove_document_unlocked(doc_id)

            count = min(len(chunks), vectors.shape[0])
            self._index.add(vectors[:count])

            for idx in range(count):
                entry = {
                    **doc_metadata,
                    "doc_id": doc_id,
                    "chunk_idx": idx,
                    "snippet": chunks[idx][:320],
                }
                self._metadata.append(entry)

            if persist:
                self.save()
            return count

    def _remove_document_unlocked(self, doc_id: str) -> int:
        """Rebuild the flat index excluding chunks belonging to doc_id."""
        total = self._index.ntotal
        if total == 0:
            return 0

        keep_indices = [i for i, m in enumerate(self._metadata) if m.get("doc_id") != doc_id]
        removed = total - len(keep_indices)
        if removed == 0:
            return 0

        if not keep_indices:
            self._index = faiss.IndexFlatIP(self.dimension)
            self._metadata = []
            return removed

        all_vectors = self._index.reconstruct_n(0, total)
        kept_vectors = np.ascontiguousarray(all_vectors[keep_indices], dtype=np.float32)
        kept_meta = [self._metadata[i] for i in keep_indices]

        new_index = faiss.IndexFlatIP(self.dimension)
        new_index.add(kept_vectors)
        self._index = new_index
        self._metadata = kept_meta
        return removed

    def remove_document(self, doc_id: str, persist: bool = True) -> int:
        """Remove all indexed chunks for a document ID."""
        self.ensure_loaded()
        with self._lock:
            removed = self._remove_document_unlocked(doc_id)
            if removed > 0 and persist:
                self.save()
            return removed

    def search(
        self,
        query_embeddings: np.ndarray,
        top_k: int = 30,
    ) -> List[Dict[str, Any]]:
        """
        Search the FAISS index with one or more query chunk vectors.
        Returns raw chunk-level matches sorted by cosine similarity descending.
        """
        self.ensure_loaded()
        with self._lock:
            if self._index.ntotal == 0:
                return []

            queries = np.asarray(query_embeddings, dtype=np.float32)
            if queries.ndim == 1:
                queries = queries.reshape(1, -1)
            if queries.shape[0] == 0:
                return []

            faiss.normalize_L2(queries)
            k = min(top_k, self._index.ntotal)
            scores, indices = self._index.search(queries, k)

            hits: List[Dict[str, Any]] = []
            for q_idx in range(queries.shape[0]):
                for rank in range(k):
                    vec_idx = int(indices[q_idx][rank])
                    if vec_idx < 0 or vec_idx >= len(self._metadata):
                        continue
                    score = float(scores[q_idx][rank])
                    # Clamp cosine score to [0, 1]
                    score = max(0.0, min(1.0, score))
                    meta = self._metadata[vec_idx]
                    hits.append({
                        **meta,
                        "chunk_score": score,
                        "query_chunk_idx": q_idx,
                    })

            hits.sort(key=lambda item: item["chunk_score"], reverse=True)
            return hits

    def get_stats(self) -> Dict[str, Any]:
        """Return index size and document coverage statistics."""
        self.ensure_loaded()
        with self._lock:
            unique_docs = {m.get("doc_id") for m in self._metadata if m.get("doc_id")}
            return {
                "name": self.name,
                "index_type": "IndexFlatIP (Cosine)",
                "dimension": self.dimension,
                "total_chunks": int(self._index.ntotal),
                "total_documents": len(unique_docs),
            }


proposals_faiss = FAISSVectorStore("proposals")
papers_faiss = FAISSVectorStore("papers")
