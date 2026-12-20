"""wasap-skill CLI — single entry point.

    python tool/cli.py scan  [--label L] [--visible]
    python tool/cli.py list  [--label L]
    python tool/cli.py read  <chat> [--last N]
    python tool/cli.py send  <chat> <message> [--dry-run]
    python tool/cli.py agent <chat> [--mode sales|support] [--task T] [--dry-run]
    python tool/cli.py db    export [--file out.json]
    python tool/cli.py config show
    python tool/cli.py config get <key>
    python tool/cli.py config set <key> <value>   # e.g. auto_send true, llm.provider anthropic

Results are JSON on stdout; logs on stderr; non-zero exit on failure.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import agent
import chat_db
import scanner
import wa_reader as w
import wa_typer

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def get_db(cfg):
    return chat_db.DB(os.path.join(HERE, cfg.get("data_dir", "data")))


def cmd_scan(args, cfg):
    win = w.whatsapp_window()
    if not win:
        fail("no WhatsApp window found")
    if not w.ensure_whatsapp_tab(win):
        fail("could not activate WhatsApp tab")
    label = args.label or cfg.get("label_filter")
    if args.visible:
        chats = w.read_chat_list(win, label_filter=label)
    else:
        chats = scanner.scan(win, label=label)
    db = get_db(cfg)
    lids = [db.upsert_chat(c) for c in chats]
    out({"label": label, "total": len(chats), "saved": len([x for x in lids if x]),
         "chats": chats})


def cmd_list(args, cfg):
    db = get_db(cfg)
    label = args.label or cfg.get("label_filter")
    chats = db.list_chats(label=label)
    out({"label": label, "total": len(chats), "chats": chats})


def _open_and_read(win, chat_name):
    row = agent.find_chat_row(win, chat_name) if chat_name else None
    if chat_name and row is None:
        fail(f"chat {chat_name!r} not visible — open it manually first")
    if row:
        w.open_chat(win, row)
        import time
        time.sleep(1.0)
    return w.read_messages(win)


def cmd_read(args, cfg):
    win = w.whatsapp_window()
    if not win:
        fail("no WhatsApp window found")
    if not w.ensure_whatsapp_tab(win):
        fail("could not activate WhatsApp tab")
    msgs = _open_and_read(win, args.chat)
    db = get_db(cfg)
    if args.chat:
        lid = chat_db.lead_id(args.chat)
        db.upsert_chat({"name": args.chat})
        db.upsert_messages(lid, msgs)
    if args.last:
        msgs = msgs[-args.last:]
    out({"chat": args.chat, "total": len(msgs), "messages": msgs})


def cmd_send(args, cfg):
    win = w.whatsapp_window()
    if not win:
        fail("no WhatsApp window found")
    if not w.ensure_whatsapp_tab(win):
        fail("could not activate WhatsApp tab")
    _open_and_read(win, args.chat)
    dry = args.dry_run or not cfg.get("auto_send", False)
    sent = wa_typer.send_reply(win, args.message, dry_run=dry)
    out({"chat": args.chat, "message": args.message, "dry_run": dry, "sent": sent})


def cmd_agent(args, cfg):
    dry = args.dry_run or not cfg.get("auto_send", False)
    res = agent.run(cfg, args.chat, args.task, mode=args.mode, dry_run=dry)
    out(res)


def cmd_db(args, cfg):
    db = get_db(cfg)
    if args.export:
        chats = db.list_chats()
        data = {"chats": chats, "messages": {}}
        for c in chats:
            data["messages"][c["id"]] = db.get_messages(c["id"])
        if args.file:
            with open(args.file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            out({"exported": args.file, "chats": len(chats)})
        else:
            out(data)


def _mask(cfg):
    cfg = json.loads(json.dumps(cfg))
    if cfg.get("llm", {}).get("api_key"):
        cfg["llm"]["api_key"] = "***"
    return cfg


def _coerce(v):
    v = (v or "").strip()
    low = v.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("null", "none", ""):
        return None
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    return v


def _get_path(obj, path):
    cur = obj
    for p in path.split("."):
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
    return cur


def _set_path(obj, path, value):
    parts = path.split(".")
    cur = obj
    for p in parts[:-1]:
        if not isinstance(cur.get(p), dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = value


def cmd_config(args, cfg):
    action = args.config_cmd or "show"
    if action == "show":
        out(_mask(cfg))
    elif action == "get":
        out({args.key: _get_path(cfg, args.key)})
    elif action == "set":
        _set_path(cfg, args.key, _coerce(args.value))
        agent.save_config(cfg)
        out(_mask(cfg))
    else:
        out(_mask(cfg))


def main():
    p = argparse.ArgumentParser(prog="wasap", description="OS-level WhatsApp agent")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="scan the chat list and save leads")
    s.add_argument("--label")
    s.add_argument("--visible", action="store_true", help="only the visible list (no scroll)")
    s.set_defaults(fn=cmd_scan)

    l = sub.add_parser("list", help="list saved leads")
    l.add_argument("--label")
    l.set_defaults(fn=cmd_list)

    r = sub.add_parser("read", help="read a chat's messages")
    r.add_argument("chat", nargs="?", default=None)
    r.add_argument("--last", type=int, default=None)
    r.set_defaults(fn=cmd_read)

    sd = sub.add_parser("send", help="type & send a reply")
    sd.add_argument("chat")
    sd.add_argument("message")
    sd.add_argument("--dry-run", action="store_true")
    sd.set_defaults(fn=cmd_send)

    a = sub.add_parser("agent", help="run the sales/support agent")
    a.add_argument("chat", nargs="?", default=None)
    a.add_argument("--mode", choices=["sales", "support"], default=None)
    a.add_argument("--task", default=None)
    a.add_argument("--dry-run", action="store_true")
    a.set_defaults(fn=cmd_agent)

    d = sub.add_parser("db", help="local DB utilities")
    d.add_argument("export", nargs="?", default=None)
    d.add_argument("--file", default=None)
    d.set_defaults(fn=cmd_db)

    c = sub.add_parser("config", help="config utilities")
    csub = c.add_subparsers(dest="config_cmd")
    csub.add_parser("show").set_defaults(fn=cmd_config)
    cg = csub.add_parser("get"); cg.add_argument("key"); cg.set_defaults(fn=cmd_config)
    cs = csub.add_parser("set"); cs.add_argument("key"); cs.add_argument("value"); cs.set_defaults(fn=cmd_config)
    c.set_defaults(fn=cmd_config)

    args = p.parse_args()
    cfg = agent.load_config()
    try:
        args.fn(args, cfg)
    except Exception as e:
        fail(str(e))


if __name__ == "__main__":
    main()
