# Skill packaging & installation

This document defines how `wasap-skill` is packaged as a **skill** that works across OpenCode,
Claude Code, Claude Desktop, and generic local-LLM hosts.

---

## 1. What a "skill" is here

A skill = a folder containing:

1. `SKILL.md` — YAML frontmatter (`name`, `description`) + plain-language instructions for the host LLM.
2. the `tool/` Python package it depends on.
3. (optional) `config.json`, prompts, data dir.

The host LLM reads the skill and then drives the tool by running its CLI. The heavy work
(reading WhatsApp, typing replies) is done by the Python tool, not by the LLM.

## 2. `SKILL.md` shape

```markdown
---
name: wasap
description: >-
  Read and act on WhatsApp Web (Windows) via OS-level UI Automation.
  Use when the user wants to read WhatsApp chats, capture leads, or reply
  as a sales/support agent. Windows-only.
---

# WhatsApp Agent

## Commands
- scan chats:  python tool/cli.py scan --label "<label>"
- read a chat: python tool/cli.py read "<chat>" --last 30
- send reply:  python tool/cli.py send "<chat>" "<message>"   # add --dry-run to preview
- run agent:   python tool/cli.py agent "<chat>" --mode sales --task "..."

## Rules
- Never send a message unless the user confirmed (or config has auto_send: true).
- Read the chat before replying; always consider recent context.
- Output is JSON on stdout; logs on stderr.
```

## 3. Installation by host

### OpenCode
- Copy the repo (or symlink) into the skills directory:
  `~/.config/opencode/skills/wasap-skill/`
- Or register project-locally: `.opencode/skills/wasap-skill/`
- The skill then appears in the agent's available skills and is loaded on matching requests.

### Claude Code / Claude Desktop
- Create/move into: `~/.claude/skills/wasap-skill/`
- Restart Claude Code. The skill is picked up via `SKILL.md`.

### Cursor / Cline / other agentic IDEs
- No built-in skill registry for all. Provide the folder and instruct the agent via the repo
  `README.md` + `SKILL.md`; the agent simply runs `python tool/cli.py ...` in a terminal.
- For Cursor: add `SKILL.md` contents to project rules/instructions.

### Any local LLM host (Ollama / LM Studio / llama.cpp + a harness)
- The tool is LLM-agnostic. The host must be able to run shell commands. Point it at `tool/cli.py`.
- For fully local autonomous mode, set an OpenAI-compatible `base_url` in `config.json`
  (e.g. `http://localhost:11434/v1` for Ollama) and a model name.

## 4. CLI contract (the universal interface)

- One entry point: `python tool/cli.py <command> [args] [--json]`
- Successful results → JSON object on stdout, exit code `0`.
- Errors → message on stderr, non-zero exit code.
- All reads are idempotent (deterministic message IDs).

### Commands (v1)

| Command | Purpose |
|---|---|
| `scan [--label L]` | scan chat list, upsert chats into local DB |
| `list [--label L]` | list known chats from DB (or live) |
| `read <chat> [--last N]` | read & store messages, print latest |
| `send <chat> <msg> [--dry-run]` | type & send a reply |
| `agent <chat> [--mode sales\|support] [--task T] [--dry-run]` | run agent loop |
| `db export` | dump local DB as JSON |
| `config show` | print resolved config |

## 5. Security & trust

- No cloud dependency to read/send (default local JSON).
- API keys (if used for autonomous mode) live in `config.json` (git-ignored), never committed.
- Default `auto_send: false`; every outbound message is human-confirmed unless explicitly overridden.
- The tool only interacts with WhatsApp Web when the user has it open and logged in.
