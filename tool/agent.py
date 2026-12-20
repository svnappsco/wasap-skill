"""Sales/support agent: read a chat, build context, get a reply, and send it.

Two modes (see docs/AGENT_SPEC.md):
  - assisted  (opencode provider): print context + a proposed instruction; the
               host LLM reasons and drives `cli.py send` itself.
  - autonomous (openai_compatible / anthropic): call the API LLM and act.
"""
import json
import os
import sys
import time

import chat_db
import llm
import wa_reader as w
import wa_typer

HERE = os.path.dirname(os.path.abspath(__file__))


def load_config():
    cfg_path = os.path.join(HERE, "config.json")
    example = os.path.join(HERE, "config.example.json")
    if os.path.exists(cfg_path):
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    else:
        with open(example, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    return cfg


def save_config(cfg):
    """Persist config back to config.json (atomic write)."""
    cfg_path = os.path.join(HERE, "config.json")
    tmp = cfg_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, cfg_path)


def load_persona(mode):
    mode = (mode or "sales").lower()
    if mode not in ("sales", "support"):
        mode = "sales"
    p = os.path.join(HERE, "prompts", f"{mode}_agent.md")
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            return f.read()
    return ""


def find_chat_row(window, name):
    """Find a chat row in the visible list by substring match (case-insensitive)."""
    rows = w.read_chat_list(window, label_filter=None)
    name = name.strip().lower()
    for r in rows:
        if name in (r.get("name") or "").lower():
            return r
    # allow matching by phone digits
    digits = "".join(ch for ch in name if ch.isdigit())
    if digits:
        for r in rows:
            rdigits = "".join(ch for ch in (r.get("name") or "") if ch.isdigit())
            if digits and digits in rdigits:
                return r
    return None


def ensure_chat_open(window, name):
    if name:
        row = find_chat_row(window, name)
        if row is None:
            raise RuntimeError(f"chat {name!r} not visible — open it manually, or widen the list")
        w.open_chat(window, row)
        time.sleep(1.0)
    return name or (w.safe_attr(w.root_webarea(window), "Name") or "")


def build_messages(cfg, persona, chat, messages, task):
    lines = [persona.strip(), ""]
    rules = cfg.get("rules") or {}
    if rules:
        lines.append("Business rules:")
        for k, v in rules.items():
            if v:
                lines.append(f"- {k}: {v}")
        lines.append("")
    if chat:
        lines.append(f"Contact: {chat.get('name', '')}")
        if chat.get("labels"):
            lines.append(f"Labels: {', '.join(chat['labels'])}")
        if chat.get("phone"):
            lines.append(f"Phone: {chat['phone']}")
    lines.append("")
    lines.append(f"Your task for this conversation: {task or 'respond helpfully'}")
    lines.append("")
    lines.append("Recent conversation:")
    if not messages:
        lines.append("(no messages yet)")
    for m in messages:
        who = "You" if m.get("direction") == "out" else m.get("sender", "?")
        lines.append(f"[{m.get('time', '')}] {who}: {m.get('text', '')}")
    lines.append("")
    lines.append("Reply with ONLY the message to send. No preamble, no quotes.")
    system = "\n".join(lines)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "Write the next reply."},
    ]


def run(cfg, chat_name, task, mode=None, dry_run=True):
    mode = mode or cfg.get("agent", {}).get("mode", "sales")
    db = chat_db.DB(os.path.join(HERE, cfg.get("data_dir", "data")))
    persona = load_persona(mode)

    win = w.whatsapp_window()
    if not win:
        raise RuntimeError("no WhatsApp window found")
    if not w.ensure_whatsapp_tab(win):
        raise RuntimeError("could not activate WhatsApp tab")

    ensure_chat_open(win, chat_name)

    raw_msgs = w.read_messages(win)
    # persist
    lid = None
    if chat_name:
        lid = chat_db.lead_id(chat_name)
        db.upsert_messages(lid, raw_msgs)
        db.upsert_chat({"name": chat_name})
    chat = db.get_chat(lid) if lid else None
    max_ctx = cfg.get("agent", {}).get("max_context_messages", 30)
    recent = raw_msgs[-max_ctx:]

    messages = build_messages(cfg, persona, chat, recent, task)
    llm_cfg = cfg.get("llm", {})
    provider = (llm_cfg.get("provider") or "opencode").lower()

    if provider == "opencode":
        # assisted mode: hand context back to the host agent
        result = {
            "mode": "assisted",
            "chat": chat_name,
            "context_messages": recent,
            "system_prompt": messages[0]["content"],
            "hint": ("Review the conversation and reply via: "
                     "python tool/cli.py send \"<chat>\" \"<your reply>\""),
        }
        if not dry_run:
            print(json.dumps(result, ensure_ascii=False))
        return result

    # autonomous mode
    reply = llm.complete(llm_cfg, messages)
    sent = False
    if not dry_run:
        sent = wa_typer.send_reply(win, reply)
    if lid:
        st = db.get_state(lid)
        st.setdefault("history", []).append({"at": chat_db._now(), "text": reply})
        st["last_reply"] = reply
        st["mode"] = mode
        st["task"] = task
        db.save_state(lid, st)
    return {"mode": "autonomous", "chat": chat_name, "reply": reply, "sent": sent}
