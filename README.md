# wasap-skill — OS-level WhatsApp agent (Windows)

A reusable, open-source **skill/plugin** that reads WhatsApp Web via OS-level UI Automation and can
act on it as a sales or support agent. No DOM, no CDP, no Playwright — it drives the real
WhatsApp Web tab the user is already logged into.

It is split into two parts:

| Part | Folder | What it does |
|---|---|---|
| **1 — Tool (the skill)** | `tool/` | Read chats/messages, capture leads, reply as an agent. Local JSON DB by default. |
| **2 — Firestore dashboard (optional)** | `crm/` | Browser CRM (leads, conversations, comments, tasks) backed by Firestore. |

---

## Quick start (Part 1 only)

```bash
# 1. clone
git clone <repo-url> wasap-skill && cd wasap-skill

# 2. install deps
cd tool
python -m pip install -r requirements.txt
copy config.example.json config.json

# 3. log into WhatsApp Web in Chrome, then:
python cli.py scan --label "SVN APPS"
python cli.py read "+91 88828 04131" --last 30
python cli.py send "+91 88828 04131" "Hi, following up!" --dry-run
```

## Install as a skill

- **OpenCode**: copy/symlink into `~/.config/opencode/skills/wasap-skill/`
- **Claude Code / Desktop**: copy/symlink into `~/.claude/skills/wasap-skill/`
- **Other hosts**: point the agent at `python tool/cli.py` (see `docs/SKILL_SPEC.md`)

## Agent modes

- **Assisted / `opencode` (default)** — the host LLM reads via the CLI, proposes a reply, you
  confirm before send. No API keys.
- **Autonomous** — `agent.py` loops with an API LLM and acts within guardrails. Backends:
  **OpenAI-compatible** (OpenAI, Groq, Ollama, LM Studio) and **Anthropic**. See `docs/AGENT_SPEC.md`.

## Storage

- **Default:** local JSON under `tool/data/` — private, zero-config.
- **Optional:** export to Firestore and use the `crm/` dashboard.

## Docs

- `docs/PLAN.md` — goals, decisions, roadmap
- `docs/ARCHITECTURE.md` — components & data flow
- `docs/SKILL_SPEC.md` — packaging & installation
- `docs/AGENT_SPEC.md` — sales/support agent
- `docs/DATA_MODEL.md` — local JSON + Firestore schemas

## Disclaimer

This tool drives WhatsApp Web through real OS-level input. Automated messaging may conflict with
WhatsApp's Terms of Service; the WhatsApp Business API is the officially supported route. Use
responsibly, keep `auto_send` off by default, and never bulk-blast.

## License

MIT (see `LICENSE`).
