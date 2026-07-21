export type EnvironmentNode = {
  id: string;
  label: string;
  kind: string;
  impact: number;
  source?: boolean;
};

export type EnvironmentEdge = {
  source: string;
  target: string;
  technique: string;
  base_probability: number;
};

export type Control = {
  id: string;
  label: string;
  enabled: boolean;
  cost: number;
};

export type Environment = {
  name: string;
  description: string;
  assumptions: string[];
  nodes: EnvironmentNode[];
  edges: EnvironmentEdge[];
  controls: Control[];
};

export type PathRecord = {
  nodes: string[];
  labels: string[];
  techniques: string[];
  annual_probability: number;
  target: string;
  impact: number;
  expected_loss: number;
};

export type RiskSnapshot = {
  annual_expected_loss: number;
  window_expected_loss: number;
  duration_hours: number;
  top_paths: PathRecord[];
};

export type Simulation = {
  baseline: RiskSnapshot;
  scenario: RiskSnapshot;
  delta_annual_expected_loss: number;
  relative_change: number;
  affected_node_ids: string[];
};

export type Ranking = {
  control_id: string;
  control: string;
  cost: number;
  annual_risk_reduction: number;
  risk_reduction_percent: number;
  risk_reduction_per_dollar: number;
  resulting_annual_expected_loss: number;
};

export type Portfolio = {
  control_ids: string[];
  controls: string[];
  total_cost: number;
  annual_risk_reduction: number;
  risk_reduction_percent: number;
  risk_reduction_per_dollar: number;
  resulting_annual_expected_loss: number;
};

export type Comparison = {
  budget: number;
  starting_annual_expected_loss: number;
  rankings: Ranking[];
  portfolios: Portfolio[];
};

export type AnalystResult = {
  session_id: string;
  mode: "codex_subscription" | "demo_fallback";
  scenario: "mfa_exception" | "patch_delay" | "budget_optimization";
  executive_summary: string;
  recommendation: string;
  confidence: "low" | "medium" | "high";
  assumptions: string[];
  evidence: string[];
  tool_trace: Array<{ tool: string; arguments: Record<string, unknown>; summary: string }>;
  simulation?: Simulation;
  comparison?: Comparison;
};
