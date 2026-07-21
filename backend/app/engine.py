import copy
import itertools
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

import networkx as nx


DATA_PATH = Path(__file__).parent / "data" / "environment.json"


class SimulationError(ValueError):
    pass


class RiskEngine:
    """Deterministic evidence engine. The model never calculates risk itself."""

    def __init__(self, data_path: Path = DATA_PATH) -> None:
        self.environment = json.loads(data_path.read_text())
        self.nodes = {node["id"]: node for node in self.environment["nodes"]}
        self.controls = {
            control["id"]: control for control in self.environment["controls"]
        }
        self.graph = nx.DiGraph()
        for node in self.environment["nodes"]:
            self.graph.add_node(node["id"], **node)
        for edge in self.environment["edges"]:
            self.graph.add_edge(edge["source"], edge["target"], **edge)

    def public_environment(self) -> Dict[str, Any]:
        return copy.deepcopy(self.environment)

    def control_states(self) -> Dict[str, bool]:
        return {
            control_id: bool(control["enabled"])
            for control_id, control in self.controls.items()
        }

    def _apply_changes(
        self, base: Dict[str, bool], changes: Iterable[Dict[str, Any]]
    ) -> Dict[str, bool]:
        states = dict(base)
        for change in changes:
            control_id = change["control_id"]
            if control_id not in self.controls:
                raise SimulationError("Unknown control: {0}".format(control_id))
            states[control_id] = bool(change["state"])
        return states

    @staticmethod
    def _edge_probability(edge: Dict[str, Any], states: Dict[str, bool]) -> float:
        probability = float(edge["base_probability"])
        for control_id, factors in edge.get("control_factors", {}).items():
            state_key = "enabled" if states.get(control_id, False) else "disabled"
            probability *= float(factors[state_key])
        return max(0.0, min(1.0, probability))

    @staticmethod
    def _window_probability(annual_probability: float, duration_hours: int) -> float:
        fraction = duration_hours / 8760.0
        return 1.0 - math.pow(1.0 - annual_probability, fraction)

    def _path_records(self, states: Dict[str, bool]) -> List[Dict[str, Any]]:
        sources = [node["id"] for node in self.environment["nodes"] if node.get("source")]
        targets = [node["id"] for node in self.environment["nodes"] if node.get("impact", 0) > 0]
        paths: List[Dict[str, Any]] = []

        for source in sources:
            for target in targets:
                if source == target or not nx.has_path(self.graph, source, target):
                    continue
                for node_path in nx.all_simple_paths(self.graph, source, target, cutoff=8):
                    probability = 1.0
                    techniques: List[str] = []
                    for left, right in zip(node_path, node_path[1:]):
                        edge = self.graph[left][right]
                        probability *= self._edge_probability(edge, states)
                        techniques.append(edge["technique"])
                    if probability <= 0:
                        continue
                    paths.append(
                        {
                            "nodes": node_path,
                            "labels": [self.nodes[node_id]["label"] for node_id in node_path],
                            "techniques": techniques,
                            "annual_probability": round(probability, 6),
                            "target": target,
                            "impact": int(self.nodes[target]["impact"]),
                            "expected_loss": round(probability * int(self.nodes[target]["impact"])),
                        }
                    )
        return sorted(paths, key=lambda item: item["expected_loss"], reverse=True)

    def _snapshot(self, states: Dict[str, bool], duration_hours: int) -> Dict[str, Any]:
        paths = self._path_records(states)
        by_target: Dict[str, List[float]] = {}
        for path in paths:
            by_target.setdefault(path["target"], []).append(path["annual_probability"])

        terminal_risks = []
        annual_expected_loss = 0.0
        window_expected_loss = 0.0
        for target, probabilities in by_target.items():
            annual_probability = 1.0
            for probability in probabilities:
                annual_probability *= 1.0 - probability
            annual_probability = 1.0 - annual_probability
            window_probability = self._window_probability(annual_probability, duration_hours)
            impact = int(self.nodes[target]["impact"])
            annual_expected_loss += annual_probability * impact
            window_expected_loss += window_probability * impact
            terminal_risks.append(
                {
                    "asset_id": target,
                    "asset": self.nodes[target]["label"],
                    "annual_probability": round(annual_probability, 4),
                    "window_probability": round(window_probability, 6),
                    "impact": impact,
                    "annual_expected_loss": round(annual_probability * impact),
                }
            )

        terminal_risks.sort(key=lambda item: item["annual_expected_loss"], reverse=True)
        return {
            "annual_expected_loss": round(annual_expected_loss),
            "window_expected_loss": round(window_expected_loss),
            "duration_hours": duration_hours,
            "terminal_risks": terminal_risks,
            "top_paths": paths[:5],
        }

    def simulate(
        self, changes: Iterable[Dict[str, Any]], duration_hours: int = 8760
    ) -> Dict[str, Any]:
        changes_list = list(changes)
        baseline_states = self.control_states()
        scenario_states = self._apply_changes(baseline_states, changes_list)
        baseline = self._snapshot(baseline_states, duration_hours)
        scenario = self._snapshot(scenario_states, duration_hours)

        delta = scenario["annual_expected_loss"] - baseline["annual_expected_loss"]
        relative = (
            delta / baseline["annual_expected_loss"]
            if baseline["annual_expected_loss"]
            else 0.0
        )
        affected_nodes = sorted(
            {
                node_id
                for path in scenario["top_paths"]
                for node_id in path["nodes"]
            }
        )
        return {
            "baseline": baseline,
            "scenario": scenario,
            "delta_annual_expected_loss": round(delta),
            "relative_change": round(relative, 3),
            "applied_changes": changes_list,
            "control_states": scenario_states,
            "affected_node_ids": affected_nodes,
            "assumptions": list(self.environment["assumptions"]),
        }

    def compare_mitigations(
        self,
        changes: Iterable[Dict[str, Any]],
        budget: int = 500_000,
        duration_hours: int = 8760,
    ) -> Dict[str, Any]:
        proposed = list(changes)
        scenario = self.simulate(proposed, duration_hours)
        starting_loss = scenario["scenario"]["annual_expected_loss"]
        rankings: List[Dict[str, Any]] = []
        portfolios: List[Dict[str, Any]] = []

        proposed_ids = {item["control_id"] for item in proposed}
        baseline_states = self.control_states()
        candidates = [
            control_id
            for control_id, control in self.controls.items()
            if not baseline_states[control_id]
            and control_id not in proposed_ids
            and control["cost"] <= budget
        ]
        if len(candidates) > 12:
            raise SimulationError("Eligible control catalogue exceeds optimizer safety limit")

        for size in range(1, len(candidates) + 1):
            for control_ids in itertools.combinations(candidates, size):
                total_cost = sum(self.controls[control_id]["cost"] for control_id in control_ids)
                if total_cost > budget:
                    continue
                candidate_changes = proposed + [
                    {"control_id": control_id, "state": True}
                    for control_id in control_ids
                ]
                candidate = self.simulate(candidate_changes, duration_hours)
                resulting_loss = candidate["scenario"]["annual_expected_loss"]
                reduction = max(0, starting_loss - resulting_loss)
                portfolios.append(
                    {
                        "control_ids": list(control_ids),
                        "controls": [
                            self.controls[control_id]["label"]
                            for control_id in control_ids
                        ],
                        "total_cost": total_cost,
                        "annual_risk_reduction": reduction,
                        "risk_reduction_percent": round(
                            reduction / starting_loss if starting_loss else 0.0, 3
                        ),
                        "risk_reduction_per_dollar": round(
                            reduction / total_cost if total_cost else 0.0, 4
                        ),
                        "resulting_annual_expected_loss": resulting_loss,
                    }
                )

        for portfolio in portfolios:
            if len(portfolio["control_ids"]) != 1:
                continue
            control_id = portfolio["control_ids"][0]
            control = self.controls[control_id]
            rankings.append(
                {
                    "control_id": control_id,
                    "control": control["label"],
                    "cost": control["cost"],
                    "annual_risk_reduction": portfolio["annual_risk_reduction"],
                    "risk_reduction_percent": portfolio["risk_reduction_percent"],
                    "risk_reduction_per_dollar": portfolio["risk_reduction_per_dollar"],
                    "resulting_annual_expected_loss": portfolio[
                        "resulting_annual_expected_loss"
                    ],
                }
            )
        rankings.sort(
            key=lambda item: (
                -item["risk_reduction_per_dollar"],
                -item["annual_risk_reduction"],
                item["cost"],
                item["control_id"],
            )
        )
        portfolios.sort(
            key=lambda item: (
                -item["annual_risk_reduction"],
                -item["risk_reduction_per_dollar"],
                item["total_cost"],
                tuple(item["control_ids"]),
            )
        )
        return {
            "budget": budget,
            "starting_annual_expected_loss": starting_loss,
            "rankings": rankings,
            "portfolios": portfolios,
            "note": "Rankings evaluate individual inactive controls; portfolios exhaustively evaluate valid inactive-control combinations within budget.",
        }


engine = RiskEngine()
