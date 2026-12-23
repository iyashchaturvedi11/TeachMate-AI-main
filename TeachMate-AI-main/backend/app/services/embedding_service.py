import logging
from typing import List, Optional

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"


class EmbeddingService:
    """Generate embeddings for document chunks.

    Uses a lightweight local ONNX embedding model (fastembed) so no paid
    embedding API or large torch installation is required. The class is an
    abstraction so a different embedding provider can be swapped in later.
    """

    def __init__(self, model_name: str = EMBEDDING_MODEL):
        self.model_name = model_name
        self._model = None
        self._dim = 0
        self._cache: dict = {}

    def _get_model(self):
        if self._model is None:
            from fastembed import TextEmbedding

            logger.info(f"Loading local embedding model: {self.model_name}")
            self._model = TextEmbedding(model_name=self.model_name)
            sample = list(self._model.embed(["probe"]))
            if sample:
                self._dim = len(sample[0])
        return self._model

    def dimension(self) -> int:
        self._get_model()
        return self._dim

    def generate_embedding(self, text: str) -> List[float]:
        cached = self._cache.get(text)
        if cached is not None:
            return cached
        vector = self.generate_embeddings([text])[0]
        self._cache[text] = vector
        return vector

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        model = self._get_model()
        vectors = []
        for batch in self._batches(texts, 16):
            for vector in model.embed(batch):
                if self._dim == 0:
                    self._dim = len(vector)
                vectors.append([float(x) for x in vector])
        return vectors

    @staticmethod
    def _batches(items, size):
        for i in range(0, len(items), size):
            yield items[i : i + size]
