"""
Reviewer agent: receives A2A review requests and returns structured feedback.
"""
from __future__ import annotations

from protocols.config import Config
from protocols.logger import get_logger
from protocols.mcp_tools import OllamaTool, ReviewRequest, ReviewResponse

log = get_logger("agent_reviewer")


class ReviewerAgent:
    def __init__(self, cfg: Config, llm_tool: OllamaTool | None = None):
        self.cfg = cfg
        self.llm_tool = llm_tool or OllamaTool(cfg, model=cfg.OLLAMA_REVIEW_MODEL)

    def review(self, request: ReviewRequest) -> ReviewResponse:
        prompt = self._build_review_prompt(request)
        raw_review = self.llm_tool.chat(prompt, system=self.cfg.REVIEWER_PROMPT)
        return self._parse_review(raw_review, request)

    def _build_review_prompt(self, request: ReviewRequest) -> str:
        return (
            f"A2A message:\n{request.to_message()}\n\n"
            f"Review the draft reply for the email below.\n"
            f"From: {request.email.sender}\n"
            f"Subject: {request.email.subject}\n"
            f"Body:\n{request.email.preview(self.cfg.MAX_BODY_CHARS)}\n\n"
            f"Draft reply:\n{request.draft.draft}\n\n"
            "Respond with APPROVED if the draft is ready. "
            "If not, start with CHANGES NEEDED: and then provide a revised draft."
        )

    def _parse_review(self, raw_review: str, request: ReviewRequest) -> ReviewResponse:
        normalized = raw_review.strip()
        upper = normalized.upper()
        if upper.startswith("APPROVED"):
            log.info("Reviewer approved draft for email %s.", request.email.mail_id)
            return ReviewResponse(status="APPROVED", feedback=normalized, revised_draft=request.draft.draft)

        revised = normalized
        if ":" in normalized:
            _, revised = normalized.split(":", 1)
            revised = revised.strip()
        log.info("Reviewer requested changes for email %s.", request.email.mail_id)
        return ReviewResponse(status="CHANGES_NEEDED", feedback=normalized, revised_draft=revised or None)
