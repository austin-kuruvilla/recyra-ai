"""Small server-side adapter for the locally authenticated Codex subscription SDK."""

import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

from .models import InvestigationPlan, SecurityDecision


class CodexAdapterError(RuntimeError):
    """Normalizes unavailable SDK, login, schema, and run failures."""


@dataclass
class CodexSession:
    client: Any
    thread: Any


PROHIBITED_ITEM_TOKENS = (
    "command", "file", "mcp", "web", "subagent", "image", "sleep"
)


def has_prohibited_tool_activity(result: Any) -> bool:
    """Reject SDK runs that contain activity beyond structured text generation."""
    for item in getattr(result, "items", []) or []:
        item_type = item.get("type", "") if isinstance(item, dict) else getattr(item, "type", "")
        normalized = str(item_type).lower()
        if any(token in normalized for token in PROHIBITED_ITEM_TOKENS):
            return True
    return False


BASE_INSTRUCTIONS = (
    "Return only schema-valid JSON. You are planning or narrating a curated "
    "security decision. Do not access files, run commands, browse, call tools, "
    "or request permissions. Executive summaries and recommendations must be qualitative and contain no digits."
)
DEVELOPER_INSTRUCTIONS = (
    "The application owns all evidence calculations. Session context is only for "
    "interpreting follow-ups, never evidence. Do not include digits or numeric claims "
    "in executive_summary or recommendation. Leave assumptions and evidence empty; "
    "the application replaces them."
)


class CodexAdapter:
    def __init__(self, model: str) -> None:
        self.model = model

    @staticmethod
    def _final_response(result: Any) -> str:
        if has_prohibited_tool_activity(result):
            raise CodexAdapterError("prohibited_tool_activity")
        response = getattr(result, "final_response", None)
        if not response:
            raise CodexAdapterError("empty_sdk_response")
        return response

    def _thread(self) -> CodexSession:
        client = None
        try:
            from openai_codex import ApprovalMode, Codex, CodexConfig, Sandbox

            client = Codex(CodexConfig())
            thread = client.thread_start(
                approval_mode=ApprovalMode.deny_all,
                sandbox=Sandbox.read_only,
                ephemeral=True,
                model=self.model,
                base_instructions=BASE_INSTRUCTIONS,
                developer_instructions=DEVELOPER_INSTRUCTIONS,
            )
            return CodexSession(client=client, thread=thread)
        except Exception as exc:
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass
            raise CodexAdapterError(type(exc).__name__) from exc

    def plan(
        self, message: str, prior_context: Optional[Dict[str, Any]]
    ) -> tuple[CodexSession, InvestigationPlan]:
        session = self._thread()
        prompt = json.dumps(
            {
                "user_request": message,
                "prior_context_interpretation_only": prior_context or {},
                "task": "Select the safest valid investigation plan for this request.",
            }
        )
        try:
            result = session.thread.run(prompt, output_schema=InvestigationPlan.model_json_schema())
            return session, InvestigationPlan.model_validate_json(self._final_response(result))
        except Exception as exc:
            self.close(session)
            raise CodexAdapterError(type(exc).__name__) from exc

    def narrate(
        self,
        session: CodexSession,
        message: str,
        plan: InvestigationPlan,
        evidence: Dict[str, Any],
    ) -> SecurityDecision:
        prompt = json.dumps(
            {
                "user_request": message,
                "validated_plan": plan.model_dump(),
                "deterministic_evidence": evidence,
                "task": "Return a qualitative final decision. Executive summary and recommendation must contain no digits; assumptions and evidence may be empty.",
            }
        )
        try:
            result = session.thread.run(prompt, output_schema=SecurityDecision.model_json_schema())
            return SecurityDecision.model_validate_json(self._final_response(result))
        except Exception as exc:
            raise CodexAdapterError(type(exc).__name__) from exc

    @staticmethod
    def close(session: CodexSession) -> None:
        session.client.close()
