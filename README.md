# ReCyra AI

> See the risk before you make the change.

**ReCyra AI is a GPT-5.6 Sol-powered, tool-using security decision analyst built with Codex.** Users describe a proposed security change in ordinary language. GPT-5.6 Sol, running through the Codex subscription SDK, selects a schema-constrained investigation plan; ReCyra executes deterministic attack-graph simulations; and GPT-5.6 Sol turns the verified results into a clear, auditable security decision.

The project deliberately separates reasoning from calculation: **GPT-5.6 Sol decides what to investigate and explains the result, while deterministic ReCyra tools calculate every probability, exposure value, and mitigation comparison.** This keeps the experience intelligent without allowing generated text to invent risk numbers.

## OpenAI technology at a glance

| OpenAI technology | How ReCyra uses it |
| --- | --- |
| **GPT-5.6 Sol** | Interprets natural-language security requests, selects one of the approved investigation plans, preserves scenario context across follow-ups, and produces a qualitative executive explanation. |
| **Codex subscription SDK** | Runs GPT-5.6 Sol through the user's existing local Codex authentication, with strict output schemas, a read-only sandbox, denied approvals, and ephemeral threads. No OpenAI API key is required for this local hackathon demo. |
| **Codex development workflow** | Helped plan the architecture, implement the React and FastAPI application, review security boundaries, build tests and evaluations, diagnose integration issues, and prepare the demo workflow. |

## How GPT-5.6 Sol powers the analyst

ReCyra uses `gpt-5.6-sol` in a guarded two-stage reasoning workflow:

1. **Plan with GPT-5.6 Sol.** The model converts the user's request into a strict `InvestigationPlan` schema. It can select only the supported MFA exception, patch delay, or budget optimization scenario and approved parameters.
2. **Execute deterministic tools.** ReCyra dispatches that validated plan to its NetworkX attack-graph engine. The engine calculates baseline risk, counterfactual risk, control comparisons, and budget-constrained portfolios.
3. **Explain with GPT-5.6 Sol.** The same ephemeral Codex thread receives the validated plan and deterministic evidence, then returns a strict `SecurityDecision` containing a qualitative summary, recommendation, confidence, and scenario.
4. **Ground and validate.** ReCyra rejects scenario mismatches, unsupported numeric prose, prohibited tool activity, and malformed schema output. Application-generated assumptions, recommendations, evidence, and tool traces remain tied to deterministic results.
5. **Fail safely.** If Codex authentication, GPT-5.6 Sol, SDK execution, or schema validation is unavailable, ReCyra switches to a clearly labelled deterministic fallback so the security workflow remains usable and testable.

This makes GPT-5.6 Sol the reasoning and communication layer—not an unverified risk calculator.

## How Codex was used to build ReCyra

Codex was part of the entire engineering lifecycle, not an add-on used only for the final narrative:

- **Planning:** Codex turned the counterfactual-security concept into milestones, acceptance criteria, API contracts, model boundaries, and a judge-ready three-minute flow.
- **Architecture:** Codex helped design the separation between GPT-5.6 Sol reasoning, deterministic attack-graph calculations, schema validation, and safe fallback behavior.
- **Implementation:** Codex developed and refined the FastAPI backend, NetworkX simulation engine, Codex subscription adapter, React interface, scenario flow, evidence views, and responsive presentation mode.
- **Security review:** Codex audited the implementation for unrestricted model behavior, unsupported claims, mutable baseline state, secret exposure, failure handling, and evidence grounding.
- **Testing and evaluation:** Codex created unit, endpoint, adapter, follow-up, determinism, optimizer, and evaluation coverage. The current project passes 33 automated tests and 6 deterministic demo evaluations.
- **Demo preparation:** Codex helped write the narration, synchronize the product walkthrough, verify the production build, and prepare the submission checklist.

The runtime application also uses Codex directly: the `openai-codex` SDK starts an ephemeral, read-only, deny-all-approvals thread authenticated through `codex login`, and that thread runs GPT-5.6 Sol for structured planning and explanation.

## MVP scenarios

1. **MFA exception** — "The CFO is travelling and wants MFA disabled. Can we do that safely?"
2. **Patch delay** — "Can we delay the VPN patch for 30 days?"
3. **Budget optimization** — "I have $500K. Where should I invest it?"

GPT-5.6 Sol, accessed through Codex, interprets and narrates. It never supplies risk probabilities or loss values; those are calculated by the graph engine.

## Architecture

```text
React + Cytoscape
        |
        v
FastAPI analyst endpoint
        |
        +-- Codex subscription SDK
        |       |
        |       +-- GPT-5.6 Sol plan (strict schema)
        |       +-- GPT-5.6 Sol explanation (strict schema)
        |
        +-- deterministic NetworkX risk engine
```

The default provider is GPT-5.6 Sol (`CODEX_MODEL=gpt-5.6-sol`) through the Codex subscription SDK. It uses cached local ChatGPT authentication from `codex login`; it does not read an OpenAI API key. Set `CODEX_ANALYST_ENABLED=false` for the deterministic demo analyst; SDK, login, GPT-5.6 Sol, or schema failures also fall back safely. The UI clearly labels that fallback state. See OpenAI's official [Codex authentication](https://learn.chatgpt.com/docs/auth) and [Codex SDK](https://learn.chatgpt.com/docs/codex-sdk) documentation.

## Run locally

Requirements: Python 3.11+, Node 20+, and Codex CLI authentication.

```bash
python3.11 -m venv .venv311
source .venv311/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
```

Authenticate once, then run the backend:

```bash
codex login
codex login status
```

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

The curated sample environment used by the demo is stored in [`backend/app/data/environment.json`](backend/app/data/environment.json). It includes the attack graph, baseline controls, control costs, and illustrative risk inputs required to run every scenario without an external data source.

## Validate

```bash
make test
make eval
cd frontend && npm run build
```

`make eval` runs six offline, deterministic fixtures: all three primary prompts plus MFA, patch, and budget follow-ups. It forces `CODEX_ANALYST_ENABLED=false` and never consumes a subscription.

## Demo status and limitations

- Ready for a locally authenticated Codex subscription SDK demo and for a fully offline fallback demo.
- The Codex subscription adapter is intended for this trusted local demo only. It is not a public multi-user deployment pattern; use a server-managed identity, tenant isolation, durable session storage, and request controls before production use.
- The browser stops waiting after 90 seconds and shows a recoverable error. The SDK's synchronous `run()` API has no safe per-call timeout parameter in version 0.144.4, so apply a deployment-level timeout to bound backend work.
- Provider failures are sanitized by default. Set `CODEX_DEBUG_ERRORS=true` only during trusted local troubleshooting to include exception traces in backend logs.
- Sessions are in-memory, capped at 100, and reset when the server restarts; they are demo continuity only, not a user-data store.
- The environment, probabilities, impacts, and controls are curated illustrative inputs. They are not a live security inventory or actuarial forecast.
- Portfolio search exhaustively evaluates the small catalogue of currently inactive controls within the given budget. It is not an autonomous remediation system.

See [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for the three-minute presentation flow and recovery path.
