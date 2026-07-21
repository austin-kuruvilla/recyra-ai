"""Run deterministic, no-network checks for all hackathon demo prompts."""

import os
from typing import Any, Dict

from app.analyst import analyze

from .fixtures import EVAL_CASES


def _assert_primary(name: str, response: Any, fixture: Dict[str, Any]) -> None:
    assert response.scenario == fixture["scenario"], name
    assert response.evidence, name
    assert fixture["required_tools"].issubset(
        {trace.tool for trace in response.tool_trace}
    ), name
    if response.simulation:
        assert (
            response.simulation["scenario"]["annual_expected_loss"]
            > response.simulation["baseline"]["annual_expected_loss"]
        ), name
    if response.comparison:
        budget = fixture.get("budget", response.comparison["budget"])
        assert response.comparison["budget"] == budget, name
        assert all(
            portfolio["total_cost"] <= budget
            for portfolio in response.comparison["portfolios"]
        ), name


def run() -> None:
    original_enabled = os.environ.get("CODEX_ANALYST_ENABLED")
    os.environ["CODEX_ANALYST_ENABLED"] = "false"
    try:
        mfa = analyze(EVAL_CASES["mfa_primary"]["message"])
        patch = analyze(EVAL_CASES["patch_primary"]["message"])
        budget = analyze(EVAL_CASES["budget_primary"]["message"])
        for name, response in (("mfa_primary", mfa), ("patch_primary", patch), ("budget_primary", budget)):
            _assert_primary(name, response, EVAL_CASES[name])

        mfa_follow_up = analyze(
            EVAL_CASES["mfa_follow_up"]["message"], session_id=mfa.session_id
        )
        patch_follow_up = analyze(
            EVAL_CASES["patch_follow_up"]["message"], session_id=patch.session_id
        )
        budget_follow_up = analyze(
            EVAL_CASES["budget_follow_up"]["message"], session_id=budget.session_id
        )
        for name, response, previous in (
            ("mfa_follow_up", mfa_follow_up, mfa),
            ("patch_follow_up", patch_follow_up, patch),
            ("budget_follow_up", budget_follow_up, budget),
        ):
            fixture = EVAL_CASES[name]
            assert response.session_id == previous.session_id, name
            assert response.scenario == fixture["scenario"], name
            assert response.evidence, name
            if "duration_hours" in fixture:
                assert response.simulation["scenario"]["duration_hours"] == fixture["duration_hours"], name
            if "budget" in fixture:
                assert response.comparison["budget"] == fixture["budget"], name
                assert all(
                    portfolio["total_cost"] <= fixture["budget"]
                    for portfolio in response.comparison["portfolios"]
                ), name
        print("6 deterministic demo evals passed")
    finally:
        if original_enabled is None:
            os.environ.pop("CODEX_ANALYST_ENABLED", None)
        else:
            os.environ["CODEX_ANALYST_ENABLED"] = original_enabled


if __name__ == "__main__":
    run()
