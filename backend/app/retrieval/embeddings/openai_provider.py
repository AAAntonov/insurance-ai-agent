import numpy as np

from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.openrouter import build_embeddings
from app.retrieval.exceptions import EmbeddingsUnavailableError
from app.retrieval.embeddings.provider import MockEmbeddingsProvider


class OpenAIEmbeddingsProvider:
    def __init__(self, dimensions: int = 384) -> None:
        self.dimensions = dimensions

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        return np.vstack([self.embed_query(t) for t in texts])

    def embed_query(self, query: str) -> np.ndarray:
        config = get_config()
        emb_cfg = config.storage.embeddings
        env = EnvSettings()
        api_key = env.get_secret(emb_cfg.api_key_env)
        if not api_key:
            raise EmbeddingsUnavailableError(
                f"API-ключ embeddings не настроен: {emb_cfg.api_key_env}"
            )
        try:
            embedder = build_embeddings(api_key=api_key, model=emb_cfg.model)
            vec = embedder.embed_query(query)
            arr = np.array(vec, dtype=np.float32)
            norm = np.linalg.norm(arr)
            if norm > 0:
                arr /= norm
            return arr
        except Exception as exc:
            raise EmbeddingsUnavailableError(str(exc)) from exc
