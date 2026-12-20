"""OS-level typing: find the WhatsApp message composer and send a reply.

Uses real mouse/keyboard input (no DOM/CDP). Newlines are sent as Shift+Enter,
and Enter sends the message.
"""
import time

import pyautogui

import wa_reader as w

pyautogui.PAUSE = 0.03


def _find_composer(root):
    """Locate the message input box (an EditControl in the message pane)."""
    best = None
    best_bottom = -1
    visited = [0]

    def rec(n, d):
        nonlocal best, best_bottom
        if visited[0] > 20000:
            return
        visited[0] += 1
        ct = w.safe_attr(n, "ControlTypeName")
        l, t, r, b = w.rect_of(n)
        # composer lives in the right pane, wide and near the bottom
        if ct == "EditControl" and l >= w.PANEL_X and (r - l) > 200 and b > best_bottom:
            best = n
            best_bottom = b
        if d < 45:
            for c in w.safe_children(n):
                rec(c, d + 1)

    rec(root, 0)
    return best


def type_text(text, paste_non_ascii=True):
    """Type text into whatever is focused. Falls back to clipboard for non-ASCII."""
    if text is None:
        return
    try:
        text.encode("ascii")
        ascii_only = True
    except UnicodeEncodeError:
        ascii_only = False

    if ascii_only:
        pyautogui.write(text, interval=0.01)
    elif paste_non_ascii:
        import pyperclip
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
    else:
        # last resort: type codepoint by codepoint
        for ch in text:
            pyautogui.write(ch, interval=0.01)


def send_reply(window, text, dry_run=False):
    """Focus the composer and send `text`. Returns True if sent, False if dry-run."""
    root = w.root_webarea(window)
    composer = _find_composer(root)
    if composer is None:
        raise RuntimeError("composer (EditControl) not found — is a chat open?")

    if dry_run:
        return False

    w._foreground(window)
    time.sleep(0.3)
    rect = w.rect_of(composer)
    w._click_center(rect)
    time.sleep(0.4)

    lines = text.split("\n")
    for i, line in enumerate(lines):
        type_text(line)
        if i < len(lines) - 1:
            pyautogui.hotkey("shift", "enter")
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.4)
    return True
