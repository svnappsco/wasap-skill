# Agent capability — sales & support agent

The agent turns the reader into an *actor*: read a chat → understand context → reply, guided by a
user-given task and a persona.

---

## 1. Two operating modes

### A. Assisted (default, host-LM driven)
- The **host LLM** (Claude / OpenCode / local model) is the brain.
- Flow: user asks "qualify the `SVN APPS` lead `+91 88828 04131`" →
  the host calls `cli.py read` to get messages, reasons, then calls `cli.py send --dry-run`
  to propose a reply, shows it, and only sends after confirmation.
- No API keys required. Best for interactive, careful workflows.

### B. Autonomous (script-driven)
- `agent.py` runs a loop with an **API LLM** (`llm.py`):
  1. read recent messages,
  2. load lead state + persona + task,
  3. call LLM → reply,
  4. type & send (or log if dry-run),
  5. save agent state (stage, next action, summary).
- Supported backends: **OpenAI-compatible** (OpenAI, Groq, Ollama, LM Studio), **Anthropic**.
- Requires `config.json` → `llm` (provider, model, base_url, api_key).
- Best for triaging a backlog with a clear task + guardrails.

## 2. Context builder

The prompt sent to the LLM is assembled from:

- **System / persona** — `prompts/sales_agent.md` or `prompts/support_agent.md`.
- **Task** — the user's instruction (e.g. "qualify", "collect requirements", "schedule a call").
- **Lead context** — name, phone, labels (e.g. `SVN APPS`, `PENDING PAYMENT`), stage, notes.
- **Recent messages** — last N (default 30) messages, `sender`/`direction`/`time`/`text`.
- **Business rules** — optional `config.json` → `rules` (pricing, links, escalation).

## 3. Personas

- **`sales_agent`**: qualify leads, respond to objections, share pricing/links, push to next step
  (call/demo/order), keep records.
- **`support_agent`**: troubleshoot, reassure, escalate when needed, collect details.
- Personas are plain Markdown files → easy for users to edit without code.

## 4. Reply pipeline (send path)

```
wa_reader.read_messages(chat) ──► context ──► LLM ──► reply text
                                    │
                                    ▼
        wa_typer.send(chat, reply)
        ├─ locate composer EditControl (UIA)
        ├─ click composer (real click)
        ├─ type text (newlines as Shift+Enter)
        └─ press Enter (send)  — or print if dry-run / not auto_send
```

## 5. Guardrails (v1)

- `auto_send` is **false** by default → every message must be confirmed.
- `--dry-run` prints the reply without sending.
- Agent state persists (stage, "next action") so a re-run continues, not repeats.
- Rate/length limits + `max_replies_per_run` to avoid runaway loops.
- Sensitive patterns (payment capture, credentials) → warn and require explicit confirmation.
- Clear README disclaimer about WhatsApp automation ToS.

## 6. Config schema (`config.json`)

```json
{
  "label_filter": "SVN APPS",
  "data_dir": "data",
  "auto_send": false,
  "llm": {
    "provider": "opencode",
    "base_url": "http://localhost:11434/v1",
    "model": "llama3.1",
    "api_key": ""
  },
  "agent": {
    "mode": "sales",
    "max_context_messages": 30,
    "max_replies_per_run": 3
  },
  "rules": {
    "pricing": "Standard app 19,000; yearly support 17,000"
  }
}
```

`llm.provider` is one of `opencode` (default, host-agent), `openai_compatible`, `anthropic`.
