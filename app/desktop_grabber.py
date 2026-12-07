"""Browser grabber window for Windows (pywebview + Edge WebView2).

Runs as its own process: MeyDownloader.exe --grab <url> <out.json>
It shares the login session with the Log in window, so pages you are logged in
to stay logged in here. A floating bar shows how many videos were found; click
"Done" (or just close the window) to send them back to the app.
"""
import json
import os
import time

import desktop_login
import grabber_common as gc

BAR_JS = r"""
(function(n){
  var id = "__meydl_bar";
  var b = document.getElementById(id);
  if (!b) {
    b = document.createElement("div"); b.id = id;
    b.style.cssText = "position:fixed;z-index:2147483647;right:12px;bottom:12px;" +
      "background:#7C3AED;color:#fff;font:600 14px Segoe UI,Arial,sans-serif;" +
      "padding:10px 14px;border-radius:10px;box-shadow:0 4px 16px rgba(0,0,0,.4);cursor:pointer";
    b.onclick = function(){ if (window.pywebview) window.pywebview.api.done(); };
    (document.body || document.documentElement).appendChild(b);
  }
  b.textContent = n ? ("MeyDownloader: " + n + " video(s) found  —  click when done")
                    : "MeyDownloader: play the video to detect it…";
})(%d)
"""


def run(url, out_path):
    import webview

    state = gc.new_state()

    class Api:
        def done(self):
            window.destroy()

    window = webview.create_window("MeyDownloader – Browser grabber", url or "https://www.google.com",
                                   js_api=Api(), width=1100, height=780)

    def poll(win):
        while True:
            time.sleep(1.5)
            try:
                gc.merge(state, win.evaluate_js(gc.COLLECT_JS))
                win.evaluate_js(BAR_JS % gc.count(state))
            except Exception:
                return              # window closed

    gui = "edgechromium" if os.name == "nt" else None
    webview.start(poll, window, gui=gui, private_mode=False,
                  storage_path=desktop_login.storage_dir())

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"found": gc.ranked(state), "frames": state["frames"], "ua": state["ua"]}, f)


def launch_command(url, out_path):
    import sys
    if getattr(sys, "frozen", False):
        return [sys.executable, "--grab", url or "", out_path]
    main = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
    return [sys.executable, main, "--grab", url or "", out_path]
