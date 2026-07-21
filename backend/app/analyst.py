import json
import logging
import os
import re
import uuid
from collections import OrderedDict
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv

from .engine import RiskEngine, engine
from .codex_adapter import CodexAdapter, CodexAdapterError
from .models import AnalystResponse, InvestigationPlan, ToolTrace


load_dotenv()

logger = logging.getLogger(__name__)

# Demo-only, process-local continuity. This is intentionally not durable and
# stores only the last user message plus compact structured decision context.
SESSION_LIMIT = 100
_sessions: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_sessions_lock = Lock()

def _tool_summary(name: str, result: Dict[str, Any]) -> str:
    if name == "inspect_environment":
        return "Inspected {0} assets and {1} controls.".format(
            len(result["nodes"]), len(result["controls"])
        )
    if name == "simulate_security_change":
        return "Calculated annual exposure change of ${0:,.0f}.".format(
            result["delta_annual_expected_loss"]
        )
    if name == "compare_mitigations":
        return "Ranked {0} eligible controls within budget.".format(
            len(result["rankings"])
        )
    return "Tool completed."


def _validate_plan(plan: InvestigationPlan) -> InvestigationPlan:
    if plan.scenario == "budget_optimization":
        if plan.control_id is not None or plan.state is not None:
            raise ValueError("Budget plans cannot propose a control change")
        if plan.duration_hours != 8760:
            raise ValueError("Budget plans must use annual comparison duration")
        return plan
    expected_control = "mfa" if plan.scenario == "mfa_exception" else "vpn_patch"
    if plan.control_id != expected_control or plan.state is not False:
        raise ValueError("Exception and patch plans must disable their matching control")
    return plan


def _dispatch_plan(
    plan: InvestigationPlan, risk_engine: RiskEngine
) -> Tuple[List[ToolTrace], Optional[Dict[str, Any]], Dict[str, Any]]:
    plan = _validate_plan(plan)
    environment = risk_engine.public_environment()
    traces = [
        ToolTrace(
            tool="inspect_environment",
            arguments={"focus": plan.focus},
            summary=_tool_summary("inspect_environment", environment),
        )
    ]
    if plan.scenario == "budget_optimization":
        comparison = risk_engine.compare_mitigations([], plan.budget, plan.duration_hours)
        traces.append(
            ToolTrace(
                tool="compare_mitigations",
                arguments={
                    "proposed_control_id": None,
                    "proposed_state": None,
                    "budget": plan.budget,
                    "duration_hours": plan.duration_hours,
                },
                summary=_tool_summary("compare_mitigations", comparison),
            )
        )
        return traces, None, comparison
    changes = [{"control_id": plan.control_id, "state": plan.state}]
    simulation = risk_engine.simulate(changes, plan.duration_hours)
    traces.append(
        ToolTrace(
            tool="simulate_security_change",
            arguments={
                "control_id": plan.control_id,
                "state": plan.state,
                "duration_hours": plan.duration_hours,
                "scope": plan.focus,
            },
            summary=_tool_summary("simulate_security_change", simulation),
        )
    )
    comparison = risk_engine.compare_mitigations(changes, plan.budget, plan.duration_hours)
    traces.append(
        ToolTrace(
            tool="compare_mitigations",
            arguments={
                "proposed_control_id": plan.control_id,
                "proposed_state": plan.state,
                "budget": plan.budget,
                "duration_hours": plan.duration_hours,
            },
            summary=_tool_summary("compare_mitigations", comparison),
        )
    )
    return traces, simulation, comparison


def _extract_budget_optional(message: str) -> Optional[int]:
    lower = message.lower()
    match = re.search(r"\$\s*([0-9]+(?:\.[0-9]+)?)\s*([km])?\b|\b([0-9]+(?:\.[0-9]+)?)\s*([km])\b", lower)
    if not match:
        match = re.search(r"\b(?:budget|invest|spend|fund)\s+(?:of\s+)?([0-9]+(?:\.[0-9]+)?)(?!\s*(?:hours?|hrs?|days?|weeks?|months?|years?)\b)", lower)
    if not match:
        return None
    groups = match.groups()
    value = float(next(group for group in groups if group and group not in {"k", "m"}))
    suffix = next((group for group in groups if group in {"k", "m"}), None)
    if suffix == "k":
        value *= 1_000
    elif suffix == "m":
        value *= 1_000_000
    return max(0, min(int(value), 5_000_000))


def _extract_budget(message: str) -> int:
    return _extract_budget_optional(message) or 500_000


def _extract_duration_hours(message: str) -> Optional[int]:
    match = re.search(r"\b(\d+)\s*(hours?|hrs?|days?|weeks?)\b", message.lower())
    if not match:
        return None
    value = int(match.group(1))
    unit = match.group(2)
    if unit.startswith("day"):
        value *= 24
    elif unit.startswith("week"):
        value *= 168
    return max(1, min(value, 8760))


def _explicit_scenario(message: str) -> Optional[str]:
    lower = message.lower()
    if any(term in lower for term in ["budget", "invest", "spend", "fund", "$"]):
        return "budget_optimization"
    if any(term in lower for term in ["patch", "vpn", "postpone", "delay"]):
        return "patch_delay"
    if any(term in lower for term in ["mfa", "multi-factor", "multifactor"]):
        return "mfa_exception"
    return None


def _grounded_fields(scenario: str, risk_engine: RiskEngine, simulation: Optional[Dict[str, Any]], comparison: Dict[str, Any]) -> Dict[str, Any]:
    assumptions = list(risk_engine.environment["assumptions"])
    if scenario == "budget_optimization":
        leader = comparison["portfolios"][0] if comparison["portfolios"] else None
        evidence = ["Starting modeled annual exposure: ${0:,.0f}.".format(comparison["starting_annual_expected_loss"])]
        if leader:
            evidence.append("Recommended portfolio: {0} for ${1:,.0f}.".format(", ".join(leader["controls"]), leader["total_cost"]))
            recommendation = "Prioritize {0} for a total cost of ${1:,.0f}.".format(", ".join(leader["controls"]), leader["total_cost"])
        else:
            recommendation = "Increase the budget or reassess an existing control before making an investment decision."
        return {"assumptions": assumptions, "evidence": evidence, "recommendation": recommendation}
    top = comparison["rankings"][0] if comparison["rankings"] else None
    evidence = ["Annual modeled exposure changes from ${0:,.0f} to ${1:,.0f}.".format(simulation["baseline"]["annual_expected_loss"], simulation["scenario"]["annual_expected_loss"]), "Expected exposure during the {0}-hour window changes from ${1:,.0f} to ${2:,.0f}.".format(simulation["scenario"]["duration_hours"], simulation["baseline"]["window_expected_loss"], simulation["scenario"]["window_expected_loss"])]
    recommendation = "Do not approve the change as proposed."
    if top:
        recommendation += " Use {0} as the leading compensating control.".format(top["control"])
    return {"assumptions": assumptions, "evidence": evidence, "recommendation": recommendation}


def _new_session_id() -> str:
    return uuid.uuid4().hex


def _load_session(session_id: Optional[str]) -> Tuple[str, Optional[Dict[str, Any]]]:
    if not session_id:
        return _new_session_id(), None
    with _sessions_lock:
        entry = _sessions.get(session_id)
        if entry is None:
            return _new_session_id(), None
        _sessions.move_to_end(session_id)
        return session_id, dict(entry["context"])


def _remember_session(
    session_id: str, message: str, response: AnalystResponse
) -> AnalystResponse:
    context: Dict[str, Any] = {"scenario": response.scenario}
    if response.simulation:
        context["duration_hours"] = response.simulation["scenario"]["duration_hours"]
        changes = response.simulation.get("applied_changes", [])
        if changes:
            context["control_id"] = changes[0]["control_id"]
            context["state"] = changes[0]["state"]
    if response.comparison:
        context["budget"] = response.comparison["budget"]
    with _sessions_lock:
        _sessions[session_id] = {"message": message, "context": context}
        _sessions.move_to_end(session_id)
        while len(_sessions) > SESSION_LIMIT:
            _sessions.popitem(last=False)
    return response


def _has_required_tool_evidence(scenario: str, traces: List[ToolTrace]) -> bool:
    tools_used = {trace.tool for trace in traces}
    required = {"inspect_environment", "compare_mitigations"}
    if scenario in {"mfa_exception", "patch_delay"}:
        required.add("simulate_security_change")
    return required.issubset(tools_used)


def _fallback_analysis(
    message: str,
    risk_engine: RiskEngine,
    session_id: str,
    prior_context: Optional[Dict[str, Any]] = None,
) -> AnalystResponse:
    lower = message.lower()
    environment = risk_engine.public_environment()
    trace = [
        ToolTrace(
            tool="inspect_environment",
            arguments={"focus": message[:120]},
            summary=_tool_summary("inspect_environment", environment),
        )
    ]

    explicit = _explicit_scenario(message)
    if explicit == "budget_optimization" or (explicit is None and (prior_context or {}).get("scenario") == "budget_optimization"):
        budget = _extract_budget_optional(message) or (prior_context or {}).get("budget", 500_000)
        comparison = risk_engine.compare_mitigations([], budget, 8760)
        trace.append(
            ToolTrace(
                tool="compare_mitigations",
                arguments={"budget": budget, "duration_hours": 8760},
                summary=_tool_summary("compare_mitigations", comparison),
            )
        )
        if not comparison["rankings"]:
            return AnalystResponse(
                session_id=session_id,
                mode="demo_fallback",
                scenario="budget_optimization",
                executive_summary="No additional control in the curated model fits the stated budget.",
                recommendation="Increase the budget or reassess an existing control before making an investment decision.",
                confidence="medium",
                assumptions=list(risk_engine.environment["assumptions"]),
                evidence=[
                    "Starting modeled annual exposure: ${0:,.0f}.".format(
                        comparison["starting_annual_expected_loss"]
                    ),
                    "No eligible additional control fits the ${0:,.0f} budget.".format(
                        budget
                    ),
                ],
                tool_trace=trace,
                comparison=comparison,
            )
        leader = comparison["portfolios"][0]
        controls = ", ".join(leader["controls"])
        return AnalystResponse(
            session_id=session_id,
            mode="demo_fallback",
            scenario="budget_optimization",
            executive_summary="The strongest modeled risk-reduction portfolio is {0}.".format(
                controls
            ),
            recommendation="Prioritize {0} for a total cost of ${1:,.0f}; it produces ${2:,.0f} in modeled annual risk reduction.".format(
                controls, leader["total_cost"], leader["annual_risk_reduction"]
            ),
            confidence="medium",
            assumptions=list(risk_engine.environment["assumptions"]),
            evidence=[
                "Starting modeled annual exposure: ${0:,.0f}.".format(comparison["starting_annual_expected_loss"]),
                "Recommended portfolio: {0} for ${1:,.0f}.".format(
                    controls, leader["total_cost"]
                ),
                "Modeled annual risk reduction: ${0:,.0f} ({1:.1%}).".format(
                    leader["annual_risk_reduction"], leader["risk_reduction_percent"]
                ),
            ],
            tool_trace=trace,
            comparison=comparison,
        )

    requested_duration = _extract_duration_hours(message)
    prior_scenario = (prior_context or {}).get("scenario")
    is_follow_up = explicit is None and prior_scenario in {"mfa_exception", "patch_delay"}
    if is_follow_up:
        scenario_name = prior_scenario
        control_id = (prior_context or {}).get(
            "control_id", "vpn_patch" if scenario_name == "patch_delay" else "mfa"
        )
        duration = requested_duration or (prior_context or {}).get("duration_hours", 24)
        is_patch = scenario_name == "patch_delay"
    else:
        is_patch = explicit == "patch_delay"
        scenario_name = "patch_delay" if is_patch else "mfa_exception"
        control_id = "vpn_patch" if is_patch else "mfa"
        duration = requested_duration or (720 if is_patch else 24)
    simulation = risk_engine.simulate(
        [{"control_id": control_id, "state": False}], duration
    )
    trace.append(
        ToolTrace(
            tool="simulate_security_change",
            arguments={
                "control_id": control_id,
                "state": False,
                "duration_hours": duration,
                "scope": "curated demo scope",
            },
            summary=_tool_summary("simulate_security_change", simulation),
        )
    )
    comparison = risk_engine.compare_mitigations(
        [{"control_id": control_id, "state": False}], 500_000, duration
    )
    trace.append(
        ToolTrace(
            tool="compare_mitigations",
            arguments={
                "proposed_control_id": control_id,
                "proposed_state": False,
                "budget": 500_000,
                "duration_hours": duration,
            },
            summary=_tool_summary("compare_mitigations", comparison),
        )
    )
    top_control = comparison["rankings"][0] if comparison["rankings"] else None
    executive_summary = (
        "Delaying the VPN patch materially increases modeled exposure across the identity-to-data attack paths."
        if is_patch
        else "Disabling MFA materially increases modeled exposure across the identity-to-data attack paths."
    )
    recommendation = (
        "Do not approve the change as proposed. Use {0} as the leading compensating control and require a time-bounded exception with explicit review.".format(
            top_control["control"]
        )
        if top_control
        else "Do not approve the change as proposed. No eligible compensating control fits the modeled budget; retain the current protection."
    )
    return AnalystResponse(
        session_id=session_id,
        mode="demo_fallback",
        scenario=scenario_name,
        executive_summary=executive_summary,
        recommendation=recommendation,
        confidence="medium",
        assumptions=list(risk_engine.environment["assumptions"]),
        evidence=[
            "Annual modeled exposure changes from ${0:,.0f} to ${1:,.0f}.".format(simulation["baseline"]["annual_expected_loss"], simulation["scenario"]["annual_expected_loss"]),
            "Expected exposure during the {0}-hour window changes from ${1:,.0f} to ${2:,.0f}.".format(duration, simulation["baseline"]["window_expected_loss"], simulation["scenario"]["window_expected_loss"]),
            (
                "The highest-value modeled compensating control is {0}.".format(
                    top_control["control"]
                )
                if top_control
                else "No eligible additional control fits the modeled budget."
            ),
        ],
        tool_trace=trace,
        simulation=simulation,
        comparison=comparison,
    )


def analyze(
    message: str,
    session_id: Optional[str] = None,
    risk_engine: RiskEngine = engine,
    adapter: Optional[CodexAdapter] = None,
) -> AnalystResponse:
    active_session_id, prior_context = _load_session(session_id)
    enabled = os.getenv("CODEX_ANALYST_ENABLED", "true").lower() not in {
        "0", "false", "no", "off"
    }
    if not enabled:
        response = _fallback_analysis(message, risk_engine, active_session_id, prior_context)
        return _remember_session(active_session_id, message, response)
    provider = None
    sdk_session = None
    try:
        provider = adapter or CodexAdapter(os.getenv("CODEX_MODEL", "gpt-5.6-sol"))
        sdk_session, plan = provider.plan(message, prior_context)
        traces, simulation, comparison = _dispatch_plan(plan, risk_engine)
        if not _has_required_tool_evidence(plan.scenario, traces):
            raise CodexAdapterError("missing_deterministic_evidence")
        decision = provider.narrate(
            sdk_session,
            message,
            plan,
            {
                "environment": risk_engine.public_environment(),
                "simulation": simulation,
                "comparison": comparison,
            },
        )
        if decision.scenario != plan.scenario:
            raise CodexAdapterError("scenario_mismatch")
        if re.search(r"\d", decision.executive_summary + decision.recommendation):
            raise CodexAdapterError("unsupported_numeric_prose")
        grounded = _grounded_fields(plan.scenario, risk_engine, simulation, comparison)
        response = AnalystResponse(
            session_id=active_session_id,
            mode="codex_subscription",
            tool_trace=traces,
            simulation=simulation,
            comparison=comparison,
            scenario=decision.scenario,
            executive_summary=decision.executive_summary,
            recommendation=grounded["recommendation"],
            confidence=decision.confidence,
            assumptions=grounded["assumptions"],
            evidence=grounded["evidence"],
        )
        return _remember_session(active_session_id, message, response)
    except Exception as exc:
        if os.getenv("CODEX_DEBUG_ERRORS", "false").lower() in {"1", "true", "yes"}:
            logger.exception("Codex subscription adapter failed")
        else:
            logger.warning("Codex subscription adapter failed; using deterministic fallback (%s)", type(exc).__name__)
        response = _fallback_analysis(message, risk_engine, active_session_id, prior_context)
        return _remember_session(active_session_id, message, response)
    finally:
        if provider is not None and sdk_session is not None:
            close = getattr(provider, "close", None)
            if close:
                try:
                    close(sdk_session)
                except Exception as exc:
                    logger.warning("Codex subscription adapter close failed (%s)", type(exc).__name__)
