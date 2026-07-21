# Three-minute demo

Start the API and web client, then open `http://localhost:5173`.

1. **MFA exception — 0:00–1:05.** Select **MFA exception** and run the prepared request. Point out the animated identity-to-data path, annual exposure, and the explicit 24-hour-window exposure. In Executive view, read the decision. Switch to Technical to show the three deterministic tool steps. Then enter: `Make it 48 hours.` The same session remains visible and the window figure updates.

2. **Patch delay — 1:05–1:55.** Select **Patch delay**. Run the prepared prompt and point out the new attack route from the exposed VPN. Enter: `What if only 7 days?` The scenario stays a VPN-patch delay and recalculates its time window.

3. **Budget — 1:55–2:45.** Select **$500K strategy**. Contrast this view with the exception views: it shows current exposure, recommended portfolio cost, resulting exposure, and annual reduction. Enter: `Make the budget $300K.` The portfolio is recalculated within the new ceiling.

4. **Close — 2:45–3:00.** Emphasize that Codex selects a structured plan and narrates the decision, while the deterministic graph engine supplies every risk number. The evidence panel and Technical view make the decision auditable.

## Recovery path

- If Codex login or the subscription adapter is unavailable, continue with the amber **Deterministic demo fallback** badge. The three scenarios, follow-ups, graph, tool trace, and metrics remain functional without a paid API call.
- If continuity becomes confusing, use **Reset demo** or select the scenario again. This clears only the demo session context.
- Before presenting, run `make test`, `make eval`, and `cd frontend && npm run build`.
