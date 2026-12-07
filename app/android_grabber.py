"""Browser grabber for Android: a WebView on top of the app with a toolbar
(Back, Close, Use videos (N)). Every 1.5 s it runs the collector script and
updates the count. Uses the same cookies as the in-app Log in."""
import threading
import time

from android.runnable import run_on_ui_thread
from jnius import PythonJavaClass, autoclass, java_method

import grabber_common as gc

_keep = []
_state = {"open": False}


class _Click(PythonJavaClass):
    __javainterfaces__ = ["android/view/View$OnClickListener"]
    __javacontext__ = "app"

    def __init__(self, cb):
        super().__init__()
        self.cb = cb

    @java_method("(Landroid/view/View;)V")
    def onClick(self, view):
        self.cb()


class _Value(PythonJavaClass):
    __javainterfaces__ = ["android/webkit/ValueCallback"]
    __javacontext__ = "app"

    def __init__(self, cb):
        super().__init__()
        self.cb = cb

    @java_method("(Ljava/lang/Object;)V")
    def onReceiveValue(self, value):
        try:
            self.cb(str(value) if value is not None else "")
        except Exception:
            pass


@run_on_ui_thread
def open_grabber(url, on_done):
    """on_done(result_dict or None) is called when the user taps Use/Close."""
    act = autoclass("org.kivy.android.PythonActivity").mActivity
    WebView = autoclass("android.webkit.WebView")
    WebViewClient = autoclass("android.webkit.WebViewClient")
    WebChromeClient = autoclass("android.webkit.WebChromeClient")
    LinearLayout = autoclass("android.widget.LinearLayout")
    Button = autoclass("android.widget.Button")
    LP = autoclass("android.view.ViewGroup$LayoutParams")
    LLP = autoclass("android.widget.LinearLayout$LayoutParams")
    Color = autoclass("android.graphics.Color")
    cm = autoclass("android.webkit.CookieManager").getInstance()

    state = gc.new_state()
    layout = LinearLayout(act)
    layout.setOrientation(LinearLayout.VERTICAL)
    layout.setBackgroundColor(Color.parseColor("#110C1E"))

    bar = LinearLayout(act)
    back, close, use = Button(act), Button(act), Button(act)
    back.setText("Back")
    close.setText("Close")
    use.setText("Play the video…")
    bar.addView(back, LLP(0, LP.WRAP_CONTENT, 1.0))
    bar.addView(close, LLP(0, LP.WRAP_CONTENT, 1.0))
    bar.addView(use, LLP(0, LP.WRAP_CONTENT, 2.2))

    web = WebView(act)
    s = web.getSettings()
    s.setJavaScriptEnabled(True)
    s.setDomStorageEnabled(True)
    s.setMediaPlaybackRequiresUserGesture(False)
    web.setWebViewClient(WebViewClient())
    web.setWebChromeClient(WebChromeClient())
    cm.setAcceptCookie(True)
    cm.setAcceptThirdPartyCookies(web, True)

    layout.addView(bar, LLP(LP.MATCH_PARENT, LP.WRAP_CONTENT))
    layout.addView(web, LLP(LP.MATCH_PARENT, 0, 1.0))

    def on_value(raw):
        gc.merge(state, raw)
        n = gc.count(state)
        use.setText(f"Use videos ({n})" if n else "Play the video…")

    value_cb = _Value(on_value)

    @run_on_ui_thread
    def poll_once():
        if _state["open"]:
            web.evaluateJavascript(gc.COLLECT_JS, value_cb)

    def poll_loop():
        while _state["open"]:
            poll_once()
            time.sleep(1.5)

    def finish(send):
        _state["open"] = False
        layout.setVisibility(8)
        parent = layout.getParent()
        if parent is not None:
            parent.removeView(layout)
        web.stopLoading()
        web.destroy()
        result = {"found": gc.ranked(state), "frames": state["frames"],
                  "ua": state["ua"]} if send else None
        _keep.clear()
        on_done(result)

    def go_back():
        if web.canGoBack():
            web.goBack()

    cb_back, cb_close, cb_use = _Click(go_back), _Click(lambda: finish(False)), _Click(lambda: finish(True))
    back.setOnClickListener(cb_back)
    close.setOnClickListener(cb_close)
    use.setOnClickListener(cb_use)
    _keep.extend([layout, web, value_cb, cb_back, cb_close, cb_use])

    act.addContentView(layout, LP(LP.MATCH_PARENT, LP.MATCH_PARENT))
    web.loadUrl(url or "https://www.google.com")
    _state["open"] = True
    threading.Thread(target=poll_loop, daemon=True).start()
