"""Browser grabber window for Windows (pywebview + Edge WebView2).

Runs as its own process:
    MeyDownloader.exe --grab <url> <out.json> [private]
Normal mode shares the login session with the Log in window. Private mode
starts with no cookies and saves nothing (pywebview private_mode).
A bar at the top has an address box (paste a link + Go); a button at the
bottom shows how many videos were found - click it (or close the window)
to send them back to the app.
"""
import json
import os
import time

import desktop_login
import grabber_common as gc

UI_JS = r"""
(function(n, priv){
  var root = document.body || document.documentElement;
  if (!root) return;
  var font = "font:600 13px Segoe UI,Arial,sans-serif;";
  // ---- top address bar
  var top = document.getElementById("__meydl_top");
  if (!top) {
    top = document.createElement("div"); top.id = "__meydl_top";
    top.style.cssText = "position:fixed;z-index:2147483647;left:0;right:0;top:0;height:40px;" +
      "display:flex;gap:6px;align-items:center;padding:4px 8px;box-sizing:border-box;" +
      "background:#1b1430;border-bottom:2px solid #7C3AED;" + font;
    var tag = document.createElement("span"); tag.id = "__meydl_tag";
    tag.style.cssText = "color:#fff;padding:4px 8px;border-radius:6px;white-space:nowrap;" + font;
    var box = document.createElement("input"); box.id = "__meydl_url";
    box.placeholder = "Paste a link or type a search, then press Enter";
    box.style.cssText = "flex:1;height:28px;border-radius:6px;border:0;padding:0 8px;" +
      "background:#fff;color:#111;" + font;
    function go(){ window.pywebview && window.pywebview.api.go(box.value); }
    box.onkeydown = function(e){ if (e.key === "Enter") go(); e.stopPropagation(); };
    box.onkeyup = box.onkeypress = function(e){ e.stopPropagation(); };
    function btn(text, color, fn){
      var b = document.createElement("button"); b.textContent = text;
      b.style.cssText = "height:28px;border:0;border-radius:6px;padding:0 12px;cursor:pointer;" +
        "color:#fff;background:" + color + ";" + font;
      b.onclick = fn; return b;
    }
    var paste = btn("Paste", "#3b3355", function(){
      window.pywebview && window.pywebview.api.paste().then(function(t){ if (t) { box.value = t; go(); } });
    });
    top.appendChild(tag); top.appendChild(box); top.appendChild(paste);
    top.appendChild(btn("Go", "#7C3AED", go));
    top.appendChild(btn("Back", "#3b3355", function(){ history.back(); }));
    root.appendChild(top);
  }
  var tg = document.getElementById("__meydl_tag");
  tg.textContent = priv ? "Private" : "Normal";
  tg.style.background = priv ? "#444" : "#1f7a5c";
  var u = document.getElementById("__meydl_url");
  if (document.activeElement !== u) u.value = location.href;
  // ---- bottom "found" button
  var b = document.getElementById("__meydl_bar");
  if (!b) {
    b = document.createElement("div"); b.id = "__meydl_bar";
    b.style.cssText = "position:fixed;z-index:2147483647;right:12px;bottom:12px;" +
      "background:#7C3AED;color:#fff;padding:10px 14px;border-radius:10px;" +
      "box-shadow:0 4px 16px rgba(0,0,0,.4);cursor:pointer;" + font;
    b.onclick = function(){ window.pywebview && window.pywebview.api.done(); };
    root.appendChild(b);
  }
  b.textContent = n ? ("MeyDownloader: " + n + " video(s) found  —  click when done")
                    : "MeyDownloader: play the video to detect it…";
})(%d, %s)
"""


def _clipboard_text():
    """Read text from the Windows clipboard (works from any thread)."""
    if os.name != "nt":
        return ""
    import ctypes
    from ctypes import wintypes
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    u32.GetClipboardData.restype = wintypes.HANDLE
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalLock.restype = wintypes.LPVOID
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    if not u32.OpenClipboard(None):
        return ""
    try:
        h = u32.GetClipboardData(13)          # CF_UNICODETEXT
        if not h:
            return ""
        p = k32.GlobalLock(h)
        try:
            return ctypes.wstring_at(p).strip() if p else ""
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()


def run(url, out_path, private=False):
    import webview

    state = gc.new_state()

    class Api:
        def done(self):
            window.destroy()

        def go(self, text):
            window.load_url(gc.normalize_url(text))

        def paste(self):
            return _clipboard_text()

    title = "MeyDownloader – Browser grabber" + ("  (Private)" if private else "")
    window = webview.create_window(title, gc.normalize_url(url), js_api=Api(),
                                   width=1100, height=800)

    def poll(win):
        while True:
            time.sleep(1.2)
            try:
                gc.merge(state, win.evaluate_js(gc.COLLECT_JS))
                win.evaluate_js(UI_JS % (gc.count(state), "true" if private else "false"))
            except Exception:
                return              # window closed

    gui = "edgechromium" if os.name == "nt" else None
    if private:
        webview.start(poll, window, gui=gui, private_mode=True)
    else:
        webview.start(poll, window, gui=gui, private_mode=False,
                      storage_path=desktop_login.storage_dir())

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"found": gc.ranked(state), "frames": state["frames"], "ua": state["ua"],
                   "private": private}, f)


def launch_command(url, out_path, private=False):
    import sys
    extra = ["private"] if private else []
    if getattr(sys, "frozen", False):
        return [sys.executable, "--grab", url or "", out_path] + extra
    main = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
    return [sys.executable, main, "--grab", url or "", out_path] + extra
