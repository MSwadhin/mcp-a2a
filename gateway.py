"""
Gateway that orchestrates the MCP tools and A2A agent handoff.
"""
from __future__ import annotations

import time

from protocols.agent_email import EmailAgent
from protocols.agent_reviewer import ReviewerAgent
from protocols.config import Config
from protocols.logger import get_logger
from protocols.mcp_tools import DraftReply, EmailMessage, ReviewResponse

log = get_logger("gateway")


class ProtocolGateway:
    def __init__(
        self,
        cfg: Config,
        email_agent: EmailAgent | None = None,
        reviewer: ReviewerAgent | None = None,
    ):
        self.cfg = cfg
        self.email_agent = email_agent or EmailAgent(cfg)
        self.reviewer = reviewer or ReviewerAgent(cfg)

    def run_cycle(self) -> list[dict[str, object]]:
        results: list[dict[str, object]] = []
        for email in self.email_agent.poll_inbox():
            draft = self.email_agent.draft_reply(email)
            request = self.email_agent.build_review_request(email, draft)
            review = self.reviewer.review(request)
            self.email_agent.mark_processed(email.mail_id)
            results.append(self._build_result(email, draft, review))
        return results

    def run_forever(self) -> None:
        cycles = 0
        while self.cfg.MAX_CYCLES is None or cycles < self.cfg.MAX_CYCLES:
            cycles += 1
            log.info("Polling for new emails...")
            results = self.run_cycle()
            if not results:
                log.info("No work this cycle.")
            for result in results:
                log.info("Email %s review status: %s", result["email_id"], result["review_status"])
            time.sleep(self.cfg.POLL_INTERVAL)

    def _build_result(self, email: EmailMessage, draft: DraftReply, review: ReviewResponse) -> dict[str, object]:
        final_draft = review.revised_draft or draft.draft
        result = {
            "email_id": email.mail_id,
            "sender": email.sender,
            "subject": email.subject,
            "initial_draft": draft.draft,
            "review_status": review.status,
            "review_feedback": review.feedback,
            "final_draft": final_draft,
            "approved": review.approved,
            "dry_run": self.cfg.DRY_RUN,
        }
        if self.cfg.DELETE_AFTER_READ:
            result["delete_after_read"] = True
        return result


def main() -> None:
    gateway = ProtocolGateway(Config())
    gateway.run_forever()


if __name__ == "__main__":
    main()
