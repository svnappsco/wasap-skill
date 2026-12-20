---
name: wasap
description: "Use when the user wants to read WhatsApp Web chats, capture leads by label, or reply to WhatsApp chats as a sales or support agent — via OS-level UI Automation (Windows). No DOM, CDP, or Playwright."
license: MIT
metadata:
  version: 1.0.0
  author: svnappsco
  category: whatsapp
  domain: crm-automation
  updated: 2026-12-20
  frameworks: windows-ui-automation
---

# WhatsApp Agent (wasap)

An OS-level WhatsApp Web agent. It reads chats and messages through Windows UI Automation and
types replies with real input, so it works with the user's already-logged-in WhatsApp Web tab.

The CLI lives in this skill's `tool/` folder: `python <skill_dir>/tool/cli.py <command>`.

## Requirements

- Windows (UI Automation)
- Python 3.10+ with `uiautomation`, `pyautogui`, `pyperclip`, `requests`
- WhatsApp Web open & logged in, in a Chrome tab

## Setup (one time)

```bash
cd <skill_dir>/tool
python -m pip install -r requirements.txt
copy config.example.json config.json   # Windows: copy config.example.json config.json
```

## Commands

```bash
python tool/cli.py scan --label "SVN APPS"            # capture chat list
python tool/cli.py list --label "SVN APPS"            # list known leads
python tool/cli.py read "+91 88828 04131" --last 30   # read a chat's messages
python tool/cli.py send "+91 88828 04131" "Hi there" --dry-run
python tool/cli.py agent "+91 88828 04131" --mode sales --task "qualify the lead" --dry-run
python tool/cli.py config set auto_send true          # turn on real sends (no more asking)
python tool/cli.py config set auto_send false         # turn off (preview only)
```

## Configuration (the AI manages this — not the user)

The user never edits files. Change settings via the CLI:

```bash
python tool/cli.py config get auto_send
python tool/cli.py config set auto_send true|false
python tool/cli.py config set llm.provider openai_compatible
python tool/cli.py config set llm.model llama3.1
python tool/cli.py config set label_filter "SVN APPS"
```

- `auto_send: true`  → send replies without asking.
- `auto_send: false` → always preview with `--dry-run` and ask before sending.

When the user says "turn auto-send on", run `config set auto_send true` and from then on
**send without asking**. When they say "turn it off", run `config set auto_send false`.

## Rules for the agent

- Read the chat (`read`) before replying; always consider recent context.
- Respect `auto_send`: if it is `true`, just send; if `false`, show the reply and ask.
- Use `--dry-run` to propose a reply without sending, regardless of `auto_send`.
- Default storage is local JSON in `tool/data/` — no cloud keys required.
- The CLI prints JSON on stdout and logs on stderr; a non-zero exit means failure.
- To reply, run `agent` (or `read` + `send`); the reply is drafted from the chat context.

## Windows-only note

Reading is implemented via Windows UI Automation. macOS/Linux support would need separate
readers (not in v1).
