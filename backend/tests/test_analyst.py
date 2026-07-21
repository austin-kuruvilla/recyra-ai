import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.analyst import _dispatch_plan, _extract_budget, _extract_duration_hours, _validate_plan, analyze
from app.codex_adapter import CodexAdapter, CodexAdapterError, DEVELOPER_INSTRUCTIONS, has_prohibited_tool_activity
from app.engine import RiskEngine
from app.main import app
from app.models import InvestigationPlan, SecurityDecision


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CODEX_ANALYST_ENABLED", "false")
    return TestClient(app)


def test_session_is_created_and_mfa_follow_up_preserves_scenario(client):
    initial = client.post(
        "/api/analyst/message",
        json={"message": "Can the CFO disable MFA while travelling?"},
    )
    assert initial.status_code == 200
    session_id = initial.json()["session_id"]

    follow_up = client.post(
        "/api/analyst/message",
        json={"message": "Make it 48 hours.", "session_id": session_id},
    )
    body = follow_up.json()
    assert follow_up.status_code == 200
    assert body["session_id"] == session_id
    assert body["scenario"] == "mfa_exception"
    assert body["executive_summary"].startswith("Disabling MFA")
    assert body["simulation"]["scenario"]["duration_hours"] == 48


def test_patch_follow_up_parses_days_from_prior_session(client):
    initial = client.post(
        "/api/analyst/message",
        json={"message": "Can we delay the VPN patch for 30 days?"},
    )
    session_id = initial.json()["session_id"]

    follow_up = client.post(
        "/api/analyst/message",
        json={"message": "What if only 7 days?", "session_id": session_id},
    )
    body = follow_up.json()
    assert body["scenario"] == "patch_delay"
    assert body["executive_summary"].startswith("Delaying the VPN patch")
    assert body["simulation"]["scenario"]["duration_hours"] == 168


def test_unknown_session_starts_a_fresh_session_without_error(client):
    response = client.post(
        "/api/analyst/message",
        json={"message": "Make it 48 hours.", "session_id": "unknown-session"},
    )
    body = response.json()

    assert response.status_code == 200
    assert body["session_id"] != "unknown-session"
    assert body["scenario"] == "mfa_exception"


def test_budget_follow_up_preserves_budget_scenario(client):
    initial = client.post(
        "/api/analyst/message",
        json={"message": "I have $500K to invest in security."},
    )
    session_id = initial.json()["session_id"]

    follow_up = client.post(
        "/api/analyst/message",
        json={"message": "Make the budget $300K.", "session_id": session_id},
    )
    body = follow_up.json()
    assert follow_up.status_code == 200
    assert body["scenario"] == "budget_optimization"
    assert body["comparison"]["budget"] == 300_000


def test_plan_validation_and_deterministic_dispatch():
    plan = InvestigationPlan(
        scenario="mfa_exception", control_id="mfa", state=False,
        duration_hours=24, budget=500_000, focus="CFO MFA exception",
    )
    traces, simulation, comparison = _dispatch_plan(_validate_plan(plan), RiskEngine())
    assert [trace.tool for trace in traces] == [
        "inspect_environment", "simulate_security_change", "compare_mitigations"
    ]
    assert simulation and comparison
    with pytest.raises(ValueError):
        _validate_plan(plan.model_copy(update={"control_id": "vpn_patch"}))


class FakeAdapter:
    def plan(self, message, prior_context):
        return object(), InvestigationPlan(
            scenario="budget_optimization", control_id=None, state=None,
            duration_hours=8760, budget=300_000, focus="budget decision",
        )

    def narrate(self, thread, message, plan, evidence):
        return SecurityDecision(
            scenario=plan.scenario, executive_summary="Portfolio selected.",
            recommendation="Fund the top portfolio.", confidence="medium",
            assumptions=["Illustrative model."], evidence=["Deterministic comparison completed."],
        )


def test_mocked_codex_adapter_success_and_failure_fallback(monkeypatch):
    monkeypatch.setenv("CODEX_ANALYST_ENABLED", "true")
    success = analyze("I have $300K to invest.", adapter=FakeAdapter())
    assert success.mode == "codex_subscription"
    assert success.comparison["budget"] == 300_000

    class FailingAdapter:
        def plan(self, message, prior_context):
            raise RuntimeError("no login")

    failure = analyze("I have $300K to invest.", adapter=FailingAdapter())
    assert failure.mode == "demo_fallback"


class ClosingAdapter(FakeAdapter):
    def __init__(self, invalid_plan=False):
        self.closed = 0
        self.invalid_plan = invalid_plan

    def plan(self, message, prior_context):
        session, plan = super().plan(message, prior_context)
        if self.invalid_plan:
            plan = plan.model_copy(update={"control_id": "mfa", "state": False})
        return session, plan

    def close(self, session):
        self.closed += 1


def test_adapter_session_is_closed_on_success_and_invalid_plan(monkeypatch):
    monkeypatch.setenv("CODEX_ANALYST_ENABLED", "true")
    success = ClosingAdapter()
    assert analyze("I have $300K to invest.", adapter=success).mode == "codex_subscription"
    assert success.closed == 1

    invalid = ClosingAdapter(invalid_plan=True)
    assert analyze("I have $300K to invest.", adapter=invalid).mode == "demo_fallback"
    assert invalid.closed == 1


def test_prohibited_sdk_activity_helper():
    class Result:
        items = [{"type": "command_execution"}]

    class SafeResult:
        items = [{"type": "assistant_message"}]

    assert has_prohibited_tool_activity(Result())
    assert not has_prohibited_tool_activity(SafeResult())


def test_sdk_schemas_forbid_extras():
    assert InvestigationPlan.model_json_schema()["additionalProperties"] is False
    assert SecurityDecision.model_json_schema()["additionalProperties"] is False
    with pytest.raises(ValueError):
        InvestigationPlan.model_validate(
            {
                "scenario": "budget_optimization", "control_id": None, "state": None,
                "duration_hours": 8760, "budget": 1, "focus": "budget", "extra": True,
            }
        )


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("budget $500", 500), ("budget $500K", 500_000), ("invest 500k", 500_000),
        ("budget 300000", 300_000), ("I want to invest for 2 years", 500_000),
        ("no amount supplied", 500_000),
    ],
)
def test_budget_parser_only_accepts_money_syntax(message, expected):
    assert _extract_budget(message) == expected


def test_duration_parser_supports_weeks():
    assert _extract_duration_hours("2 weeks") == 336


def test_thread_start_closes_partially_created_client(monkeypatch):
    class Client:
        closed = 0

        def thread_start(self, **kwargs):
            raise RuntimeError("thread start failed")

        def close(self):
            self.closed += 1

    client = Client()
    fake_sdk = SimpleNamespace(
        ApprovalMode=SimpleNamespace(deny_all="deny_all"),
        Sandbox=SimpleNamespace(read_only="read_only"),
        Codex=lambda config: client,
        CodexConfig=lambda: object(),
    )
    monkeypatch.setitem(sys.modules, "openai_codex", fake_sdk)
    with pytest.raises(CodexAdapterError):
        CodexAdapter("gpt-5.6-sol")._thread()
    assert client.closed == 1


def test_api_environment_simulate_compare_and_validation(client):
    assert client.get("/api/environment").status_code == 200
    assert client.post("/api/simulate", json={"changes": [{"control_id": "mfa", "state": False}]}).status_code == 200
    assert client.post("/api/compare", json={"changes": [], "budget": 500_000}).status_code == 200
    assert client.post("/api/compare", json={"changes": [], "budget": 5_000_001}).status_code == 422
    assert client.post("/api/simulate", json={"changes": [{"control_id": "mfa", "state": True}] * 9}).status_code == 422
    assert client.post("/api/simulate", json={"changes": [{"control_id": "unknown", "state": True}]}).status_code == 400


def test_follow_up_intent_and_duration_regressions(client):
    patch = client.post("/api/analyst/message", json={"message": "Delay the VPN patch for 30 days."}).json()
    session = patch["session_id"]
    weeks = client.post("/api/analyst/message", json={"message": "Make it 2 weeks.", "session_id": session}).json()
    assert weeks["scenario"] == "patch_delay" and weeks["simulation"]["scenario"]["duration_hours"] == 336
    ambiguous = client.post("/api/analyst/message", json={"message": "Make it safer.", "session_id": session}).json()
    assert ambiguous["scenario"] == "patch_delay" and ambiguous["simulation"]["scenario"]["duration_hours"] == 336
    mfa = client.post("/api/analyst/message", json={"message": "Use MFA instead.", "session_id": session}).json()
    assert mfa["scenario"] == "mfa_exception"
    budget = client.post("/api/analyst/message", json={"message": "I have $300K to invest."}).json()
    retained = client.post("/api/analyst/message", json={"message": "Which choice is best?", "session_id": budget["session_id"]}).json()
    assert retained["scenario"] == "budget_optimization" and retained["comparison"]["budget"] == 300_000


def test_codex_prompt_and_grounding_replacement(monkeypatch):
    monkeypatch.setenv("CODEX_ANALYST_ENABLED", "true")
    assert "Do not include digits" in DEVELOPER_INSTRUCTIONS
    class GroundedAdapter(ClosingAdapter):
        def narrate(self, thread, message, plan, evidence):
            return SecurityDecision(scenario=plan.scenario, executive_summary="Qualitative decision.", recommendation="Fake recommendation.", confidence="high", assumptions=["fake"], evidence=["fake"])
    result = analyze("I have $300K to invest.", adapter=GroundedAdapter())
    assert result.mode == "codex_subscription" and result.recommendation != "Fake recommendation." and result.assumptions != ["fake"]
    class DigitsAdapter(GroundedAdapter):
        def narrate(self, thread, message, plan, evidence):
            return SecurityDecision(scenario=plan.scenario, executive_summary="Use 2 controls.", recommendation="Fake.", confidence="high", assumptions=[], evidence=[])
    assert analyze("I have $300K to invest.", adapter=DigitsAdapter()).mode == "demo_fallback"


def test_missing_evidence_guard_closes_session(monkeypatch):
    monkeypatch.setenv("CODEX_ANALYST_ENABLED", "true")
    adapter = ClosingAdapter()
    monkeypatch.setattr("app.analyst._dispatch_plan", lambda plan, engine: ([], None, {"budget": 300_000, "rankings": [], "portfolios": []}))
    assert analyze("I have $300K to invest.", adapter=adapter).mode == "demo_fallback"
    assert adapter.closed == 1


def test_optimizer_catalogue_safety_guard(monkeypatch):
    risk_engine = RiskEngine()
    for index in range(13):
        risk_engine.controls[f"extra_{index}"] = {"id": f"extra_{index}", "enabled": False, "cost": 1, "label": "Extra"}
    with pytest.raises(Exception, match="catalogue"):
        risk_engine.compare_mitigations([], 500_000)
