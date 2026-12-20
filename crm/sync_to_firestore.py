"""Export the local wasap-skill DB into Firestore (optional CRM dashboard).

Reads tool/data (local JSON) and mirrors it into:
    leads/{lead_id}
    leads/{lead_id}/messages/{msg_id}

Requires a Firebase service account key (service-account.json) with Firestore
write access. See crm/README.md.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tool"))

import chat_db


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tool", "data"))
    ap.add_argument("--service-account", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "service-account.json"))
    ap.add_argument("--label", default=None)
    args = ap.parse_args()

    sa = os.path.abspath(args.service_account)
    if not os.path.exists(sa):
        print(f"service account not found: {sa}", file=sys.stderr)
        sys.exit(1)

    import firebase_admin
    from firebase_admin import credentials, firestore

    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(sa))
    db = firestore.client()

    local = chat_db.DB(os.path.abspath(args.data_dir))
    chats = local.list_chats(label=args.label)
    print(f"exporting {len(chats)} leads ...")

    for c in chats:
        lid = c["id"]
        lead_ref = db.collection("leads").document(lid)
        lead_ref.set({
            "name": c.get("name", ""),
            "phone": c.get("phone", ""),
            "labels": c.get("labels", []),
            "last_message_time": c.get("last_message_time", ""),
            "last_message_preview": c.get("last_message_preview", "")[:160],
            "message_count": c.get("message_count", 0),
            "source": "whatsapp",
            "updated_at": firestore.SERVER_TIMESTAMP,
        }, merge=True)

        msgs = local.get_messages(lid)
        batch = db.batch()
        n = 0
        for m in msgs:
            batch.set(lead_ref.collection("messages").document(m["id"]), {
                "lead_id": lid,
                "sender": m.get("sender", ""),
                "direction": m.get("direction", "in"),
                "time": m.get("time", ""),
                "text": m.get("text", ""),
            }, merge=True)
            n += 1
            if n % 400 == 0:
                batch.commit()
                batch = db.batch()
        if n % 400:
            batch.commit()
        print(f"  {lid}: {n} messages")

    print("done")


if __name__ == "__main__":
    main()
