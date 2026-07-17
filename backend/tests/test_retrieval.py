import json
import os
import shutil
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.agents.retrieval.service import RetrievalAgentService
from app.agents.retrieval.schemas import RetrievalRunRequest, RetrievalSearchRequest
from app.core.config.loader import reset_config_cache
from app.core.paths import get_project_root
from app.main import app
from app.retrieval.chunking import chunk_document, chunk_knowledge, file_hash
from app.retrieval.effectiveness import is_effective
from app.retrieval.exceptions import IndexNotFoundError
from app.retrieval.index.builder import rebuild_index, reindex_document
from app.retrieval.index.search import keyword_score, search
from app.retrieval.index.store import active_dir, index_exists
from app.retrieval.models import RetrievalFilters, SearchMode, SourceType
from app.retrieval.readers.factory import read_docx_file, read_markdown_file, read_pdf_file, read_text_file
from app.retrieval.readers.base import ExtractedPage, ExtractedDocument

client = TestClient(app)
SESSION = "X-Session-Token"


@pytest.fixture(autouse=True)
def setup_env():
    reset_config_cache()
    os.environ["RETRIEVAL_MOCK_MODE"] = "true"
    root = get_project_root()
    docs_path = root / "data" / "documents.json"
    docs_backup = docs_path.read_text(encoding="utf-8")
    idx = root / "indexes"
    if idx.exists():
        shutil.rmtree(idx)
    yield
    docs_path.write_text(docs_backup, encoding="utf-8")
    reset_config_cache()
    if "RETRIEVAL_MOCK_MODE" in os.environ:
        del os.environ["RETRIEVAL_MOCK_MODE"]


def _login(uid: str) -> str:
    return client.post("/api/auth/login", json={"user_id": uid}).json()["session_token"]


def _auth(t: str) -> dict:
    return {SESSION: t}


@pytest.fixture
def built_index():
    rebuild_index()
    return True


class TestReaders:
    def test_read_markdown(self, tmp_path: Path):
        p = tmp_path / "t.md"
        p.write_text("# Раздел\n\nПункт 1.1. Текст\n", encoding="utf-8")
        doc = read_markdown_file(p)
        assert doc.pages

    def test_read_txt(self, tmp_path: Path):
        p = tmp_path / "t.txt"
        p.write_text("Статья 1.\n\nПункт 1.1. Текст\n", encoding="utf-8")
        doc = read_text_file(p)
        assert doc.pages

    def test_unsupported_format(self, tmp_path: Path):
        p = tmp_path / "t.xyz"
        p.write_text("x", encoding="utf-8")
        from app.retrieval.readers.factory import read_document
        from app.retrieval.exceptions import UnsupportedFileFormatError

        with pytest.raises(UnsupportedFileFormatError):
            read_document(p, "xyz")

    def test_missing_file(self, tmp_path: Path):
        from app.retrieval.readers.factory import read_document

        with pytest.raises(FileNotFoundError):
            read_document(tmp_path / "missing.txt", "txt")

    def test_read_docx(self, tmp_path: Path):
        try:
            from docx import Document
        except ImportError:
            pytest.skip("python-docx not installed")
        p = tmp_path / "t.docx"
        doc = Document()
        doc.add_paragraph("Статья 1. Тестовый текст КАСКО")
        doc.save(str(p))
        extracted = read_docx_file(p)
        assert extracted.pages

    def test_read_pdf(self, tmp_path: Path):
        try:
            import fitz
        except ImportError:
            pytest.skip("PyMuPDF not installed")
        p = tmp_path / "t.pdf"
        pdf = fitz.open()
        page = pdf.new_page()
        page.insert_text((72, 72), "Статья 1. Текст ОСАГО для теста")
        pdf.save(str(p))
        pdf.close()
        extracted = read_pdf_file(p)
        assert extracted.pages
        assert extracted.pages[0].page == 1

    def test_pdf_no_text(self, tmp_path: Path):
        try:
            import fitz
        except ImportError:
            pytest.skip("PyMuPDF not installed")
        from app.retrieval.exceptions import PdfNoTextError

        p = tmp_path / "empty.pdf"
        pdf = fitz.open()
        pdf.new_page()
        pdf.save(str(p))
        pdf.close()
        with pytest.raises(PdfNoTextError):
            read_pdf_file(p)


class TestChunking:
    def test_chunk_split(self):
        extracted = ExtractedDocument(
            pages=[ExtractedPage(page=1, text="Статья 1.\n\n" + ("текст " * 200), article="1")],
            warnings=[],
        )
        chunks = chunk_document(
            source_id="d1",
            source_type=SourceType.DOCUMENT,
            title="T",
            insurance_type="osago",
            extracted=extracted,
            version="1",
            effective_from=None,
            effective_to=None,
            status="active",
            file_path="f",
            file_hash="h",
        )
        assert len(chunks) >= 1
        assert chunks[0].page == 1


class TestEffectiveness:
    def test_active(self):
        assert is_effective(status="active", effective_from="2020-01-01", effective_to=None)

    def test_not_yet_effective(self):
        assert not is_effective(
            status="active",
            effective_from="2099-01-01",
            effective_to=None,
            as_of=date(2026, 1, 1),
        )


class TestIndexAndSearch:
    def test_full_rebuild(self, built_index):
        assert index_exists()
        status = client.get("/api/retrieval/index/status", headers=_auth(_login("admin-001")))
        assert status.status_code == 200
        assert status.json()["chunk_count"] > 0

    def test_hybrid_search(self, built_index):
        result = search(
            query="выплата ОСАГО",
            insurance_type="osago",
            max_results=5,
            search_mode=SearchMode.HYBRID,
            source_types=[SourceType.DOCUMENT, SourceType.KNOWLEDGE],
            filters=RetrievalFilters(),
        )
        assert result.returned_count >= 1

    def test_keyword_score(self):
        assert keyword_score("осаго выплата", "выплата по осаго") > 0

    def test_missing_index(self):
        shutil.rmtree(get_project_root() / "indexes", ignore_errors=True)
        with pytest.raises(IndexNotFoundError):
            search(
                query="test",
                insurance_type="osago",
                max_results=5,
                search_mode=SearchMode.HYBRID,
                source_types=[SourceType.DOCUMENT],
                filters=RetrievalFilters(),
            )

    def test_selective_reindex(self, built_index):
        result = reindex_document("doc-osago-001")
        assert result["chunk_count"] > 0

    def test_skip_unchanged_file(self, built_index):
        manifest1 = rebuild_index()
        manifest2 = rebuild_index()
        assert manifest1["chunk_count"] == manifest2["chunk_count"]

    def test_insurance_type_filter(self, built_index):
        result = search(
            query="полис",
            insurance_type="dms",
            max_results=10,
            search_mode=SearchMode.HYBRID,
            source_types=[SourceType.DOCUMENT, SourceType.KNOWLEDGE],
            filters=RetrievalFilters(),
        )
        assert all(s.insurance_type == "dms" for s in result.sources)

    def test_semantic_search(self, built_index):
        result = search(
            query="ОСАГО выплата",
            insurance_type="osago",
            max_results=5,
            search_mode=SearchMode.SEMANTIC,
            source_types=[SourceType.DOCUMENT, SourceType.KNOWLEDGE],
            filters=RetrievalFilters(),
        )
        assert result.returned_count >= 1

    def test_keyword_search(self, built_index):
        result = search(
            query="франшиза",
            insurance_type="kasko",
            max_results=5,
            search_mode=SearchMode.KEYWORD,
            source_types=[SourceType.DOCUMENT],
            filters=RetrievalFilters(),
        )
        assert result.returned_count >= 1
        assert any("франшиз" in s.text.lower() for s in result.sources)

    def test_max_results(self, built_index):
        result = search(
            query="ОСАГО",
            insurance_type="osago",
            max_results=1,
            search_mode=SearchMode.HYBRID,
            source_types=[SourceType.DOCUMENT, SourceType.KNOWLEDGE],
            filters=RetrievalFilters(),
        )
        assert result.returned_count <= 1

    def test_score_sorting(self, built_index):
        result = search(
            query="ОСАГО",
            insurance_type="osago",
            max_results=5,
            search_mode=SearchMode.HYBRID,
            source_types=[SourceType.DOCUMENT, SourceType.KNOWLEDGE],
            filters=RetrievalFilters(),
        )
        scores = [s.score for s in result.sources]
        assert scores == sorted(scores, reverse=True)

    def test_corrupted_index(self, built_index):
        from app.retrieval.exceptions import IndexCorruptedError

        active_dir().joinpath("manifest.json").write_text("{bad", encoding="utf-8")
        with pytest.raises(IndexCorruptedError):
            search(
                query="test",
                insurance_type="osago",
                max_results=5,
                search_mode=SearchMode.HYBRID,
                source_types=[SourceType.DOCUMENT],
                filters=RetrievalFilters(),
            )

    def test_atomic_backup(self, built_index):
        from app.retrieval.index.store import backup_dir

        rebuild_index()
        backups = list(backup_dir().glob("index_*"))
        assert len(backups) >= 1


class TestRetrievalAgent:
    def test_run_osago(self, built_index):
        service = RetrievalAgentService()
        result = service.run(
            "emp-001",
            RetrievalRunRequest(question="срок выплаты ОСАГО", insurance_type="osago"),
        )
        assert result.result.returned_count >= 1
        assert result.mock_mode is True

    def test_empty_question(self, built_index):
        service = RetrievalAgentService()
        from app.retrieval.exceptions import EmptyQuestionError

        with pytest.raises(EmptyQuestionError):
            service.run("emp-001", RetrievalRunRequest(question="  ", insurance_type="osago"))

    def test_unknown_insurance_type(self, built_index):
        service = RetrievalAgentService()
        from app.retrieval.exceptions import UnknownInsuranceTypeError

        with pytest.raises(UnknownInsuranceTypeError):
            service.run("emp-001", RetrievalRunRequest(question="test", insurance_type="invalid"))


class TestRetrievalAPI:
    def test_employee_search(self, built_index):
        token = _login("emp-001")
        r = client.post(
            "/api/retrieval/search",
            headers=_auth(token),
            json={"query": "ОСАГО выплата", "insurance_type": "osago"},
        )
        assert r.status_code == 200
        assert r.json()["returned_count"] >= 1

    def test_admin_rebuild_forbidden_for_employee(self, built_index):
        token = _login("emp-001")
        r = client.post("/api/retrieval/index/rebuild", headers=_auth(token))
        assert r.status_code == 403

    def test_retrieval_run_endpoint(self, built_index):
        token = _login("emp-001")
        r = client.post(
            "/api/agents/retrieval/run",
            headers=_auth(token),
            json={"question": "ДМС полис", "insurance_type": "dms"},
        )
        assert r.status_code == 200

    def test_config_no_secrets(self, built_index):
        token = _login("admin-001")
        r = client.get("/api/agents/retrieval/config", headers=_auth(token))
        assert r.status_code == 200
        assert "sk-" not in r.text

    def test_sufficient_evidence(self, built_index):
        token = _login("emp-001")
        r = client.post(
            "/api/agents/retrieval/run",
            headers=_auth(token),
            json={"question": "ОСАГО", "insurance_type": "osago"},
        )
        assert "sufficient_evidence" in r.json()["result"]

    def test_insufficient_evidence(self, built_index):
        token = _login("emp-001")
        r = client.post(
            "/api/agents/retrieval/run",
            headers=_auth(token),
            json={"question": "xyznonexistent123", "insurance_type": "osago", "max_results": 1},
        )
        data = r.json()["result"]
        assert data["sufficient_evidence"] is False or len(data["warnings"]) > 0

    def test_methodologist_access(self, built_index):
        token = _login("meth-001")
        r = client.post(
            "/api/agents/retrieval/run",
            headers=_auth(token),
            json={"question": "ОСАГО", "insurance_type": "osago"},
        )
        assert r.status_code == 200

    def test_logging(self, built_index):
        token = _login("emp-001")
        client.post(
            "/api/agents/retrieval/run",
            headers=_auth(token),
            json={"question": "ОСАГО", "insurance_type": "osago", "question_id": "q-test-1"},
        )
        log_path = get_project_root() / "logs" / "agent_runs.jsonl"
        assert log_path.exists()
        lines = log_path.read_text(encoding="utf-8").strip().splitlines()
        last = json.loads(lines[-1])
        assert last["agent_id"] == "retrieval"
        assert last["question_id"] == "q-test-1"
        assert "source_ids" in last
        assert "text" not in last
