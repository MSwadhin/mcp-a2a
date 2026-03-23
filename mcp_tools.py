"""
MCP-style tool adapters and shared protocol payloads for the email workflow.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import requests

from protocols.config import Config
from protocols.logger import get_logger

log = get_logger("mcp_tools")


@dataclass(slots=True)
class EmailMessage:
    """Normalized email payload used across the agents."""

    mail_id: str
    sender: str
    subject: str
    body: str
    read: bool = False
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_inbox_item(cls, inbox_item: dict[str, Any], detail: dict[str, Any]) -> "EmailMessage":
        return cls(
            mail_id=str(detail.get("mail_id") or inbox_item.get("mail_id") or ""),
            sender=detail.get("mail_from") or inbox_item.get("mail_from", ""),
            subject=detail.get("mail_subject") or inbox_item.get("mail_subject", ""),
            body=detail.get("mail_body") or detail.get("mail_excerpt") or "",
            read=bool(inbox_item.get("mail_read", 0)),
            raw={**inbox_item, **detail},
        )

    def preview(self, max_chars: int) -> str:
        return self.body[:max_chars]


@dataclass(slots=True)
class DraftReply:
    """Draft returned by the email agent."""

    email_id: str
    draft: str
    model: str
    prompt: str


@dataclass(slots=True)
class ReviewRequest:
    """A2A request sent from the email agent to the reviewer agent."""

    sender_agent: str
    recipient_agent: str
    email: EmailMessage
    draft: DraftReply

    def to_message(self) -> dict[str, Any]:
        return {
            "type": "review_request",
            "sender_agent": self.sender_agent,
            "recipient_agent": self.recipient_agent,
            "email": asdict(self.email),
            "draft": asdict(self.draft),
        }


@dataclass(slots=True)
class ReviewResponse:
    """A2A response returned by the reviewer agent."""

    status: str
    feedback: str
    revised_draft: str | None = None

    @property
    def approved(self) -> bool:
        return self.status.upper() == "APPROVED"


class MCPTool:
    """Tiny base class to expose a common MCP-style tool name."""

    tool_name = "tool"


class GuerrillaMailTool(MCPTool):
    tool_name = "guerrilla_mail"
    API_URL = "http://api.guerrillamail.com/ajax.php"
    HEADERS = {"User-Agent": "Protocols-GuerrillaClient/1.0"}

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.email = cfg.GUERRILLA_EMAIL_USER
        self.email_user = self.email.split("@")[0]

    def _get(self, params: dict[str, Any]) -> dict[str, Any]:
        response = requests.get(
            self.API_URL,
            params=params,
            headers=self.HEADERS,
            timeout=self.cfg.HTTP_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    def fetch_inbox(self) -> list[dict[str, Any]]:
        params = {"f": "get_email_list", "email_user": self.email_user}
        try:
            payload = self._get(params)
            return payload.get("list", [])
        except Exception as exc:
            log.error("Inbox fetch failed: %s", exc)
            return []

    def fetch_email(self, mail_id: str) -> dict[str, Any] | None:
        params = {"f": "fetch_email", "email_id": mail_id}
        try:
            return self._get(params)
        except Exception as exc:
            log.error("Email fetch failed for %s: %s", mail_id, exc)
            return None

    def fetch_unread_messages(self) -> list[EmailMessage]:
        messages: list[EmailMessage] = []
        for inbox_item in self.fetch_inbox():
            if bool(inbox_item.get("mail_read", 0)):
                continue
            detail = self.fetch_email(str(inbox_item.get("mail_id", "")))
            if not detail:
                continue
            messages.append(EmailMessage.from_inbox_item(inbox_item, detail))
        return messages


class OllamaTool(MCPTool):
    tool_name = "ollama_chat"

    def __init__(self, cfg: Config, model: str | None = None):
        self.cfg = cfg
        self.base_url = cfg.OLLAMA_BASE_URL.rstrip("/")
        self.model = model or cfg.OLLAMA_MODEL
        self.system = cfg.SYSTEM_PROMPT

    def chat(self, user_message: str, system: str | None = None, history: list[dict[str, str]] | None = None) -> str:
        url = f"{self.base_url}/api/chat"
        messages = [{"role": "system", "content": system or self.system}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_message})
        payload = {"model": self.model, "messages": messages, "stream": False}
        try:
            response = requests.post(url, json=payload, timeout=self.cfg.HTTP_TIMEOUT)
            response.raise_for_status()
            return response.json().get("message", {}).get("content", "").strip()
        except Exception as exc:
            log.error("Ollama chat failed: %s", exc)
            return "[Error: LLM unavailable]"
