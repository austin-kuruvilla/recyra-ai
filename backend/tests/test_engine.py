from app.engine import RiskEngine, SimulationError


def test_disabling_mfa_increases_risk():
    risk_engine = RiskEngine()
    result = risk_engine.simulate(
        [{"control_id": "mfa", "state": False}], duration_hours=24
    )

    assert result["scenario"]["annual_expected_loss"] > result["baseline"]["annual_expected_loss"]
    assert result["scenario"]["window_expected_loss"] > result["baseline"]["window_expected_loss"]
    assert "customer_db" in result["affected_node_ids"]


def test_patch_delay_increases_risk():
    risk_engine = RiskEngine()
    result = risk_engine.simulate(
        [{"control_id": "vpn_patch", "state": False}], duration_hours=720
    )

    assert result["delta_annual_expected_loss"] > 0


def test_simulation_is_deterministic():
    risk_engine = RiskEngine()
    request = [{"control_id": "segmentation", "state": True}]
    assert risk_engine.simulate(request) == risk_engine.simulate(request)


def test_unknown_control_is_rejected():
    risk_engine = RiskEngine()
    try:
        risk_engine.simulate([{"control_id": "magic", "state": True}])
    except SimulationError as exc:
        assert "Unknown control" in str(exc)
    else:
        raise AssertionError("Unknown control was accepted")


def test_mitigation_ranking_respects_budget():
    risk_engine = RiskEngine()
    result = risk_engine.compare_mitigations(
        [{"control_id": "mfa", "state": False}], budget=100_000
    )

    assert result["rankings"]
    assert all(item["cost"] <= 100_000 for item in result["rankings"])


def test_mitigation_ranking_excludes_controls_already_active():
    risk_engine = RiskEngine()
    result = risk_engine.compare_mitigations([], budget=500_000)

    assert {item["control_id"] for item in result["rankings"]} == {
        "passkeys",
        "segmentation",
    }


def test_mitigation_ranking_can_be_empty_for_zero_budget():
    risk_engine = RiskEngine()

    assert risk_engine.compare_mitigations([], budget=0)["rankings"] == []


def test_proposed_mfa_is_never_ranked_as_a_compensating_control():
    risk_engine = RiskEngine()
    result = risk_engine.compare_mitigations(
        [{"control_id": "mfa", "state": False}], budget=500_000
    )

    assert "mfa" not in {item["control_id"] for item in result["rankings"]}
    assert all("mfa" not in item["control_ids"] for item in result["portfolios"])


def test_proposed_vpn_patch_is_never_ranked_as_a_compensating_control():
    risk_engine = RiskEngine()
    result = risk_engine.compare_mitigations(
        [{"control_id": "vpn_patch", "state": False}], budget=500_000
    )

    assert "vpn_patch" not in {item["control_id"] for item in result["rankings"]}
    assert all("vpn_patch" not in item["control_ids"] for item in result["portfolios"])


def test_portfolios_respect_budget_and_only_include_inactive_controls():
    risk_engine = RiskEngine()
    result = risk_engine.compare_mitigations([], budget=160_000)

    assert result["portfolios"]
    assert all(item["total_cost"] <= 160_000 for item in result["portfolios"])
    assert all(
        set(item["control_ids"]).issubset({"passkeys", "segmentation"})
        for item in result["portfolios"]
    )


def test_portfolio_ranking_is_deterministic_and_models_control_interactions():
    risk_engine = RiskEngine()
    first = risk_engine.compare_mitigations([], budget=500_000)
    second = risk_engine.compare_mitigations([], budget=500_000)
    combined = next(
        item
        for item in first["portfolios"]
        if item["control_ids"] == ["passkeys", "segmentation"]
    )
    expected = risk_engine.simulate(
        [
            {"control_id": "passkeys", "state": True},
            {"control_id": "segmentation", "state": True},
        ]
    )

    assert first["portfolios"] == second["portfolios"]
    assert combined["total_cost"] == 255_000
    assert combined["resulting_annual_expected_loss"] == expected["scenario"][
        "annual_expected_loss"
    ]
