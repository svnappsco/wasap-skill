"""MS-WCRM — OS-level WhatsApp Web reader (Windows UI Automation, no DOM/CDP).

Reads the WhatsApp Business tab in Chrome via the accessibility tree:
  - chat list (name, time, preview, labels) and filters by label (e.g. "SVN APPS")
  - the open chat's messages (sender, direction, time, text)

Direction rule: outgoing bubbles are GroupControls named "You:"; incoming are
named "<Contact>:".
"""
import re
import time
import ctypes
import uiautomation as auto
import pyautogui

auto.SetGlobalSearchTimeout(2)
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.05

TIME_RE = re.compile(r"(\d{1,2}:\d{2}(?:\s?(?:am|pm))?)", re.I)
NAME_TIME_RE = re.compile(r"^(?P<name>.+?)\s+(?P<time>\d{1,2}:\d{2}(?:\s?(?:am|pm))?)$", re.I)
PANEL_X = 640  # x > this is the message pane (right of the chat list)


# ---------------------------------------------------------------- helpers
def _process_name(pid):
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not h:
            return "?"
        buf = ctypes.create_unicode_buffer(1024)
        size = ctypes.c_ulong(1024)
        ok = ctypes.windll.kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        ctypes.windll.kernel32.CloseHandle(h)
        return buf.value.split("\\")[-1] if ok else "?"
    except Exception:
        return "?"


def safe_attr(node, attr, default=None):
    try:
        return getattr(node, attr)
    except Exception:
        return default


def safe_children(node, retries=2):
    for _ in range(retries):
        try:
            return node.GetChildren()
        except Exception:
            time.sleep(0.05)
    return []


def rect_of(node):
    r = safe_attr(node, "BoundingRectangle")
    if not r:
        return (0, 0, 0, 0)
    return (int(r.left), int(r.top), int(r.right), int(r.bottom))


# ---------------------------------------------------------------- windows
def chrome_windows():
    out = []
    for w in auto.GetRootControl().GetChildren():
        if safe_attr(w, "ClassName") != "Chrome_WidgetWin_1":
            continue
        if _process_name(safe_attr(w, "ProcessId", 0)).lower() != "chrome.exe":
            continue
        out.append(w)
    return out


def whatsapp_window():
    """Return the Chrome window that has the WhatsApp Web tab."""
    for w in chrome_windows():
        for t in find_tabs(w):
            if _is_wa_tab_name(safe_attr(t, "Name", "") or ""):
                return w
    for w in chrome_windows():
        if _is_wa_tab_name(safe_attr(w, "Name", "") or ""):
            return w
    return None


def find_tabs(window):
    visited = [0]
    tabs = []

    def rec(n, d):
        if visited[0] > 20000:
            return
        visited[0] += 1
        if safe_attr(n, "ControlTypeName") == "TabItemControl":
            tabs.append(n)
            return
        if d < 40:
            for c in safe_children(n):
                rec(c, d + 1)

    rec(window, 0)
    return tabs


def root_webarea(window):
    docs = []

    def rec(n, d):
        if d > 14:
            return
        if safe_attr(n, "ControlTypeName") == "DocumentControl":
            docs.append(n)
            return
        for c in safe_children(n):
            rec(c, d + 1)

    rec(window, 0)
    # Active tab = RootWebArea with a non-empty name and a real (on-screen) rect.
    for d in docs:
        if safe_attr(d, "AutomationId") == "RootWebArea":
            nm = safe_attr(d, "Name", "") or ""
            l, t, r, b = rect_of(d)
            if nm and (r - l) > 50 and (b - t) > 50:
                return d
    # fallback: any named document
    for d in docs:
        if safe_attr(d, "Name", ""):
            return d
    return docs[-1] if docs else None


def _foreground(window):
    hwnd = safe_attr(window, "NativeWindowHandle")
    if not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.ShowWindow(hwnd, 5)  # SW_SHOW
        # Alt-key trick lets a background process call SetForegroundWindow.
        user32.keybd_event(0x12, 0, 0, 0)  # VK_MENU down
        user32.SetForegroundWindow(hwnd)
        user32.keybd_event(0x12, 0, 2, 0)  # VK_MENU up
        time.sleep(0.4)
    except Exception:
        pass


def is_foreground(window):
    hwnd = safe_attr(window, "NativeWindowHandle")
    if not hwnd:
        return False
    try:
        return ctypes.windll.user32.GetForegroundWindow() == hwnd
    except Exception:
        return False


def _click_center(rect):
    cx = (rect[0] + rect[2]) // 2
    cy = (rect[1] + rect[3]) // 2
    pyautogui.moveTo(cx, cy, duration=0.15)
    pyautogui.click(cx, cy)


def open_chat(window, chat):
    """Click a chat row (from read_chat_list) to open its conversation."""
    l, t, r, b = chat["rect"]
    _click_center((l, t, r, b))
    time.sleep(1.2)


def _activate_accessibility(window, wait=1.2):
    """Force Chrome to expose the full page accessibility tree (screen-reader kick)."""
    hwnd = safe_attr(window, "NativeWindowHandle")
    if not hwnd:
        return
    try:
        WM_GETOBJECT = 0x003D
        OBJID_CLIENT = 0xFFFFFFFC
        res = ctypes.c_ulong()
        ctypes.windll.user32.SendMessageTimeoutW(
            hwnd, WM_GETOBJECT, 0, OBJID_CLIENT, 2, 1000, ctypes.byref(res))
    except Exception:
        pass
    time.sleep(wait)


def _is_wa_tab_name(name):
    """True for the WhatsApp Web tab, not the CRM dashboard tab."""
    low = (name or "").lower()
    if "whatsapp crm" in low or "ms-wcrm" in low:
        return False
    return "whatsapp business" in low or "whatsapp web" in low or "whatsapp" in low


def _active_wa_doc(window):
    """Return the active RootWebArea if it is WhatsApp Web, else None."""
    root = root_webarea(window)
    if not root:
        return None
    nm = (safe_attr(root, "Name", "") or "").strip().lower()
    if not nm or "ms-wcrm" in nm or "whatsapp crm" in nm:
        return None
    if "whatsapp" in nm:
        return root
    return None


def ensure_whatsapp_tab(window):
    """Activate the WhatsApp Web tab (real mouse click), verify, retry."""
    if _active_wa_doc(window) is not None:
        _activate_accessibility(window)
        return True
    _foreground(window)
    for _ in range(4):
        target = None
        for t in find_tabs(window):
            if _is_wa_tab_name(safe_attr(t, "Name", "") or ""):
                target = t
                break
        if target is None:
            return False
        _click_center(rect_of(target))
        time.sleep(1.6)
        try:
            window.Refind()
        except Exception:
            pass
        if _active_wa_doc(window) is not None:
            _activate_accessibility(window)
            return True
    return False


# ---------------------------------------------------------------- chat list
def _all_textcontrols(node, cap=40000):
    visited = [0]
    out = []

    def rec(n, d):
        if visited[0] > cap:
            return
        visited[0] += 1
        ct = safe_attr(n, "ControlTypeName")
        if ct == "TextControl":
            out.append(n)
        if d < 45:
            for c in safe_children(n):
                rec(c, d + 1)

    rec(node, 0)
    return out


def read_chat_list(window, label_filter=None):
    """Return visible chats as dicts. label_filter: only chats having this label."""
    root = root_webarea(window)
    if not root:
        return []
    visited = [0]
    chats = []
    seen = set()

    def rec(n, d):
        if visited[0] > 30000:
            return
        visited[0] += 1
        if safe_attr(n, "ControlTypeName") == "DataItemControl":
            l, t, r, b = rect_of(n)
            if l < PANEL_X and r > 0 and (r - l) > 300 and (b - t) > 40:
                key = (l, t)
                if key not in seen:
                    seen.add(key)
                    chats.append(_parse_chat_row(n, (l, t, r, b), label_filter))
            return  # don't descend into a row
        if d < 45:
            for c in safe_children(n):
                rec(c, d + 1)

    rec(root, 0)
    out = [c for c in chats if c["name"] or c["preview"]]
    if label_filter:
        out = [c for c in out if c["has_label"]]
    return out


def _parse_chat_row(node, key, label_filter=None):
    """Read a chat row in one fresh pass: name, time, preview, labels."""
    l, t, r, b = key
    texts = []  # (name, left, top, width)

    def gather(n):
        if safe_attr(n, "ControlTypeName") == "TextControl":
            nm = safe_attr(n, "Name", "")
            if nm:
                rl, rt, rr, rb = rect_of(n)
                texts.append((nm.strip(), rl, rt, rr - rl))
        for c in safe_children(n):
            gather(c)

    gather(node)

    name = time_str = ""
    # name+time from a nested DataItemControl "Name <time>"
    def find_nametime(n):
        nonlocal name, time_str
        if safe_attr(n, "ControlTypeName") == "DataItemControl":
            m = NAME_TIME_RE.match(safe_attr(n, "Name", "") or "")
            if m:
                name = m.group("name").strip()
                time_str = m.group("time").strip()
        for c in safe_children(n):
            find_nametime(c)

    find_nametime(node)

    # strip an unread badge prefix like "1 unread message"
    if name:
        name = re.sub(r"^\d*\s*unread\s+messages?\s*", "", name, flags=re.I).strip()

    # sort texts top-to-bottom, left-to-right
    texts.sort(key=lambda x: (x[2], x[1]))
    # name = first, time = right-aligned one
    if not name and texts:
        name = texts[0][0]
    for nm, x, y, w in texts:
        if not time_str and TIME_RE.fullmatch(nm) and x > 500:
            time_str = nm
            break

    remaining = [x for x in texts if x[0] not in (name, time_str)]
    preview = ""
    labels = []
    if remaining:
        preview = remaining[0][0]
        labels = [x[0] for x in remaining[1:] if len(x[0]) <= 24]

    return {
        "name": name,
        "time": time_str,
        "preview": preview,
        "labels": labels,
        "has_label": (label_filter in labels) if label_filter else any(labels),
        "rect": key,
    }


# ---------------------------------------------------------------- messages
def read_messages(window, retries=6):
    """Read the currently open chat's messages, with retries against UIA flakiness."""
    last = []
    for attempt in range(retries):
        try:
            _activate_accessibility(window, wait=0.8)
            last = _read_messages_once(window)
        except Exception:
            last = []
        if last:
            return last
        time.sleep(0.6)
    return last


def _read_messages_once(window):
    """Read the open chat's messages. The sender bubble ('You:'/'Name:') is a leaf;
    its text and time are the *following siblings* under a common parent."""
    root = root_webarea(window)
    if not root:
        return []

    TEXT_LIKE = {"TextControl", "ButtonControl", "HyperlinkControl", "EditControl"}
    COMPOSER = {"Attach", "Emojis, GIFs, Stickers", "Voice message", "Add reaction"}
    messages = []
    cur = [None]
    visited = [0]

    def rec(n, d):
        if visited[0] > 60000:
            return
        visited[0] += 1
        ct = safe_attr(n, "ControlTypeName")
        nm = safe_attr(n, "Name", "") or ""
        l, t, r, b = rect_of(n)

        # prune subtrees that are entirely in the left panel (chat list)
        if 0 < r < 700 and l < 640:
            return

        # skip the message composer (input box + its toolbar buttons)
        if ct == "EditControl":
            return
        if ct == "ButtonControl" and nm.strip() in COMPOSER:
            return

        # a sender bubble starts a new message; finalize the previous one
        if ct == "GroupControl" and nm.rstrip().endswith(":") and l >= PANEL_X:
            if cur[0] is not None:
                messages.append(cur[0])
            sender = nm.rstrip(":").strip()
            cur[0] = {"sender": sender,
                      "direction": "out" if sender == "You" else "in",
                      "time": "", "parts": []}
            # don't return: text/time follow as siblings; keep descending too
            # (harmless if the bubble is a leaf)

        elif ct in TEXT_LIKE and nm and cur[0] is not None:
            c = cur[0]
            low = nm.strip().lower()
            if low in ("today", "yesterday") or "unread message" in low:
                return
            if TIME_RE.fullmatch(nm.strip()):
                c["time"] = c["time"] or TIME_RE.search(nm).group(1)
            elif nm.strip() == "\\n":
                c["parts"].append("\n")
            elif nm.strip() in ("Read", "Delivered"):
                pass
            else:
                m = TIME_RE.search(nm)
                if m and not c["time"]:
                    c["time"] = m.group(1)
                txt = TIME_RE.sub("", nm)
                txt = txt.replace("Read", "").replace("Delivered", "").strip()
                if txt:
                    c["parts"].append(txt)

        if d < 45:
            for c in safe_children(n):
                rec(c, d + 1)

    rec(root, 0)
    if cur[0] is not None:
        messages.append(cur[0])

    out = []
    for m in messages:
        text = "".join(m["parts"]).strip()
        text = re.sub(r"\n{2,}", "\n", text)
        if text or m["time"]:
            out.append({
                "sender": m["sender"],
                "direction": m["direction"],
                "time": m["time"],
                "text": text,
            })
    return out


if __name__ == "__main__":
    w = whatsapp_window()
    if not w:
        print("no whatsapp window")
        raise SystemExit(1)
    ensure_whatsapp_tab(w)
    chats = read_chat_list(w, label_filter="SVN APPS")
    print("=== SVN APPS chats (visible) ===")
    for c in chats:
        print(f"  {c['name']!r} | {c['time']} | labels={c['labels']} | preview={c['preview'][:40]!r}")
    print("\n=== messages in current chat ===")
    for m in read_messages(w):
        who = "YOU" if m["direction"] == "out" else m["sender"]
        print(f"  [{m['time']}] {who}: {m['text']!r}")
