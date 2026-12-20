"""Full chat-list scanner: walk the entire WhatsApp chat list via UIA ScrollPattern.

Returns every chat row (name/time/preview/labels) plus the subset matching a label.
"""
import time

import uiautomation as auto

import wa_reader as w


def find_chat_scroller(root):
    """Find the chat-list GroupControl that supports vertical scrolling."""
    hits = []
    visited = [0]

    def rec(n, d):
        if visited[0] > 4000:
            return
        visited[0] += 1
        ct = w.safe_attr(n, "ControlTypeName")
        l, t, r, b = w.rect_of(n)
        if (l < 640 and r > 500 and (r - l) > 400 and (b - t) > 200
                and ct in ("GroupControl", "PaneControl", "ListControl")):
            try:
                pat = n.GetPattern(auto.PatternId.ScrollPattern)
            except Exception:
                pat = None
            if pat is not None:
                try:
                    if pat.VerticallyScrollable:
                        hits.append((n, pat))
                        return
                except Exception:
                    pass
        if d < 45:
            for c in w.safe_children(n):
                rec(c, d + 1)

    rec(root, 0)
    return hits[0] if hits else (None, None)


def merge_rows(store, rows):
    new = 0
    for c in rows:
        name = (c.get("name") or "").strip()
        if not name:
            continue
        prev = store.get(name)
        labels = set(c.get("labels") or [])
        if prev is not None:
            labels |= set(prev.get("labels") or [])
            if c.get("time"):
                prev["time"] = c["time"]
            if c.get("preview"):
                prev["preview"] = c["preview"]
            prev["labels"] = sorted(labels)
        else:
            store[name] = {
                "name": name,
                "time": c.get("time", ""),
                "preview": c.get("preview", ""),
                "labels": sorted(labels),
            }
            new += 1
    return new


def scan(window, label=None, on_progress=None):
    """Scan the whole chat list. Returns list of chat dicts (optionally label-filtered)."""
    root = w.root_webarea(window)
    scroller, pat = find_chat_scroller(root)
    if scroller is None:
        # no scroll pattern → just read what's visible
        return w.read_chat_list(window, label_filter=label)

    vsize = max(0.3, float(pat.VerticalViewSize))
    step = max(0.25, min(2.0, vsize * 0.6))

    store = {}
    pct = 0.0
    stalls = 0
    page = 0
    while pct <= 100.0:
        page += 1
        try:
            pat.SetScrollPercent(-1, pct, 0.5)
        except Exception:
            try:
                root = w.root_webarea(window)
                scroller, pat = find_chat_scroller(root)
                if pat is not None:
                    pat.SetScrollPercent(-1, pct, 0.5)
            except Exception:
                pass
        rows = w.read_chat_list(window, label_filter=None)
        added = merge_rows(store, rows)
        if on_progress:
            on_progress(page, len(rows), added, len(store))
        stalls = 0 if added else stalls + 1
        if (pct >= 100.0 or pat.VerticalScrollPercent >= 99.0) and stalls >= 3:
            break
        if stalls >= 12:
            break
        pct += step

    out = list(store.values())
    if label:
        out = [c for c in out if label in (c.get("labels") or [])]
    return out
