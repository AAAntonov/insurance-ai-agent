import json
import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.agents.router.enums import RouteType, RoutingConfidence
from app.agents.router.exceptions import RouterProviderUnavailableError
from app.agents.router.fake_provider import FakeRouterProvider
from app.agents.router.mock_provider import MockRouterProvider
from app.agents.router.schemas import RouterLLMOutput, RouterRunRequest
from app.agents.router.service import RouterAgentService
from app.api.agents_router import get_router_service
from app.core.config.loader import reset_config_cache
from app.core.paths import get_data_dir, get_logs_dir
from app.main import app
from app.services.question_service import create_question_id

client = TestClient(app)
SESSION_HEADER = "X-Session-Token"


def _login(user_id: str) -> str:
    response = client.post("/api/auth/login", json={"user_id": user_id})
    assert response.status_code == 200
    return response.json()["session_token"]


def _auth(token: str) -> dict[str, str]:
    return {SESSION_HEADER: token}


@pytest.fixture(autouse=True)
def reset_state():
    reset_config_cache()
    os.environ["ROUTER_MOCK_MODE"] = "true"
    log_path = get_logs_dir() / "agent_runs.jsonl"
    if log_path.exists():
        log_path.unlink()
    questions_path = get_data_dir() / "questions.json"
    questions_path.write_text("[]", encoding="utf-8")
    yield
    reset_config_cache()
    if "ROUTER_MOCK_MODE" in os.environ:
        del os.environ["ROUTER_MOCK_MODE"]


@pytest.fixture
def mock_service():
    return RouterAgentService(provider=MockRouterProvider())


class TestMockRouting:
    @pytest.mark.asyncio
    async def test_osago_routing(self, mock_service: RouterAgentService):
        result = await mock_service.run(
            "emp-001",
            RouterRunRequest(question="Как оформить выплату по ОСАГО при ДТП?"),
        )
        assert result.result.insurance_type == "osago"
        assert result.result.route == RouteType.RETRIEVAL
        assert result.result.routing_confidence == RoutingConfidence.HIGH
        assert result.mock_mode is True

    @pytest.mark.asyncio
    async def test_kasko_routing(self, mock_service: RouterAgentService):
        result = await mock_service.run(
            "emp-001",
            RouterRunRequest(question="Порядок выплаты по КАСКО при угоне автомобиля"),
        )
        assert result.result.insurance_type == "kasko"
        assert result.result.route == RouteType.RETRIEVAL

    @pytest.mark.asyncio
    async def test_dms_routing(self, mock_service: RouterAgentService):
        result = await mock_service.run(
            "emp-001",
            RouterRunRequest(question="Как получить медицинскую помощь по полису ДМС?"),
        )
        assert result.result.insurance_type == "dms"
        assert result.result.route == RouteType.RETRIEVAL

    @pytest.mark.asyncio
    async def test_ambiguous_question(self, mock_service: RouterAgentService):
        result = await mock_service.run(
            "emp-001",
            RouterRunRequest(question="У меня вопрос и по ОСАГО, и по КАСКО одновременно"),
        )
        assert result.result.route == RouteType.CLARIFICATION
        assert result.result.clarification_question

    @pytest.mark.asyncio
    async def test_unsupported_direction(self, mock_service: RouterAgentService):
        result = await mock_service.run(
            "emp-001",
            RouterRunRequest(question="Как оформить страхование жизни?"),
        )
        assert result.result.route == RouteType.UNSUPPORTED

    @pytest.mark.asyncio
    async def test_methodologist_escalation(self, mock_service: RouterAgentService):
        result = await mock_service.run(
            "emp-001",
            RouterRunRequest(question="Клиент подал иск по ОСАГО, нужен эксперт"),
        )
        assert result.result.route == RouteType.METHODOLOGIST
        assert result.result.methodologist_group == "osago_team"


class TestValidationErrors:
    @pytest.mark.asyncio
    async def test_empty_question(self, mock_service: RouterAgentService):
        from app.agents.router.exceptions import RouterEmptyQuestionError

        with pytest.raises(RouterEmptyQuestionError):
            await mock_service.run("emp-001", RouterRunRequest(question="   "))

    @pytest.mark.asyncio
    async def test_unknown_insurance_type_from_model(self):
        provider = FakeRouterProvider(
            response=RouterLLMOutput(
                insurance_type="invalid_type",
                topic="test",
                route=RouteType.RETRIEVAL,
                routing_confidence=RoutingConfidence.HIGH,
                reasoning_summary="test",
            )
        )
        service = RouterAgentService(provider=provider)
        from app.agents.router.exceptions import RouterUnknownInsuranceTypeError

        with pytest.raises(RouterUnknownInsuranceTypeError):
            await service.run("emp-001", RouterRunRequest(question="Тестовый вопрос"))

    @pytest.mark.asyncio
    async def test_unknown_methodologist_group(self):
        provider = FakeRouterProvider(
            response=RouterLLMOutput(
                insurance_type="osago",
                topic="test",
                route=RouteType.METHODOLOGIST,
                methodologist_group="unknown_group",
                routing_confidence=RoutingConfidence.HIGH,
                reasoning_summary="test",
            )
        )
        service = RouterAgentService(provider=provider)
        from app.agents.router.exceptions import RouterUnknownMethodologistGroupError

        with pytest.raises(RouterUnknownMethodologistGroupError):
            await service.run("emp-001", RouterRunRequest(question="ОСАГО вопрос"))


class TestAgentConfigErrors:
    @pytest.mark.asyncio
    async def test_disabled_agent(self):
        from app.core.config import get_config

        config = get_config()
        config.agents.agents["router"].enabled = False
        service = RouterAgentService(provider=MockRouterProvider())
        from app.agents.router.exceptions import RouterAgentDisabledError

        with pytest.raises(RouterAgentDisabledError):
            await service.run("emp-001", RouterRunRequest(question="ОСАГО"))
        config.agents.agents["router"].enabled = True

    @pytest.mark.asyncio
    async def test_missing_prompt(self):
        service = RouterAgentService(provider=MockRouterProvider())
        from app.agents.router.exceptions import RouterMissingPromptError

        with patch.object(
            RouterAgentService,
            "_load_prompt",
            side_effect=RouterMissingPromptError("missing"),
        ):
            with pytest.raises(RouterMissingPromptError):
                await service.run("emp-001", RouterRunRequest(question="ОСАГО"))

    @pytest.mark.asyncio
    async def test_unknown_model(self):
        from app.core.config import get_config

        config = get_config()
        original = config.agents.agents["router"].model
        config.agents.agents["router"].model = "nonexistent-model"
        service = RouterAgentService(provider=MockRouterProvider())
        from app.agents.router.exceptions import RouterUnknownModelError

        with pytest.raises(RouterUnknownModelError):
            await service.run("emp-001", RouterRunRequest(question="ОСАГО"))
        config.agents.agents["router"].model = original


class TestRetryAndLogging:
    @pytest.mark.asyncio
    async def test_retry_on_transient_error(self):
        call_count = {"n": 0}

        class RetryProvider(FakeRouterProvider):
            async def route(self, *args, **kwargs):
                call_count["n"] += 1
                if call_count["n"] == 1:
                    raise RouterProviderUnavailableError("temporary")
                return RouterLLMOutput(
                    insurance_type="osago",
                    topic="ОСАГО",
                    route=RouteType.RETRIEVAL,
                    routing_confidence=RoutingConfidence.HIGH,
                    reasoning_summary="ok",
                )

        service = RouterAgentService(provider=RetryProvider())
        result = await service.run("emp-001", RouterRunRequest(question="ОСАГО выплата"))
        assert result.result.insurance_type == "osago"
        assert call_count["n"] == 2

    @pytest.mark.asyncio
    async def test_success_logging(self, mock_service: RouterAgentService):
        await mock_service.run("emp-001", RouterRunRequest(question="ОСАГО вопрос"))
        log_path = get_logs_dir() / "agent_runs.jsonl"
        assert log_path.exists()
        lines = log_path.read_text(encoding="utf-8").strip().split("\n")
        record = json.loads(lines[-1])
        assert record["status"] == "success"
        assert record["agent_id"] == "router"
        assert "OPENAI" not in json.dumps(record)
        assert "sk-" not in json.dumps(record)

    @pytest.mark.asyncio
    async def test_error_logging(self, mock_service: RouterAgentService):
        with pytest.raises(Exception):
            await mock_service.run_with_error_logging(
                "emp-001", RouterRunRequest(question="   ")
            )
        log_path = get_logs_dir() / "agent_runs.jsonl"
        assert log_path.exists()
        lines = log_path.read_text(encoding="utf-8").strip().split("\n")
        record = json.loads(lines[-1])
        assert record["status"] == "error"


class TestQuestionPersistence:
    @pytest.mark.asyncio
    async def test_save_routing_to_question(self, mock_service: RouterAgentService):
        qid = create_question_id()
        await mock_service.run(
            "emp-001",
            RouterRunRequest(question="ОСАГО выплата", question_id=qid),
        )
        questions = json.loads((get_data_dir() / "questions.json").read_text(encoding="utf-8"))
        saved = next(q for q in questions if q["id"] == qid)
        assert saved["insurance_type"] == "osago"
        assert saved["route"] == "retrieval"
        assert saved["methodologist_group"] == "osago_team"


class TestRouterAPI:
    def test_employee_access(self):
        token = _login("emp-001")
        app.dependency_overrides[get_router_service] = lambda: RouterAgentService(
            provider=MockRouterProvider()
        )
        response = client.post(
            "/api/agents/router/run",
            headers=_auth(token),
            json={"question": "ОСАГО выплата при ДТП"},
        )
        app.dependency_overrides.clear()
        assert response.status_code == 200
        assert response.json()["result"]["insurance_type"] == "osago"

    def test_admin_access(self):
        token = _login("admin-001")
        app.dependency_overrides[get_router_service] = lambda: RouterAgentService(
            provider=MockRouterProvider()
        )
        response = client.post(
            "/api/agents/router/run",
            headers=_auth(token),
            json={"question": "КАСКО угон"},
        )
        app.dependency_overrides.clear()
        assert response.status_code == 200

    def test_methodologist_access(self):
        token = _login("meth-001")
        app.dependency_overrides[get_router_service] = lambda: RouterAgentService(
            provider=MockRouterProvider()
        )
        response = client.post(
            "/api/agents/router/run",
            headers=_auth(token),
            json={"question": "ДМС полис клиника"},
        )
        app.dependency_overrides.clear()
        assert response.status_code == 200

    def test_config_no_secrets(self):
        token = _login("admin-001")
        response = client.get("/api/agents/router/config", headers=_auth(token))
        assert response.status_code == 200
        payload = response.text
        assert "sk-" not in payload
        assert "OPENROUTER_API_KEY" not in payload

    def test_empty_question_api(self):
        token = _login("emp-001")
        response = client.post(
            "/api/agents/router/run",
            headers=_auth(token),
            json={"question": ""},
        )
        assert response.status_code == 422
