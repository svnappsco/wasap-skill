# Data model — local JSON (default) & Firestore (optional)

## 1. Local JSON layout

Default root: `tool/data/` (configurable via `config.json` → `data_dir`).

```
tool/data/
├── meta.json                 # last scan/sync timestamps, schema version
├── chats.json                # chat list (leads) — one record per chat
├── messages/
│   └── <lead_id>.json        # message history per chat
├── agent_state/
│   └── <lead_id>.json        # agent memory: stage, next action, log
```

All writes are atomic (write to `*.tmp`, then `os.replace`).

## 2. Entities

### chat (lead) — `chats.json`

```json
{
  "<lead_id>": {
    "name": "+91 88828 04131",
    "phone": "+91 88828 04131",
    "labels": ["SVN APPS"],
    "last_message_time": "3:52 pm",
    "last_message_preview": "SVN-QC-App-v1.0.0.apk",
    "source": "whatsapp",
    "created_at": "2026-12-18T16:00:00Z",
    "updated_at": "2026-12-20T10:00:00Z",
    "message_count": 18
  }
}
```

`lead_id` is deterministic: phone digits if the name is a phone number, else a slug of the name
(e.g. `sanjusharma-svn-lead`).

### message — `messages/<lead_id>.json`

```json
[
  {
    "id": "a1b2c3...",          // sha1(lead_id|sender|time|text)[:20]
    "sender": "You",
    "direction": "out",          // "out" | "in"
    "time": "3:44 pm",
    "text": "apka rahega"
  }
]
```

`id` is the deterministic dedupe key — re-running a read **upserts** instead of duplicating.

### agent state — `agent_state/<lead_id>.json`

```json
{
  "lead_id": "918882804131",
  "stage": "qualified",         // sales stage or support status
  "next_action": "schedule demo",
  "notes": "wants quick-commerce app",
  "last_reply_at": "2026-12-20T10:05:00Z",
  "history": [ { "at": "...", "role": "assistant", "text": "..." } ]
}
```

## 3. Message identity & idempotency

`id = sha1(f"{lead_id}|{sender}|{time}|{text}")[:20]`

- Deterministic → safe to re-read, merge, dedupe across runs.
- Caveat: `time` is WhatsApp's displayed time (not epoch). For stronger identity we can later
  add the on-screen `data-pre-plain-text` timestamp if reachable; v1 uses the display time.

## 4. Optional Firestore mapping (`crm/`)

Local JSON is the source of truth. `sync_to_firestore.py` mirrors it:

| Local | Firestore |
|---|---|
| `chats.json` record | `leads/{lead_id}` |
| `messages/<lead_id>.json` | `leads/{lead_id}/messages/{id}` |
| agent notes/comments/tasks (dashboard) | `leads/{lead_id}/comments`, `tasks` |

The CRM dashboard (`crm/public/`) reads Firestore directly for its 3-column lead view
(client details + conversation · comments · tasks & reminders).

## 5. Schema versioning

`meta.json` carries `schema_version`. On load, `chat_db.py` runs migrations if the version is
older, keeping local DBs upgradeable.
