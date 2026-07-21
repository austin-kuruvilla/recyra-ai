# ReCyra AI

> See the risk before you make the change.

A Codex subscription SDK-powered security decision analyst. Users describe a proposed security change in ordinary language; Codex selects a schema-constrained investigation plan, the app runs deterministic attack-graph evidence, and Codex narrates an auditable recommendation.

## MVP scenarios

1. **MFA exception** — "The CFO is travelling and wants MFA disabled. Can we do that safely?"
2. **Patch delay** — "Can we delay the VPN patch for 30 days?"
3. **Budget optimization** — "I have $500K. Where should I invest it?"

Codex interprets and narrates. It never supplies risk probabilities or loss values; those are calculated by the graph engine.

## Architecture

```text
React + Cytoscape
        |
        v
FastAPI analyst endpoint
        |
        +-- Codex subscription SDK adapter (two-stage, schema-constrained)
        |
        +-- deterministic NetworkX risk engine
```

The default provider uses cached local ChatGPT authentication from `codex login`; it does not read an OpenAI API key. Set `CODEX_ANALYST_ENABLED=false` for the deterministic demo analyst; SDK/login/schema failures also fall back safely. The UI clearly labels that fallback state. See OpenAI's official [Codex authentication](https://learn.chatgpt.com/docs/auth) and [Codex SDK](https://learn.chatgpt.com/docs/codex-sdk) documentation.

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
