# CRM dashboard (optional) — Part 2 of wasap-skill

A Firebase-hosted, three-column CRM dashboard (leads table → lead detail with
client details + conversation · comments · tasks & reminders). It is **optional**:
the `tool/` skill works entirely without it, using local JSON.

## Setup

1. Create a Firebase project and web app, then replace the config in `public/app.js`.
2. Create a Firestore database and deploy the rules:

   ```bash
   firebase use <project-id>
   firebase deploy --only firestore:rules --only hosting
   ```

3. Give your exporter a service account key with Firestore access and save it as
   `crm/service-account.json` (git-ignored).

## Sync data from the tool

```bash
# from repo root
python tool/cli.py scan --label "SVN APPS"     # capture chats (local JSON)
python tool/cli.py read "<chat>"               # capture messages per chat
python crm/sync_to_firestore.py --label "SVN APPS"
```

`sync_to_firestore.py` reads `tool/data/` and writes `leads/{id}` +
`leads/{id}/messages/{msg_id}` into Firestore.

## Files

- `public/index.html`, `public/app.js` — Tailwind + Firebase dashboard
- `firestore.rules` — allow read/write for signed-in users
- `firebase.json` — hosting + rules config
- `sync_to_firestore.py` — exporter from local JSON → Firestore
