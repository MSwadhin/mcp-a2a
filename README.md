# Protocols: MCP Tooling + A2A Email Review

This folder contains a protocol-driven version of the email assistant.

The system is split into two agents:
- `EmailAgent`: keeps polling the inbox, reads unread emails, and drafts replies
- `ReviewerAgent`: reviews each draft through an explicit A2A review request/response step

The agents use MCP-style tool adapters:
- `GuerrillaMailTool` for inbox access
- `OllamaTool` for local LLM prompts

## Architecture

### MCP layer
`mcp_tools.py` provides:
- `EmailMessage`: normalized inbox payload
- `DraftReply`: structured draft payload
- `ReviewRequest` and `ReviewResponse`: structured A2A messages between agents
- `GuerrillaMailTool`: inbox summary + email detail fetches
- `OllamaTool`: local chat interface for drafting and review

### Agent layer
`agent_email.py`:
- polls the inbox continuously through the mail tool
- tracks processed message IDs so unread emails are not redrafted every cycle
- creates a draft reply and packages it into a review request

`agent_reviewer.py`:
- receives the A2A review request
- evaluates the draft with the reviewer prompt
- returns either `APPROVED` or `CHANGES_NEEDED` with a revised draft suggestion

### Gateway
`gateway.py` orchestrates one or more cycles:
1. read unread inbox messages
2. draft a reply
3. send a review request to the reviewer agent
4. collect the final reviewed draft

`ProtocolGateway.run_cycle()` is the easiest entry point for tests and demos.

## Files
- `config.py`: runtime settings
- `logger.py`: shared logging
- `mcp_tools.py`: MCP-style tool adapters and shared payload models
- `agent_email.py`: inbox reader and draft generator
- `agent_reviewer.py`: draft reviewer
- `gateway.py`: orchestration loop
- `test_protocols.py`: pytest suite with fake MCP tools

## Running

Run one-off tests:

```bash
pytest protocols/test_protocols.py
```

Run the live gateway:

```bash
python -m protocols.gateway
```

## Notes
- Guerrilla Mail is receive-only in this project, so the gateway produces reviewed drafts rather than sending email.
- For live usage, make sure Ollama is running at `Config.OLLAMA_BASE_URL` and that the configured model is available.
