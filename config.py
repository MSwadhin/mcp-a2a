"""
Protocols/config.py
Configuration for MCP/A2A email assistant.
"""

class Config:
    # Guerrilla Mail
    GUERRILLA_EMAIL_USER = "amgmujahid@guerrillamailblock.com"
    # Ollama
    OLLAMA_BASE_URL = "http://localhost:11434"
    OLLAMA_MODEL = "llama3.2:3b"
    OLLAMA_DRAFT_MODEL = OLLAMA_MODEL
    OLLAMA_REVIEW_MODEL = OLLAMA_MODEL
    # Gateway
    POLL_INTERVAL = 30
    MAX_CYCLES = None
    DRY_RUN = True
    DELETE_AFTER_READ = False
    MAX_BODY_CHARS = 3000
    HTTP_TIMEOUT = 30
    # Logging
    LOG_FILE = "protocols.log"
    LOG_LEVEL = "INFO"
    # AI persona
    ASSISTANT_NAME = "LocalClaw"
    SYSTEM_PROMPT = (
        "You are LocalClaw, a helpful personal AI email assistant. "
        "Read incoming emails and write clear, concise, professional replies. "
        "Keep replies friendly and to the point. "
        "Sign off with: — LocalClaw (your AI assistant)"
    )
    # Reviewer persona
    REVIEWER_PROMPT = (
        "You are a critical reviewer. Review the draft reply for clarity, tone, and professionalism. "
        "Suggest improvements if needed, or approve if good."
    )
    EMAIL_AGENT_NAME = "email_agent"
    REVIEWER_AGENT_NAME = "reviewer_agent"
