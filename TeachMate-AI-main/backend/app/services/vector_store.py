import json
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class VectorStore:
    """Local vector store built on numpy cosine similarity.

    Embeddings are persisted once (on the chunk rows owned by SQLite) and
    loaded into memory for similarity search at query time. This performs
    genuine semantic retrieval, not random or sequential selection.
    """

    @staticmethod
    def serialize(vector: List[float]) -> str:
        return json.dumps(vector)

    @staticmethod
    def deserialize(raw: str) -> List[float]:
        return json.loads(raw)

    def search(
        self,
        query_vector: List[float],
        vectors: List[Dict[str, object]],
        top_k: int = 5,
    ) -> List[Dict[str, object]]:
        """Return the top-k scoring items from `vectors`.

        `vectors` is a list of dicts each containing at least {"vector": [...],
        "id": ..., "document_id": ..., "page_number": ..., "chunk_index": ...,
        "text": ...}. Results are returned sorted by descending similarity score.
        """
        if not vectors or not query_vector:
            return []

        import numpy as np

        q = np.asarray(query_vector, dtype=np.float32).reshape(1, -1)
        q_norm = np.linalg.norm(q)
        if q_norm == 0:
            return []
        q = q / q_norm

        mat = np.vstack([np.asarray(v["vector"], dtype=np.float32) for v in vectors])
        norms = np.linalg.norm(mat, axis=1)
        norms[norms == 0] = 1e-8
        mat = mat / norms[:, None]

        scores = (mat @ q.T).flatten()

        order = np.argsort(scores)[::-1][:top_k]

        results = []
        for idx in order:
            item = vectors[idx]
            results.append(
                {
                    "document_id": item["document_id"],
                    "chunk_id": item["id"],
                    "chunk_index": item["chunk_index"],
                    "page_number": item["page_number"],
                    "text": item["text"],
                    "score": float(scores[idx]),
                }
            )
        return results
