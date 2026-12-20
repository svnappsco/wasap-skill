# Plan — WhatsApp OS-Level Agent (`wasap-skill`)

> Vision: turn the OS-level WhatsApp Web reader we built into a **reusable, open-source skill/plugin**
> that anyone running OpenCode, Claude, or any local-LLM host can clone and start using after simply
> logging into WhatsApp Web.

---

## 1. Goals

1. **Split the monolith into two clean parts**
   - **Part 1 — `tool/`**: the WhatsApp agent (read chats, understand, reply as sales/support agent).
   - **Part 2 — `crm/`**: the Firestore-backed CRM dashboard (optional, separable).

2. **Make Part 1 a portable skill/plugin**
   - Clone → install into host → log into WhatsApp Web → use.
   - No DOM/CDP/Playwright. OS-level only (Windows UI Automation + real input).
   - The host LLM (Claude / OpenCode / local model) does the thinking; the tool does the reading/typing.

3. **Local JSON DB by default**
   - Firestore becomes optional. Default persistence is a local JSON store (no cloud, no keys).

4. **Add the agent capability**
   - Read a chat → build context → (host LLM or API LLM) decides a reply → tool types & sends it.
   - Personas: **sales agent** and **support agent**, driven by a user-given task.

---

## 2. Non-goals (for v1)

- No headless/DOM automation (deliberately avoided — fragile against WhatsApp updates & TOS).
- No macOS/Linux reader in v1 (Windows UIA only; see §7 Platform).
- No multi-account, no bulk broadcast (one chat at a time, human-in-the-loop by default).
- Not a full replacement for the WhatsApp Business API (that's a different, sanctioned product).

---

## 3. The two parts

| | Part 1 — `tool/` (the skill) | Part 2 — `crm/` (dashboard) |
|---|---|---|
| Purpose | Read + act on WhatsApp Web | View/annotate leads in a browser |
| Storage | **Local JSON (default)** | Firestore (optional export target) |
| Runtime | Python (UIA + input) | Firebase Hosting + Firestore |
| Deps | `uiautomation`, `pyautogui`, optional LLM SDK | Firebase CLI |
| Users | Anyone with Windows + WhatsApp Web | Same user, optional |

They are independent: `tool/` runs fine without `crm/`; `crm/` consumes data produced by `tool/`.

---

## 4. Key decisions (confirmed)

| Decision | Value |
|---|---|
| Repo/project name | **`wasap-skill`** (skill name `wasap`) |
| License | **MIT** |
| Interface surface | CLI + `SKILL.md` |
| MCP server | **deferred** (v2) |
| Default DB | local JSON (`tool/data/`) |
| LLM backends (autonomous) | **OpenAI-compatible**, **Anthropic**, **OpenCode/host** |
| Auto-send | off by default (human confirms) |
| Message identity | deterministic hash |

### LLM backends explained

`tool/llm.py` supports three ways to "think":

1. **`openai_compatible`** — any OpenAI-style endpoint (OpenAI, Groq, Ollama, LM Studio, vLLM).
2. **`anthropic`** — Anthropic Messages API (Claude).
3. **`opencode`** — no API: the **host agent** (OpenCode / Claude Code) is the brain; the tool
   only reads/types and the host decides the reply. This is the default, zero-key path.

---

## 5. Repository layout (target)

```
wasap-skill/
├── README.md
├── LICENSE
├── SKILL.md                 # skill manifest + instructions for the host LLM
├── tool/                    # Part 1 — the WhatsApp agent
│   ├── cli.py               # single entry point: python tool/cli.py <command>
│   ├── wa_reader.py         # UIA reader (window/tab/chat-list/messages)
│   ├── wa_typer.py          # type & send replies (composer + Enter)
│   ├── scanner.py           # full chat-list scan with label filter
│   ├── chat_db.py           # local JSON DB (default)
│   ├── agent.py             # autonomous sales/support agent loop
│   ├── llm.py               # LLM client (openai-compatible / anthropic / opencode)
│   ├── config.example.json  # copy to config.json
│   ├── prompts/
│   │   ├── sales_agent.md
│   │   └── support_agent.md
│   └── requirements.txt
├── crm/                     # Part 2 — Firestore dashboard (optional)
│   ├── README.md
│   ├── public/index.html
│   ├── public/app.js
│   ├── firestore.rules
│   ├── firebase.json
│   └── sync_to_firestore.py
└── docs/
    ├── PLAN.md              # this file
    ├── ARCHITECTURE.md
    ├── SKILL_SPEC.md
    ├── AGENT_SPEC.md
    └── DATA_MODEL.md
```

---

## 6. Build order (milestones)

1. **Extract & generalize** — move `wa_reader.py` → `tool/`, make label filter configurable, drop hardcoded `SVN APPS`.
2. **Local JSON DB** — `chat_db.py` with atomic writes + deterministic message IDs.
3. **CLI** — `scan`, `read`, `list`, `send`, `db export`.
4. **Typer** — `wa_typer.py` (find composer → click → type → Enter).
5. **Agent** — `agent.py` + `llm.py` + personas (assisted mode first, then autonomous).
6. **Skill packaging** — `SKILL.md` + install docs for Claude Code / OpenCode / generic.
7. **Part 2 split** — move Firestore pieces to `crm/`, add `sync_to_firestore.py`.
8. **Docs, LICENSE, README** — polish for public repo.
9. **(v2) MCP server** — structured tool bridge.

---

## 7. Platform & scope notes

- **Windows-only in v1.** The reader relies on Windows UI Automation (`uiautomation` + `comtypes`).
  macOS (AX API) and Linux (AT-SPI) would need separate readers behind a common interface.
- **WhatsApp Web may re-render** and drop the accessibility tree. We already solve this with the
  MSAA `WM_GETOBJECT` "screen-reader kick" — that stays in `wa_reader.py`.
- **Compliance:** automated typing in WhatsApp Web sits in a gray area vs. the Business API ToS.
  Default is human-confirmed sends, one chat at a time, no bulk blast. README carries a disclaimer.
