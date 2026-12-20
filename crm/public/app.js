/* wasap-skill CRM dashboard — Firebase Auth + Firestore (compat SDK) */
const firebaseConfig = {
  apiKey: "YOUR_API_KEY",
  authDomain: "YOUR_PROJECT.firebaseapp.com",
  projectId: "YOUR_PROJECT_ID",
  storageBucket: "YOUR_PROJECT.appspot.com",
  messagingSenderId: "YOUR_SENDER_ID",
  appId: "YOUR_APP_ID"
};

firebase.initializeApp(firebaseConfig);
const auth = firebase.auth();
const db = firebase.firestore();

const $ = (id) => document.getElementById(id);
let selectedLeadId = null;
let allLeads = [];

/* ---------------- Auth ---------------- */
$("signin-btn").addEventListener("click", async () => {
  const provider = new firebase.auth.GoogleAuthProvider();
  try {
    await auth.signInWithPopup(provider);
  } catch (e) {
    $("auth-error").textContent = e.message;
    $("auth-error").classList.remove("hidden");
  }
});
$("signout-btn").addEventListener("click", () => auth.signOut());

auth.onAuthStateChanged((user) => {
  if (user) {
    $("auth-screen").classList.add("hidden");
    $("app").classList.remove("hidden");
    $("user-name").textContent = user.displayName || user.email;
    $("user-avatar").src = user.photoURL || "";
    listenLeads();
  } else {
    $("auth-screen").classList.remove("hidden");
    $("app").classList.add("hidden");
  }
});

/* ---------------- Leads ---------------- */
function listenLeads() {
  db.collection("leads").orderBy("updated_at", "desc")
    .onSnapshot((snap) => {
      allLeads = [];
      snap.forEach((doc) => allLeads.push({ id: doc.id, ...doc.data() }));
      renderStats();
      renderLeads();
    }, (err) => console.error("leads error", err));
}

function renderStats() {
  const total = allLeads.length;
  const msgs = allLeads.reduce((s, l) => s + (l.message_count || 0), 0);
  $("stat-leads").textContent = total;
  $("stat-messages").textContent = msgs;
  $("stat-active").textContent = allLeads.filter((l) => isToday(l.last_message_time)).length;
  $("stat-avg").textContent = total ? (msgs / total).toFixed(1) : 0;
}

function isToday(t) {
  // t is like "3:43 pm" read today, or "Yesterday", "1:23 pm", etc.
  return /am|pm/.test(t || "");
}

function renderLeads() {
  const q = ($("search").value || "").toLowerCase();
  const rows = allLeads.filter((l) =>
    (l.name || "").toLowerCase().includes(q) ||
    (l.phone || "").includes(q) ||
    (l.last_message_preview || "").toLowerCase().includes(q)
  );
  const body = $("leads-body");
  body.innerHTML = "";
  $("leads-empty").classList.toggle("hidden", rows.length !== 0);
  rows.forEach((lead) => {
    const tr = document.createElement("tr");
    tr.className = "hover:bg-gray-50 cursor-pointer transition";
    tr.onclick = () => openLead(lead);
    const initials = (lead.name || "?").slice(0, 2).toUpperCase();
    tr.innerHTML = `
      <td class="px-5 py-3">
        <div class="flex items-center gap-3">
          <div class="w-9 h-9 rounded-full bg-blue-100 text-blue-600 flex items-center justify-center font-semibold text-xs">${initials}</div>
          <div class="min-w-0">
            <p class="font-medium truncate">${esc(lead.name || "")}</p>
            <p class="text-xs text-gray-400 truncate">${esc(lead.phone || "")}</p>
          </div>
        </div>
      </td>
      <td class="px-3 py-3">${(lead.labels || []).map((l) => `<span class="text-[11px] bg-emerald-50 text-emerald-600 border border-emerald-200 rounded px-1.5 py-0.5">${esc(l)}</span>`).join(" ")}</td>
      <td class="px-3 py-3 text-gray-500 truncate max-w-[220px]">${esc(lead.last_message_preview || "—")}</td>
      <td class="px-3 py-3 text-gray-400 whitespace-nowrap">${esc(lead.last_message_time || "")}</td>
      <td class="px-3 py-3 text-right text-gray-400">${lead.message_count || 0}</td>`;
    body.appendChild(tr);
  });
}
$("search").addEventListener("input", renderLeads);

/* ---------------- Lead detail (right pane) ---------------- */
function openLead(lead) {
  selectedLeadId = lead.id;
  $("detail-panel").classList.remove("hidden");
  $("detail-backdrop").classList.remove("hidden");
  $("detail-name").textContent = lead.name || "";
  $("detail-phone").textContent = lead.phone || "";
  $("detail-avatar").textContent = (lead.name || "?").slice(0, 2).toUpperCase();
  $("detail-labels").innerHTML = (lead.labels || []).map((l) =>
    `<span class="text-[11px] bg-emerald-50 text-emerald-600 border border-emerald-200 rounded px-1.5 py-0.5">${esc(l)}</span>`).join("");

  const fields = $("detail-fields");
  fields.innerHTML = "";
  const rows = [
    ["Name", lead.name], ["Phone", lead.phone], ["Labels", (lead.labels || []).join(", ")],
    ["Last active", lead.last_message_time], ["Source", lead.source || "whatsapp"],
  ];
  rows.forEach(([k, v]) => {
    if (v) {
      fields.innerHTML += `<div class="flex justify-between gap-2"><span class="text-gray-400">${esc(k)}</span><span class="text-right font-medium truncate">${esc(v)}</span></div>`;
    }
  });

  // messages
  const msgBox = $("detail-messages");
  msgBox.innerHTML = '<p class="text-gray-400 text-xs">Loading…</p>';
  let count = 0;
  db.collection("leads").doc(lead.id).collection("messages")
    .orderBy("time").onSnapshot((snap) => {
      count = snap.size;
      $("detail-msg-count").textContent = `${count} messages`;
      msgBox.innerHTML = "";
      snap.forEach((d) => {
        const m = d.data();
        const mine = m.direction === "out";
        msgBox.innerHTML += `
          <div class="flex ${mine ? "justify-end" : "justify-start"}">
            <div class="max-w-[85%] rounded-xl px-3 py-2 text-sm ${mine ? "msg-out" : "msg-in"}">
              <div class="text-[10px] text-gray-400 mb-0.5">${mine ? "You" : esc(m.sender || "")} · ${esc(m.time || "")}</div>
              <div class="whitespace-pre-wrap break-words">${esc(m.text || "")}</div>
            </div>
          </div>`;
      });
    });

  // comments
  const cBox = $("detail-comments");
  cBox.innerHTML = '<p class="text-gray-400 text-xs">No comments.</p>';
  db.collection("leads").doc(lead.id).collection("comments")
    .orderBy("created_at", "asc").onSnapshot((snap) => {
      cBox.innerHTML = "";
      if (snap.empty) cBox.innerHTML = '<p class="text-gray-400 text-xs">No comments.</p>';
      snap.forEach((d) => {
        const c = d.data();
        cBox.innerHTML += `
          <div class="bg-gray-50 border border-gray-100 rounded-lg px-3 py-2">
            <div class="text-[10px] text-gray-400">${esc(c.author || "You")} · ${c.created_at ? new Date(c.created_at.toMillis()).toLocaleString() : ""}</div>
            <div class="text-sm mt-0.5 whitespace-pre-wrap">${esc(c.text || "")}</div>
          </div>`;
      });
      cBox.scrollTop = cBox.scrollHeight;
    });

  // tasks
  renderTasks(lead.id);
}
function closeLead() {
  selectedLeadId = null;
  $("detail-panel").classList.add("hidden");
  $("detail-backdrop").classList.add("hidden");
}
$("detail-close").addEventListener("click", closeLead);
$("detail-backdrop").addEventListener("click", closeLead);

function renderTasks(leadId) {
  const tBox = $("detail-tasks");
  tBox.innerHTML = '<p class="text-gray-400 text-xs">No tasks.</p>';
  db.collection("leads").doc(leadId).collection("tasks")
    .orderBy("created_at", "asc").onSnapshot((snap) => {
      tBox.innerHTML = "";
      if (snap.empty) tBox.innerHTML = '<p class="text-gray-400 text-xs">No tasks.</p>';
      snap.forEach((d) => {
        const t = d.data();
        tBox.innerHTML += `
          <div class="flex items-start gap-2 border border-gray-100 rounded-lg px-3 py-2">
            <button data-toggle-task="${d.id}" data-done="${t.done ? 1 : 0}" class="mt-0.5 text-lg leading-none ${t.done ? "text-emerald-500" : "text-gray-300"}">${t.done ? "✅" : "○"}</button>
            <div class="flex-1 min-w-0">
              <p class="text-sm ${t.done ? "line-through text-gray-400" : ""}">${esc(t.title || "")}</p>
              ${t.due ? `<p class="text-[10px] text-gray-400">Due ${esc(t.due)}</p>` : ""}
            </div>
          </div>`;
      });
      tBox.querySelectorAll("[data-toggle-task]").forEach((b) => {
        b.onclick = () => db.collection("leads").doc(leadId).collection("tasks").doc(b.dataset.toggleTask).update({ done: b.dataset.done !== "1" });
      });
    });
}

/* ---------------- add comment / task ---------------- */
$("comment-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = $("comment-input").value.trim();
  if (!text || !selectedLeadId) return;
  db.collection("leads").doc(selectedLeadId).collection("comments").add({
    text, author: auth.currentUser?.displayName || auth.currentUser?.email || "You",
    created_at: firebase.firestore.FieldValue.serverTimestamp(),
  });
  $("comment-input").value = "";
});

$("task-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const title = $("task-input").value.trim();
  if (!title || !selectedLeadId) return;
  db.collection("leads").doc(selectedLeadId).collection("tasks").add({
    title, done: false,
    created_at: firebase.firestore.FieldValue.serverTimestamp(),
  });
  $("task-input").value = "";
});

/* ---------------- helpers ---------------- */
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

$("refresh-btn").addEventListener("click", () => {
  db.collection("leads").get().then(() => {});
});
