# ReCyra AI

> See the risk before you make the change.

ReCyra AI is a counterfactual security analyst powered by **GPT-5.6 Sol** and built with **Codex**. It lets me ask a practical security question, simulate the change before making it, and see the evidence behind the answer.

## Why I built it

I kept coming back to the same kind of security decision: someone needs an exception, the business has a reason, and the security team has to decide quickly. Can we switch off MFA for an executive who is travelling? Can a critical patch wait? If the budget is fixed, which controls actually reduce the most risk?

Most dashboards show the environment as it is now. I wanted ReCyra to answer a different question: **what is likely to change if we approve this request?**

## What it does

I built three scenarios for the hackathon:

1. **MFA exception** — "The CFO is travelling and wants MFA disabled. Can we do that safely?"
2. **Patch delay** — "Can we delay the VPN patch for 30 days?"
3. **Budget optimization** — "I have $500K. Where should I invest it?"

ReCyra compares the baseline, the proposed change, and the available mitigations. It shows the attack path, modeled exposure, assumptions, tool trace, and recommended next step. I can then ask a follow-up such as "What about two weeks instead?" and keep working inside the same scenario.

## Where GPT-5.6 Sol fits

I use the explicit `gpt-5.6-sol` model through the Codex subscription SDK. GPT-5.6 Sol is the part of ReCyra that understands the request and communicates the result. I deliberately do not use GPT-5.6 Sol as the risk calculator.

The runtime flow is:

1. The user asks a security question in ordinary language.
2. **GPT-5.6 Sol**, running in an ephemeral Codex thread, returns a strict `InvestigationPlan`. The schema limits it to the supported scenarios and approved parameters.
3. ReCyra executes that plan with its deterministic NetworkX attack-graph engine. The engine, not GPT-5.6 Sol, calculates the probabilities, exposure values, mitigation comparisons, and budget portfolios.
4. **GPT-5.6 Sol** receives the validated evidence and turns it into a concise security explanation using a strict `SecurityDecision` schema.
5. ReCyra checks the answer again. It rejects a scenario mismatch, malformed output, prohibited tool activity, or unsupported numeric prose and safely falls back to the deterministic analyst.

That boundary is the most important design choice in the project: GPT-5.6 Sol handles interpretation and explanation, while code that I can test and reproduce owns every risk number.

## How I used Codex

I used Codex from the first plan to the final submission pass. My workflow was straightforward: plan a small slice with Codex, build it, run it, then ask Codex to review the result against the acceptance criteria before moving on.

Codex helped me:

- turn the initial idea into milestones, API contracts, and a working vertical slice;
- build the FastAPI backend, NetworkX engine, Codex subscription adapter, React interface, and Cytoscape attack graph;
- define the trust boundary between GPT-5.6 Sol and the deterministic calculations;
- review the code for schema failures, unsupported claims, mutable baseline state, exposed secrets, and unsafe model behavior;
- create the unit tests, endpoint tests, mocked Codex adapter tests, and deterministic eval fixtures;
- debug the demo flow and prepare the README, narration, and submission checks.

One Codex review found a bug that mattered: the prepared patch-delay prompt worked, but the follow-up "What about two weeks instead?" could lose its original context and switch scenarios. I fixed the session handling and added follow-up eval cases rather than hiding the issue in the demo script.

Codex is also part of the running product. The `openai-codex` SDK starts a read-only, deny-all-approvals, ephemeral thread using my local `codex login`, and that Codex thread runs GPT-5.6 Sol for both structured planning and grounded explanation. The demo does not require an OpenAI API key.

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

The default path is GPT-5.6 Sol (`CODEX_MODEL=gpt-5.6-sol`) through the Codex subscription SDK. Set `CODEX_ANALYST_ENABLED=false` to run the offline deterministic analyst. If Codex login, GPT-5.6 Sol, SDK execution, or schema validation fails, ReCyra uses the same clearly labelled fallback instead of pretending a model response succeeded. See the official [Codex documentation](https://developers.openai.com/codex/) for authentication and SDK setup.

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
