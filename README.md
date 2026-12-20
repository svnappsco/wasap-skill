# wasap-skill — OS-level WhatsApp agent for Windows

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/platform-Windows-0078D6.svg)](#windows-only-note)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](tool/requirements.txt)

**Read WhatsApp Web, capture leads, and reply as a sales or support agent — entirely through
OS-level input. No DOM, no CDP, no Playwright, no browser automation.**

`wasap-skill` drives the real WhatsApp Web tab you are already logged into, using Windows UI
Automation to *read* and real mouse/keyboard input to *act*. It is packaged as a **skill** you
can drop into OpenCode, Claude Code, or any local-LLM host that can run shell commands.

---

## Why

- **No browser automation** — it never touches the page's DOM, so it isn't broken by WhatsApp's
  obfuscated markup and doesn't run a headless browser.
- **Runs where you already are** — just log into WhatsApp Web; the tool finds your tab and works
  in it (even in the background).
- **Local-first** — stores everything in local JSON by default; no cloud, no API keys required.
- **Agent-ready** — read a chat, understand context, and type a reply as a sales or support agent.

## Features

- 📖 Read the **chat list** (name, time, preview, **labels**) and filter by label (e.g. `SVN APPS`)
- 💬 Read a chat's **messages** (sender, direction, time, text)
- 🧲 **Scan the entire chat list** (scrolls via UIA ScrollPattern) to count/capture every lead
- 💾 **Local JSON DB** by default — atomic writes, deterministic message IDs (idempotent re-sync)
- ⌨️ **Type & send replies** through the real composer (newlines + Enter)
- 🤖 **Sales/support agent** — assisted (host LLM) or autonomous (OpenAI-compatible / Anthropic)
- 🗄️ Optional **Firestore CRM dashboard** (leads, conversations, comments, tasks)

## Two parts

| Part | Folder | What it does |
|---|---|---|
| **1 — Tool (the skill)** | `tool/` | Read chats/messages, capture leads, reply as an agent. Local JSON DB by default. |
| **2 — Firestore dashboard (optional)** | `crm/` | Browser CRM (leads, conversation, comments, tasks) backed by Firestore. |

They are independent: `tool/` works without `crm/`; `crm/` consumes what `tool/` produces.

---

## Quick start

```bash
# 1. clone
git clone https://github.com/svnappsco/wasap-skill.git
cd wasap-skill

# 2. install deps
cd tool
python -m pip install -r requirements.txt
copy config.example.json config.json      # Windows; cp on macOS/Linux

# 3. log into WhatsApp Web in Chrome, then:
python cli.py scan --label "SVN APPS"      # capture chat list → local DB
python cli.py list --label "SVN APPS"      # list saved leads
python cli.py read "+91 88828 04131" --last 30
python cli.py send "+91 88828 04131" "Hi, following up!" --dry-run
python cli.py agent "+91 88828 04131" --mode sales --task "qualify the lead" --dry-run
```

## Install as a skill

- **OpenCode**: copy/symlink into `~/.config/opencode/skills/wasap-skill/`
- **Claude Code / Desktop**: copy/symlink into `~/.claude/skills/wasap-skill/`
- **Other hosts**: point the agent at `python tool/cli.py` (see `docs/SKILL_SPEC.md`)

## Agent modes

- **Assisted / `opencode` (default)** — the host LLM reads via the CLI, proposes a reply, and you
  confirm before send. No API keys.
- **Autonomous** — `agent.py` loops with an API LLM and acts within guardrails. Backends:
  **OpenAI-compatible** (OpenAI, Groq, Ollama, LM Studio) and **Anthropic**.
  See `docs/AGENT_SPEC.md`.

## CLI reference

```bash
python tool/cli.py scan   [--label L] [--visible]
python tool/cli.py list   [--label L]
python tool/cli.py read   <chat> [--last N]
python tool/cli.py send   <chat> <message> [--dry-run]
python tool/cli.py agent  <chat> [--mode sales|support] [--task T] [--dry-run]
python tool/cli.py db     export [--file out.json]
python tool/cli.py config show
```

Results are JSON on stdout, logs on stderr, non-zero exit on failure.

## Storage

- **Default:** local JSON under `tool/data/` — private, zero-config.
- **Optional:** export to Firestore and use the `crm/` dashboard
  (`python crm/sync_to_firestore.py`).

## Docs

- `docs/PLAN.md` — goals, decisions, roadmap
- `docs/ARCHITECTURE.md` — components & data flow
- `docs/SKILL_SPEC.md` — packaging & installation
- `docs/AGENT_SPEC.md` — sales/support agent
- `docs/DATA_MODEL.md` — local JSON + Firestore schemas

## Windows-only note

Reading is implemented via Windows UI Automation (`uiautomation`). macOS (AX API) and Linux
(AT-SPI) would need separate readers behind a common interface — not in v1.

## Disclaimer

This tool drives WhatsApp Web through real OS-level input. Automated messaging may conflict with
WhatsApp's Terms of Service; the WhatsApp Business API is the officially supported route. Use
responsibly, keep `auto_send` off by default, and never bulk-blast.

## License

MIT — see [LICENSE](LICENSE).
