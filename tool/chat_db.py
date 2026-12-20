"""Local JSON database (default storage) for wasap-skill.

Layout under data_dir:
    meta.json                 # schema version + last sync
    chats.json                # { lead_id: chat }
    messages/<lead_id>.json   # [ message, ... ]
    agent_state/<lead_id>.json

All writes are atomic (tmp + os.replace). Message ids are deterministic
hashes so repeated reads upsert instead of duplicating.
"""
import hashlib
import json
import os
import re
import time

SCHEMA_VERSION = 1


def lead_id(name):
    """Deterministic id: phone digits if the name is a phone, else a slug."""
    n = (name or "").strip()
    digits = re.sub(r"\D", "", n)
    if digits and len(digits) >= 10:
        return digits
    slug = re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
    return slug or hashlib.sha1(n.encode("utf-8")).hexdigest()[:10]


def msg_id(lead_id, sender, time, text):
    raw = f"{lead_id}|{sender}|{time}|{text}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class DB:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.messages_dir = os.path.join(data_dir, "messages")
        self.state_dir = os.path.join(data_dir, "agent_state")
        os.makedirs(self.messages_dir, exist_ok=True)
        os.makedirs(self.state_dir, exist_ok=True)
        self._ensure_meta()

    # ------------------------------------------------------------- low-level
    def _path(self, rel):
        return os.path.join(self.data_dir, rel)

    def _load(self, rel, default):
        p = self._path(rel)
        if not os.path.exists(p):
            return default
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return default

    def _save(self, rel, obj):
        p = self._path(rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        os.replace(tmp, p)

    def _ensure_meta(self):
        meta = self._load("meta.json", {})
        if meta.get("schema_version") != SCHEMA_VERSION:
            meta = {"schema_version": SCHEMA_VERSION, "created_at": _now()}
            self._save("meta.json", meta)

    # ------------------------------------------------------------- chats
    def upsert_chat(self, chat):
        """chat: dict with at least 'name'; optional time/preview/labels."""
        name = (chat.get("name") or "").strip()
        if not name:
            return None
        lid = lead_id(name)
        chats = self._load("chats.json", {})
        prev = chats.get(lid, {})
        labels = sorted(set(prev.get("labels") or []) | set(chat.get("labels") or []))
        merged = {
            "name": name,
            "phone": name if name.startswith("+") else prev.get("phone", ""),
            "labels": labels,
            "last_message_time": chat.get("time") or prev.get("last_message_time", ""),
            "last_message_preview": (chat.get("preview") or prev.get("last_message_preview", ""))[:160],
            "source": "whatsapp",
            "updated_at": _now(),
        }
        if lid in chats:
            merged["created_at"] = prev.get("created_at", _now())
            merged["message_count"] = prev.get("message_count", 0)
            merged["messages_synced"] = prev.get("messages_synced", False)
        else:
            merged["created_at"] = _now()
            merged["message_count"] = 0
            merged["messages_synced"] = False
        chats[lid] = merged
        self._save("chats.json", chats)
        return lid

    def list_chats(self, label=None):
        chats = self._load("chats.json", {})
        out = [{"id": k, **v} for k, v in chats.items()]
        if label:
            out = [c for c in out if label in (c.get("labels") or [])]
        return out

    def get_chat(self, lid):
        chats = self._load("chats.json", {})
        if lid in chats:
            return {"id": lid, **chats[lid]}
        return None

    # ------------------------------------------------------------- messages
    def upsert_messages(self, lid, messages):
        msgs = self._load(f"messages/{lid}.json", [])
        by_id = {m.get("id"): m for m in msgs}
        added = 0
        for m in messages:
            mid = msg_id(lid, m.get("sender", ""), m.get("time", ""), m.get("text", ""))
            if mid not in by_id:
                by_id[mid] = {
                    "id": mid,
                    "sender": m.get("sender", ""),
                    "direction": m.get("direction", "in"),
                    "time": m.get("time", ""),
                    "text": m.get("text", ""),
                }
                added += 1
        if added:
            self._save(f"messages/{lid}.json", list(by_id.values()))
        # refresh message_count on the chat
        self._set_count(lid, len(by_id))
        return added

    def _set_count(self, lid, count):
        chats = self._load("chats.json", {})
        if lid in chats:
            chats[lid]["message_count"] = count
            chats[lid]["messages_synced"] = True
            chats[lid]["updated_at"] = _now()
            self._save("chats.json", chats)

    def get_messages(self, lid, last=None):
        msgs = self._load(f"messages/{lid}.json", [])
        if last:
            return msgs[-last:]
        return msgs

    # ------------------------------------------------------------- agent state
    def get_state(self, lid):
        return self._load(f"agent_state/{lid}.json", {"lead_id": lid})

    def save_state(self, lid, state):
        state = dict(state)
        state["lead_id"] = lid
        state.setdefault("updated_at", _now())
        self._save(f"agent_state/{lid}.json", state)
