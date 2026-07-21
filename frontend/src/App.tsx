import {
  BrainCircuit,
  CheckCircle2,
  ChevronRight,
  CircleDollarSign,
  Clock3,
  Network,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
  TriangleAlert,
} from "lucide-react";
import { FormEvent, lazy, Suspense, useEffect, useMemo, useState } from "react";
import { askAnalyst, getEnvironment } from "./api";
import type { AnalystResult, Environment } from "./types";

const AttackGraph = lazy(() => import("./components/AttackGraph").then((module) => ({ default: module.AttackGraph })));

const SCENARIOS = [
  { id: "mfa", label: "MFA exception", icon: ShieldCheck, prompt: "Our CFO is travelling tomorrow and wants MFA disabled. Can we do that safely?" },
  { id: "patch", label: "Patch delay", icon: Clock3, prompt: "The VPN patch will cause downtime. Can we postpone it for 30 days?" },
  { id: "budget", label: "$500K strategy", icon: CircleDollarSign, prompt: "I have $500K. Where should I invest it to reduce the most security risk?" },
] as const;

type ScenarioId = (typeof SCENARIOS)[number]["id"];
type Turn = { message: string; result: AnalystResult };
type View = "executive" | "technical";

const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const formatMoney = (value?: number) => value === undefined ? "—" : money.format(value);

function App() {
  const [environment, setEnvironment] = useState<Environment | null>(null);
  const [result, setResult] = useState<AnalystResult | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [sessionIds, setSessionIds] = useState<Partial<Record<ScenarioId, string>>>({});
  const [message, setMessage] = useState<string>(SCENARIOS[0].prompt);
  const [activeScenario, setActiveScenario] = useState<ScenarioId>("mfa");
  const [view, setView] = useState<View>("executive");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getEnvironment().then(setEnvironment).catch(() => setError("Start the FastAPI backend on port 8000 to load the environment."));
  }, []);

  const topPath = result?.simulation?.scenario.top_paths[0];
  const portfolio = result?.comparison?.portfolios[0];
  const leadingControl = result?.comparison?.rankings[0];
  const affectedNodeIds = useMemo(() => result?.simulation?.affected_node_ids ?? [], [result]);
  const pathNodeIds = topPath?.nodes ?? [];
  const isBudget = result?.scenario === "budget_optimization";
  const scenarioDuration = result?.simulation?.scenario.duration_hours;
  const windowCaption = (value?: number) => scenarioDuration
    ? `${scenarioDuration}h window: ${formatMoney(value)}`
    : "Run a scenario";
  const metricCards = isBudget
    ? [
        ["Current exposure", formatMoney(result?.comparison?.starting_annual_expected_loss), "Modeled annual loss"],
        ["Recommended cost", formatMoney(portfolio?.total_cost), "Portfolio investment"],
        ["Resulting exposure", formatMoney(portfolio?.resulting_annual_expected_loss), "After recommended portfolio"],
        ["Annual reduction", formatMoney(portfolio?.annual_risk_reduction), portfolio ? `${Math.round(portfolio.risk_reduction_percent * 100)}% modeled reduction` : "Run budget analysis"],
      ]
    : [
        ["Baseline exposure", formatMoney(result?.simulation?.baseline.annual_expected_loss), windowCaption(result?.simulation?.baseline.window_expected_loss)],
        ["Proposal exposure", formatMoney(result?.simulation?.scenario.annual_expected_loss), result?.simulation ? `${Math.round(result.simulation.relative_change * 100)}% annual · ${windowCaption(result.simulation.scenario.window_expected_loss)}` : "Run a scenario"],
        ["Recommended exposure", formatMoney(leadingControl?.resulting_annual_expected_loss), leadingControl ? leadingControl.control : "Run mitigation comparison"],
      ];

  async function runAnalysis(event?: FormEvent) {
    event?.preventDefault();
    const submittedMessage = message.trim();
    if (!submittedMessage) return;
    setLoading(true);
    setError(null);
    try {
      const next = await askAnalyst(submittedMessage, sessionIds[activeScenario]);
      setResult(next);
      setSessionIds((current) => ({ ...current, [activeScenario]: next.session_id }));
      setTurns((current) => [...current, { message: submittedMessage, result: next }].slice(-3));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Analysis failed.");
    } finally {
      setLoading(false);
    }
  }

  function selectScenario(id: ScenarioId, prompt: string) {
    setActiveScenario(id);
    setMessage(prompt);
    setResult(null);
    setTurns([]);
    setLoading(false);
    setError(null);
    setView("executive");
    setSessionIds((current) => ({ ...current, [id]: undefined }));
  }

  function resetDemo() {
    const scenario = SCENARIOS.find((item) => item.id === activeScenario)!;
    setMessage(scenario.prompt);
    setResult(null);
    setTurns([]);
    setLoading(false);
    setError(null);
    setView("executive");
    setSessionIds((current) => ({ ...current, [activeScenario]: undefined }));
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-mark"><Network size={20} /><span>ReCyra AI</span></div>
        <div className="brand-subtitle">Security decision analyst</div>
        <nav className="scenario-nav" aria-label="Demo scenarios">
          <p className="eyebrow">Scenarios</p>
          {SCENARIOS.map((scenario) => {
            const Icon = scenario.icon;
            return <button key={scenario.id} className={activeScenario === scenario.id ? "scenario-button active" : "scenario-button"} onClick={() => selectScenario(scenario.id, scenario.prompt)}>
              <Icon size={17} /><span>{scenario.label}</span><ChevronRight size={15} />
            </button>;
          })}
        </nav>
        <div className="sidebar-status"><span className="status-dot" /><div><strong>Evidence engine</strong><small>Deterministic · auditable</small></div></div>
      </aside>

      <main>
        <header className="topbar">
          <div><p className="eyebrow">Northstar Retail / Decision workspace</p><h1>See the risk before you make the change.</h1></div>
          <div className="topbar-actions">
            <div className={`model-badge ${result?.mode === "demo_fallback" ? "fallback" : ""}`}><Sparkles size={14} />{result?.mode === "demo_fallback" ? "Deterministic demo fallback" : "Codex subscription analyst"}</div>
            <button className="reset-button" onClick={resetDemo}><RotateCcw size={14} /> Reset demo</button>
          </div>
        </header>

        <section className="workspace-grid">
          <div className="graph-panel panel">
            <div className="panel-heading"><div><p className="eyebrow">Environment model</p><h2>Attack surface</h2></div><span>{environment?.nodes.length ?? 0} assets · {environment?.controls.length ?? 0} controls</span></div>
            {environment ? <Suspense fallback={<div className="empty-state">Loading attack graph…</div>}><AttackGraph environment={environment} affectedNodeIds={affectedNodeIds} pathNodeIds={pathNodeIds} /></Suspense> : <div className="empty-state">Waiting for environment data…</div>}
            <div className="graph-legend"><span><i className="legend-dot healthy" /> Observed</span><span><i className="legend-dot affected" /> Scenario path</span><span><i className="legend-line" /> Reachability</span></div>
          </div>

          <div className="analyst-panel panel">
            <div className="analyst-heading"><div className="analyst-avatar"><BrainCircuit size={19} /></div><div><h2>Decision analyst</h2><p>Grounded in graph evidence</p></div></div>
            <div className="conversation" aria-live="polite">
              {turns.length === 0 && <div className="user-message">{message}</div>}
              {turns.map((turn, index) => <div className="turn" key={`${turn.result.session_id}-${index}`}><div className="user-message">{turn.message}</div><div className="turn-status">{turn.result.mode === "codex_subscription" ? "Codex grounded response" : "Deterministic demo fallback"}</div></div>)}
              {loading && <div className="thinking-card"><span /><span /><span /> Inspecting controls and testing alternatives</div>}
              {result && (
                <div className="analysis-response">
                  <div className="response-topline"><div className="response-label"><Sparkles size={14} /> {view === "executive" ? "Decision" : "Technical evidence"}</div><div className="view-toggle" role="group" aria-label="Response detail"><button className={view === "executive" ? "active" : ""} onClick={() => setView("executive")}>Executive</button><button className={view === "technical" ? "active" : ""} onClick={() => setView("technical")}>Technical</button></div></div>
                  {view === "executive" ? <><p>{result.executive_summary}</p><div className="recommendation"><CheckCircle2 size={18} /><div><strong>Recommendation</strong><p>{result.recommendation}</p></div></div></> : <div className="technical-detail"><div className="tool-trace">{result.tool_trace.map((trace, index) => <div key={`${trace.tool}-${index}`}><span>{index + 1}</span><p><strong>{trace.tool.replaceAll("_", " ")}</strong>{trace.summary}</p></div>)}</div><p><strong>Top path:</strong> {topPath?.techniques.join(" → ") ?? "No scenario path was required."}</p><p><strong>Evidence:</strong> {result.evidence.join(" ")}</p><p><strong>Assumptions:</strong> {result.assumptions.join(" ")}</p></div>}
                </div>
              )}
            </div>
            <form className="composer" onSubmit={runAnalysis}><textarea value={message} onChange={(event) => setMessage(event.target.value)} aria-label="Ask the security analyst" rows={3} /><button disabled={loading || !environment} aria-label="Run analysis">{loading ? "Running" : "Analyze"}<Send size={15} /></button></form>
            {error && <div className="error-banner"><TriangleAlert size={15} />{error}</div>}
          </div>
        </section>

        <section className={`decision-strip ${isBudget ? "budget-metrics" : ""}`} aria-label="Decision metrics">
          {metricCards.map(([label, value, caption]) => <div className="metric-card" key={label}><p>{label}</p><strong>{value}</strong><span>{caption}</span></div>)}
          {!isBudget && <div className="path-card"><div><p>Most consequential path</p><span>{topPath?.techniques.join(" → ") ?? "Waiting for simulation evidence"}</span></div><strong>{topPath ? money.format(topPath.expected_loss) : "—"}</strong></div>}
        </section>

        {result && <section className="evidence-grid"><div className="evidence-card panel"><p className="eyebrow">Decision status</p><h2>{result.mode === "codex_subscription" ? "Codex subscription adapter" : "Demo fallback"}</h2><p>{result.mode === "codex_subscription" ? "Codex planned and narrated; deterministic tools reran for this turn." : "The deterministic analyst keeps the demo functional without a provider response."}</p><span className="mode-chip">Confidence: {result.confidence}</span></div><div className="evidence-card panel"><p className="eyebrow">{isBudget ? "Best portfolio" : "Leading compensating control"}</p><h2>{isBudget ? portfolio?.controls.join(" + ") ?? "No eligible portfolio" : leadingControl?.control ?? "No eligible control"}</h2><p>{isBudget ? portfolio ? `${formatMoney(portfolio.annual_risk_reduction)} modeled annual reduction` : "No mitigation ranking available." : leadingControl ? `${formatMoney(leadingControl.annual_risk_reduction)} modeled annual reduction` : "No mitigation ranking available."}</p></div></section>}
      </main>
    </div>
  );
}

export default App;
