"""
Unit tests for the MCP/A2A email assistant workflow.
"""
from __future__ import annotations

from protocols.agent_email import EmailAgent
from protocols.agent_reviewer import ReviewerAgent
from protocols.config import Config
from protocols.gateway import ProtocolGateway
from protocols.mcp_tools import DraftReply, EmailMessage, ReviewRequest


class FakeMailTool:
    def __init__(self, messages):
        self._messages = list(messages)

    def fetch_unread_messages(self):
        return list(self._messages)


class FakeLLMTool:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []

    def chat(self, user_message, system=None, history=None):
        self.prompts.append({"user_message": user_message, "system": system, "history": history})
        return self.responses.pop(0)


def build_email(mail_id="1", sender="student@example.com", subject="Question", body="Can you help?"):
    return EmailMessage(mail_id=mail_id, sender=sender, subject=subject, body=body)


def test_email_agent_polls_only_new_messages():
    cfg = Config()
    email = build_email(mail_id="abc")
    agent = EmailAgent(cfg, mail_tool=FakeMailTool([email]), llm_tool=FakeLLMTool(["draft"]))

    first_poll = agent.poll_inbox()
    agent.mark_processed("abc")
    second_poll = agent.poll_inbox()

    assert [msg.mail_id for msg in first_poll] == ["abc"]
    assert second_poll == []


def test_email_agent_builds_draft_and_review_request():
    cfg = Config()
    llm = FakeLLMTool(["Thanks for reaching out."])
    email = build_email()
    agent = EmailAgent(cfg, mail_tool=FakeMailTool([email]), llm_tool=llm)

    draft = agent.draft_reply(email)
    request = agent.build_review_request(email, draft)

    assert "From: student@example.com" in draft.prompt
    assert isinstance(request, ReviewRequest)
    assert request.email.mail_id == "1"
    assert request.draft.draft == "Thanks for reaching out."


def test_reviewer_agent_returns_approved_response():
    cfg = Config()
    reviewer = ReviewerAgent(cfg, llm_tool=FakeLLMTool(["APPROVED"]))
    email = build_email()
    draft = DraftReply(email_id="1", draft="Draft text", model=cfg.OLLAMA_MODEL, prompt="prompt")

    response = reviewer.review(
        ReviewRequest(
            sender_agent=cfg.EMAIL_AGENT_NAME,
            recipient_agent=cfg.REVIEWER_AGENT_NAME,
            email=email,
            draft=draft,
        )
    )

    assert response.approved is True
    assert response.revised_draft == "Draft text"


def test_reviewer_agent_extracts_revised_draft():
    cfg = Config()
    reviewer = ReviewerAgent(
        cfg,
        llm_tool=FakeLLMTool(["CHANGES NEEDED: Please add a warmer closing and clearer next step."]),
    )
    email = build_email()
    draft = DraftReply(email_id="1", draft="Draft text", model=cfg.OLLAMA_MODEL, prompt="prompt")

    response = reviewer.review(
        ReviewRequest(
            sender_agent=cfg.EMAIL_AGENT_NAME,
            recipient_agent=cfg.REVIEWER_AGENT_NAME,
            email=email,
            draft=draft,
        )
    )

    assert response.approved is False
    assert response.status == "CHANGES_NEEDED"
    assert response.revised_draft == "Please add a warmer closing and clearer next step."


def test_gateway_runs_end_to_end_cycle():
    cfg = Config()
    email = build_email(mail_id="42", subject="Office Hours", body="Are you free tomorrow?")
    email_agent = EmailAgent(cfg, mail_tool=FakeMailTool([email]), llm_tool=FakeLLMTool(["Initial draft"]))
    reviewer = ReviewerAgent(cfg, llm_tool=FakeLLMTool(["APPROVED"]))
    gateway = ProtocolGateway(cfg, email_agent=email_agent, reviewer=reviewer)

    results = gateway.run_cycle()

    assert len(results) == 1
    assert results[0]["email_id"] == "42"
    assert results[0]["approved"] is True
    assert results[0]["final_draft"] == "Initial draft"
