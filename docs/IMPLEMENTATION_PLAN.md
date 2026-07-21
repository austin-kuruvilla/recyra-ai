# ReCyra AI — implementation plan

## Product contract

The application is a defensive security decision workspace. A locally authenticated Codex subscription model interprets a user's question, selects a schema-constrained investigation plan, and explains the evidence. Deterministic application code validates and executes that plan and owns environment facts, attack paths, probabilities, financial calculations, and control rankings.

The MVP is complete when a judge can use three distinct scenarios without editing fixtures or restarting the application:

1. MFA exception: assess a risky identity-policy change and propose compensating controls.
2. Patch delay: compare current and time-bounded exposure for an operational delay.
3. Budget optimization: rank controls under a fixed budget and explain the trade-off.

## Delivery cycle

- Sol plans architecture, requirements, schemas, safety boundaries, and acceptance criteria.
- Terra implements bounded tasks and runs routine validation.
- Sol reviews integrations, security properties, model grounding, and demo quality.

Each implementation handoff should name the files in scope, expected behavior, and validation command. Avoid reopening settled product decisions unless validation reveals a defect.

## Milestones

### M1 — runnable vertical slice

Scope:

- FastAPI service and React application
- curated environment fixture
- deterministic NetworkX engine
- MFA baseline-versus-change simulation
- Codex subscription SDK plan-and-narrate loop
- no-login deterministic fallback
- graph, metrics, evidence, and analyst panels

Acceptance:

- `pytest -q` passes in `backend`
- `npm run build` passes in `frontend`
- `/api/environment`, `/api/simulate`, `/api/compare`, and `/api/analyst/message` respond successfully
- disabling MFA increases both annual and 24-hour modeled exposure
- the base environment is unchanged after every simulation

### M2 — complete scenario engine

Scope:

- patch-delay scenario with explicit exposure window
- budget scenario with control combinations, not only individual ranking
- scenario IDs and stable fixture prompts
- saved comparison of baseline, proposal, and recommended alternative

Acceptance:

- 30-day VPN patch delay increases exposure relative to the patched baseline
- optimizer never exceeds the supplied budget
- optimizer accounts for control interactions by evaluating valid portfolios
- repeated requests return identical deterministic evidence

### M3 — grounded analyst

Scope:

- strict schemas for the Codex investigation plan and final decision
- compact outcome-first analyst instructions
- maximum tool-loop count and safe fallback behavior
- final structured decision schema
- evidence IDs linking narrative claims to tool results
- multi-turn scenario revision using compact, process-local session context

Acceptance:

- canonical risk metrics come from captured deterministic engine results
- unknown controls and assets are rejected
- recommendations only reference controls in the approved catalogue
- tool failure produces a visible bounded fallback, not invented analysis
- follow-up changes preserve the original scenario unless explicitly modified

### M4 — judge-ready interface

Scope:

- animated attack path with a reduced-motion fallback
- scenario selector and editable natural-language prompt
- baseline/proposal/recommendation comparison
- executive and technical report views
- evidence drawer with assumptions and data-quality labels
- demo reset and offline mode indicator
- responsive layout and accessibility pass

Acceptance:

- the three-minute demo can be completed with no page reload
- loading, empty, success, API-error, and fallback states are visually distinct
- controls are keyboard usable and have accessible labels
- the graph remains readable at the target presentation resolution

### M5 — verification and submission

Scope:

- unit tests for engine and portfolio optimizer
- endpoint tests for all API routes
- mocked model-tool-loop tests
- three analyst eval fixtures with required evidence assertions
- concise README, architecture diagram, limitations, and demo script
- cached responses and prerecorded backup

Acceptance:

- clean backend test run and frontend production build
- no secrets committed
- no unsupported actuarial or market claims
- setup succeeds from documented commands
- final demo has a primary path and a tested recovery path

## Data flow

```text
User question
  -> analyst request
  -> Codex returns a strict investigation plan
  -> application validates and dispatches the plan
  -> deterministic engine returns evidence
  -> Codex produces a typed decision from that evidence
  -> API verifies the decision schema and scenario match
  -> UI renders graph, comparison, assumptions, and recommendation
```

## Security and privacy constraints

- Demo tools are read-only and operate on copied scenario state.
- The model cannot add arbitrary nodes, edges, controls, probabilities, or costs.
- Tool arguments are allowlisted and schema validated.
- Codex runs in an ephemeral read-only thread with approvals denied; any observed command, file, web, MCP, subagent, image, or sleep activity invalidates the SDK result.
- API errors exposed to the browser omit credentials and provider internals.
- Prompts must not request or provide operational exploitation instructions.
- Production ingestion, authentication, tenant isolation, and sensitive telemetry are explicitly out of MVP scope.

## Deferred work

- live AWS, Azure, identity, scanner, or Terraform ingestion
- actuarial calibration and confidence intervals
- autonomous remediation or external writes
- organization accounts and authorization
- long-running Monte Carlo analysis
- production threat-intelligence feeds
