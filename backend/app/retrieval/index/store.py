import json
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

import faiss
import numpy as np

from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.paths import get_project_root
from app.retrieval.embeddings.provider import get_embeddings_provider
from app.retrieval.exceptions import IndexCorruptedError, IndexNotFoundError, IndexWriteError
from app.retrieval.models import ChunkRecord, IndexManifest


def _index_root() -> Path:
    config = get_config()
    return get_project_root() / config.storage.vector_index.index_dir


def active_dir() -> Path:
    return _index_root() / "active"


def backup_dir() -> Path:
    return _index_root() / "backup"


def temp_dir() -> Path:
    return _index_root() / "tmp"


def manifest_path(base: Path | None = None) -> Path:
    return (base or active_dir()) / "manifest.json"


def chunks_path(base: Path | None = None) -> Path:
    return (base or active_dir()) / "chunks.json"


def faiss_path(base: Path | None = None) -> Path:
    return (base or active_dir()) / "faiss.index"


def is_mock_mode() -> bool:
    return EnvSettings().retrieval_mock_mode


def load_manifest(base: Path | None = None) -> IndexManifest:
    path = manifest_path(base)
    if not path.exists():
        raise IndexNotFoundError("Индекс не найден")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return IndexManifest.model_validate(data)
    except Exception as exc:
        raise IndexCorruptedError(f"Повреждённый manifest: {exc}") from exc


def load_chunks(base: Path | None = None) -> list[ChunkRecord]:
    path = chunks_path(base)
    if not path.exists():
        raise IndexCorruptedError("Файл chunks.json отсутствует")
    data = json.loads(path.read_text(encoding="utf-8"))
    return [ChunkRecord.model_validate(item) for item in data]


def load_faiss_index(base: Path | None = None):
    path = faiss_path(base)
    if not path.exists():
        raise IndexCorruptedError("FAISS index отсутствует")
    return faiss.deserialize_index(np.frombuffer(path.read_bytes(), dtype=np.uint8))


def index_exists() -> bool:
    base = active_dir()
    return manifest_path(base).exists() and chunks_path(base).exists() and faiss_path(base).exists()


def save_index(chunks: list[ChunkRecord], embeddings: np.ndarray, errors: list[str]) -> IndexManifest:
    if len(chunks) != len(embeddings):
        raise IndexWriteError("Количество чанков и embeddings не совпадает")

    tmp = temp_dir() / f"build_{uuid.uuid4().hex[:8]}"
    _index_root().mkdir(parents=True, exist_ok=True)
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(embeddings.astype(np.float32))

        faiss_path(tmp).write_bytes(faiss.serialize_index(index))
        chunks_path(tmp).write_text(
            json.dumps([c.model_dump(mode="json") for c in chunks], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        manifest = IndexManifest(
            index_version=uuid.uuid4().hex[:12],
            indexed_at=datetime.now(UTC).isoformat(),
            document_count=len({c.source_id for c in chunks if c.source_type.value == "document"}),
            knowledge_count=len({c.source_id for c in chunks if c.source_type.value == "knowledge"}),
            chunk_count=len(chunks),
            errors=errors,
        )
        manifest_path(tmp).write_text(
            manifest.model_dump_json(indent=2), encoding="utf-8"
        )

        active = active_dir()
        backup = backup_dir()
        if active.exists():
            backup.mkdir(parents=True, exist_ok=True)
            ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
            shutil.copytree(active, backup / f"index_{ts}", dirs_exist_ok=True)

        active.mkdir(parents=True, exist_ok=True)
        for name in ["faiss.index", "chunks.json", "manifest.json"]:
            src = tmp / name
            dst = active / name
            if dst.exists():
                dst.unlink()
            shutil.move(str(src), str(dst))
        return manifest
    except Exception as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        if isinstance(exc, IndexWriteError):
            raise
        raise IndexWriteError(str(exc)) from exc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def get_embeddings_provider_instance():
    config = get_config()
    return get_embeddings_provider(
        mock=is_mock_mode(),
        dimensions=config.storage.embeddings.dimensions,
    )
