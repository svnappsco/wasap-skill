# Architecture — `wasap-skill`

## 1. Big picture

```
                    ┌───────────────────────────────────────────────┐
                    │           HOST (OpenCode / Claude / local LLM) │
                    │                                               │
                    │  reads SKILL.md  ──►  decides  ──►  runs CLI   │
                    └───────────────┬───────────────────────────────┘
                                    │  subprocess / shell
                                    ▼
   ┌────────────────────────────────────────────────────────────┐
   │                        tool/  (Python)                     │
   │                                                            │
   │  cli.py  ──►  wa_reader.py  ──►  chat_db.py (local JSON)   │
   │     │             │                                        │
   │     │             │  OS-level UIA + real mouse/keyboard    │
   │     │             ▼                                        │
   │     └──────►  wa_typer.py  (type & send)                   │
   │                                                            │
   │  agent.py  ──►  llm.py  (optional API LLM, autonomous)     │
   └────────────────────────────────────────────────────────────┘
                    │  optional export
                    ▼
   ┌────────────────────────────────────────────────────────────┐
   │              crm/  (Firestore dashboard)                   │
   │   sync_to_firestore.py ──► Firestore ──► web dashboard     │
   └────────────────────────────────────────────────────────────┘
```

## 2. Layers

### A. OS access layer
- **`wa_reader.py`** — pure Windows UI Automation:
  - find the Chrome window + WhatsApp Web tab (regardless of active/background state),
  - activate the tab with real mouse clicks,
  - force the full accessibility tree (MSAA `WM_GETOBJECT`),
  - read the chat list (name/time/preview/labels) and filter by label,
  - read a chat's messages (sender, direction, time, text) via the bubble→sibling walk.
- **`wa_typer.py`** — real input:
  - locate the message composer (`EditControl`),
  - click it, type text (handling newlines via Shift+Enter), press Enter to send,
  - optional `--dry-run` to print without sending.

> These are the only two modules that touch the OS. Everything else is pure logic.

### B. Storage layer
- **`chat_db.py`** — local JSON DB (default):
  - atomic writes (temp file + `os.replace`),
  - deterministic message IDs (hash of lead+time+sender+text) for idempotent upserts,
  - collections: chats, messages, leads, agent state.
- **`crm/sync_to_firestore.py`** — optional exporter that mirrors the local DB into Firestore
  (the original `firestore_writer.py`, generalized).

### C. Command layer
- **`cli.py`** — one entry point, subcommands, JSON to stdout:
  ```
  python tool/cli.py scan --label "SVN APPS"
  python tool/cli.py list --label "SVN APPS"
  python tool/cli.py read "<chat name>" [--last N]
  python tool/cli.py send "<chat name>" "message" [--dry-run]
  python tool/cli.py agent "<chat name>" --mode sales --task "..." [--dry-run]
  python tool/cli.py db export
  ```
  Contract: results as JSON on stdout, machine-readable; logs/errors on stderr; non-zero exit on failure.

### D. Agent layer
- **`agent.py`** — the sales/support loop (see `AGENT_SPEC.md`).
- **`llm.py`** — thin client over three backends: **OpenAI-compatible** (OpenAI, Groq, Ollama,
  LM Studio), **Anthropic**, and **`opencode`** (host-agent; no API). Used only in autonomous mode
  for the first two; `opencode` is the default assisted path.
- **`prompts/*.md`** — persona + task templates injected into the prompt.

## 3. Data flow — read & store

```
login to WhatsApp Web (user)
        │
        ▼
cli.py scan ──► wa_reader reads chat list ──► chat_db upserts chats (idempotent)
        │
        ▼
cli.py read <chat> ──► wa_reader reads messages ──► chat_db upserts messages
```

## 4. Data flow — agent reply

```
cli.py agent <chat> --task "qualify the lead"
        │
        ├─► wa_reader.read_messages(chat)          (recent N messages)
        ├─► chat_db.load_lead(chat)                (labels, stage, notes)
        ├─► build prompt (persona + task + context)
        ├─► LLM (host agent in assisted mode, or llm.py in autonomous)
        │        │
        │        └─► reply text
        ├─► wa_typer.send(chat, reply)             (or print in --dry-run)
        └─► chat_db.save_agent_state(chat, ...)    (stage, next action, log)
```

## 5. Host integration surface

| Host | How it integrates | File |
|---|---|---|
| OpenCode | skill under skills dir | `SKILL.md` (frontmatter) |
| Claude Code / Claude Desktop | skill under `.claude/skills/<name>/` | `SKILL.md` |
| Cursor / Cline / other | agent runs `tool/cli.py` via shell | `SKILL.md` + README |
| Any MCP host | MCP server (deferred) | `tool/mcp_server.py` |

The CLI is the universal contract. `SKILL.md` is just the instruction layer that tells the host
LLM *how* to use the CLI.

## 6. Failure handling

- Stale UIA elements → re-find + `WM_GETOBJECT` re-kick + retries (already proven).
- WhatsApp tab not active → tab detection + real click + verify active document name.
- Console encoding crashes (emoji) → force UTF-8 stdout, write files as UTF-8.
- Sends are **never** fired without either explicit confirmation or an explicit `auto_send: true`.
