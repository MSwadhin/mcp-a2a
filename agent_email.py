"""
Email agent: polls the inbox, drafts replies, and sends A2A review requests.
"""
from __future__ import annotations

from protocols.config import Config
from protocols.logger import get_logger
from protocols.mcp_tools import DraftReply, EmailMessage, GuerrillaMailTool, OllamaTool, ReviewRequest

log = get_logger("agent_email")


class EmailAgent:
    def __init__(
        self,
        cfg: Config,
        mail_tool: GuerrillaMailTool | None = None,
        llm_tool: OllamaTool | None = None,
    ):
        self.cfg = cfg
        self.mail_tool = mail_tool or GuerrillaMailTool(cfg)
        self.llm_tool = llm_tool or OllamaTool(cfg, model=cfg.OLLAMA_DRAFT_MODEL)
        self._processed_ids: set[str] = set()

    def poll_inbox(self) -> list[EmailMessage]:
        unread_messages = self.mail_tool.fetch_unread_messages()
        fresh_messages = [message for message in unread_messages if message.mail_id not in self._processed_ids]
        if fresh_messages:
            log.info("Email agent found %d new unread message(s).", len(fresh_messages))
        else:
            log.info("Email agent found no new unread messages.")
        return fresh_messages

    def draft_reply(self, email: EmailMessage) -> DraftReply:
        prompt = self._build_prompt(email)
        draft_text = self.llm_tool.chat(prompt)
        return DraftReply(
            email_id=email.mail_id,
            draft=draft_text,
            model=self.cfg.OLLAMA_DRAFT_MODEL,
            prompt=prompt,
        )

    def build_review_request(self, email: EmailMessage, draft: DraftReply) -> ReviewRequest:
        return ReviewRequest(
            sender_agent=self.cfg.EMAIL_AGENT_NAME,
            recipient_agent=self.cfg.REVIEWER_AGENT_NAME,
            email=email,
            draft=draft,
        )

    def fetch_and_draft(self) -> tuple[EmailMessage | None, DraftReply | None]:
        messages = self.poll_inbox()
        if not messages:
            return None, None
        email = messages[0]
        draft = self.draft_reply(email)
        self.mark_processed(email.mail_id)
        return email, draft

    def mark_processed(self, mail_id: str) -> None:
        self._processed_ids.add(mail_id)

    def _build_prompt(self, email: EmailMessage) -> str:
        return (
            f"From: {email.sender}\n"
            f"Subject: {email.subject}\n"
            f"Body:\n{email.preview(self.cfg.MAX_BODY_CHARS)}\n\n"
            f"Write a professional reply as {self.cfg.ASSISTANT_NAME}."
        )
