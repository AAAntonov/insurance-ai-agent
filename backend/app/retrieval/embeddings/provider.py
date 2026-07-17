import hashlib

import numpy as np


class MockEmbeddingsProvider:
    def __init__(self, dimensions: int = 384) -> None:
        self.dimensions = dimensions

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), self.dimensions), dtype=np.float32)
        for i, text in enumerate(texts):
            vectors[i] = self._embed_one(text)
        return vectors

    def embed_query(self, query: str) -> np.ndarray:
        return self._embed_one(query)

    def _embed_one(self, text: str) -> np.ndarray:
        seed = hashlib.sha256(text.encode("utf-8")).digest()
        rng = np.random.default_rng(int.from_bytes(seed[:8], "little"))
        vec = rng.standard_normal(self.dimensions).astype(np.float32)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm
        return vec


def get_embeddings_provider(*, mock: bool, dimensions: int):
    if mock:
        return MockEmbeddingsProvider(dimensions=dimensions)
    from app.retrieval.embeddings.openai_provider import OpenAIEmbeddingsProvider

    return OpenAIEmbeddingsProvider(dimensions=dimensions)
