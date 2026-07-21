from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ControlChange(BaseModel):
    control_id: str
    state: bool


class SimulationRequest(BaseModel):
    changes: List[ControlChange] = Field(max_length=8)
    duration_hours: int = Field(default=8760, ge=1, le=8760)


class MitigationRequest(SimulationRequest):
    budget: int = Field(default=500_000, ge=0, le=5_000_000)


class AnalystRequest(BaseModel):
    message: str = Field(min_length=3, max_length=2_000)
    session_id: Optional[str] = Field(default=None, min_length=1, max_length=128)


class ToolTrace(BaseModel):
    tool: str
    arguments: Dict[str, Any]
    summary: str


class InvestigationPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario: Literal["mfa_exception", "patch_delay", "budget_optimization"]
    control_id: Optional[Literal["mfa", "vpn_patch"]]
    state: Optional[bool]
    duration_hours: int = Field(ge=1, le=8760)
    budget: int = Field(ge=0, le=5_000_000)
    focus: str = Field(min_length=1, max_length=240)


class SecurityDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario: Literal["mfa_exception", "patch_delay", "budget_optimization"]
    executive_summary: str
    recommendation: str
    confidence: Literal["low", "medium", "high"]
    assumptions: List[str]
    evidence: List[str]


class AnalystResponse(SecurityDecision):
    session_id: str
    mode: Literal["codex_subscription", "demo_fallback"]
    tool_trace: List[ToolTrace]
    simulation: Optional[Dict[str, Any]] = None
    comparison: Optional[Dict[str, Any]] = None
