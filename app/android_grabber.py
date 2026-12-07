"""Browser grabber for Android: a WebView on top of the app.

Toolbar row 1: address box + Paste + Go
Toolbar row 2: Back, Close, Use videos (N)
Every 1.2 s it runs the collector script and updates the count.

Normal mode uses the same cookies as the in-app Log in.
Private mode: cookies are switched off while the grabber is open (nothing is
sent or stored), the cache is not used, and history/cache/web storage are
wiped when it closes.
"""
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


class _Editor(PythonJavaClass):
    """Pressing Enter/Go on the keyboard in the address box."""
    __javainterfaces__ = ["android/widget/TextView$OnEditorActionListener"]
    __javacontext__ = "app"

    def __init__(self, cb):
        super().__init__()
        self.cb = cb

    @java_method("(Landroid/widget/TextView;ILandroid/view/KeyEvent;)Z")
    def onEditorAction(self, view, action_id, event):
        self.cb()
        return True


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
def open_grabber(url, on_done, private=False):
    """on_done(result_dict or None) is called when the user taps Use/Close."""
    act = autoclass("org.kivy.android.PythonActivity").mActivity
    Context = autoclass("android.content.Context")
    WebView = autoclass("android.webkit.WebView")
    WebViewClient = autoclass("android.webkit.WebViewClient")
    WebChromeClient = autoclass("android.webkit.WebChromeClient")
    WebSettings = autoclass("android.webkit.WebSettings")
    WebStorage = autoclass("android.webkit.WebStorage")
    LinearLayout = autoclass("android.widget.LinearLayout")
    Button = autoclass("android.widget.Button")
    EditText = autoclass("android.widget.EditText")
    EditorInfo = autoclass("android.view.inputmethod.EditorInfo")
    LP = autoclass("android.view.ViewGroup$LayoutParams")
    LLP = autoclass("android.widget.LinearLayout$LayoutParams")
    Color = autoclass("android.graphics.Color")
    cm = autoclass("android.webkit.CookieManager").getInstance()

    state = gc.new_state()
    layout = LinearLayout(act)
    layout.setOrientation(LinearLayout.VERTICAL)
    layout.setBackgroundColor(Color.parseColor("#110C1E"))

    # ---- row 1: address bar
    row1 = LinearLayout(act)
    address = EditText(act)
    address.setSingleLine(True)
    address.setHint("Paste a link or search" + ("  (Private)" if private else ""))
    address.setText(url or "")
    address.setTextColor(Color.WHITE)
    address.setHintTextColor(Color.parseColor("#9A93B0"))
    address.setImeOptions(EditorInfo.IME_ACTION_GO)
    paste, go = Button(act), Button(act)
    paste.setText("Paste")
    go.setText("Go")
    row1.addView(address, LLP(0, LP.WRAP_CONTENT, 3.0))
    row1.addView(paste, LLP(0, LP.WRAP_CONTENT, 1.0))
    row1.addView(go, LLP(0, LP.WRAP_CONTENT, 0.8))

    # ---- row 2: actions
    row2 = LinearLayout(act)
    back, close, use = Button(act), Button(act), Button(act)
    back.setText("Back")
    close.setText("Close" + (" (Private)" if private else ""))
    use.setText("Play the video…")
    row2.addView(back, LLP(0, LP.WRAP_CONTENT, 1.0))
    row2.addView(close, LLP(0, LP.WRAP_CONTENT, 1.4))
    row2.addView(use, LLP(0, LP.WRAP_CONTENT, 2.2))

    # ---- web view
    web = WebView(act)
    s = web.getSettings()
    s.setJavaScriptEnabled(True)
    s.setDomStorageEnabled(True)
    s.setMediaPlaybackRequiresUserGesture(False)
    web.setWebViewClient(WebViewClient())
    web.setWebChromeClient(WebChromeClient())
    if private:
        cm.setAcceptCookie(False)          # no cookies sent or stored
        s.setCacheMode(WebSettings.LOAD_NO_CACHE)
    else:
        cm.setAcceptCookie(True)
        cm.setAcceptThirdPartyCookies(web, True)

    layout.addView(row1, LLP(LP.MATCH_PARENT, LP.WRAP_CONTENT))
    layout.addView(row2, LLP(LP.MATCH_PARENT, LP.WRAP_CONTENT))
    layout.addView(web, LLP(LP.MATCH_PARENT, 0, 1.0))

    def on_value(raw):
        gc.merge(state, raw)
        n = gc.count(state)
        use.setText(f"Use videos ({n})" if n else "Play the video…")
        if state.get("page") and not address.hasFocus():
            address.setText(state["page"])

    value_cb = _Value(on_value)

    @run_on_ui_thread
    def poll_once():
        if _state["open"]:
            web.evaluateJavascript(gc.COLLECT_JS, value_cb)

    def poll_loop():
        while _state["open"]:
            poll_once()
            time.sleep(1.2)

    def hide_keyboard():
        try:
            imm = act.getSystemService(Context.INPUT_METHOD_SERVICE)
            imm.hideSoftInputFromWindow(address.getWindowToken(), 0)
            address.clearFocus()
        except Exception:
            pass

    def navigate():
        web.loadUrl(gc.normalize_url(address.getText().toString()))
        hide_keyboard()

    def do_paste():
        try:
            clip = act.getSystemService(Context.CLIPBOARD_SERVICE).getPrimaryClip()
            if clip is not None and clip.getItemCount() > 0:
                text = clip.getItemAt(0).coerceToText(act).toString().strip()
                if text:
                    address.setText(text)
                    navigate()
        except Exception:
            pass

    def finish(send):
        _state["open"] = False
        hide_keyboard()
        layout.setVisibility(8)
        parent = layout.getParent()
        if parent is not None:
            parent.removeView(layout)
        web.stopLoading()
        if private:
            web.clearHistory()
            web.clearCache(True)
            web.clearFormData()
            WebStorage.getInstance().deleteAllData()
            cm.setAcceptCookie(True)       # restore for normal use / Log in
        web.destroy()
        result = {"found": gc.ranked(state), "frames": state["frames"],
                  "ua": state["ua"], "private": private} if send else None
        _keep.clear()
        on_done(result)

    def go_back():
        if web.canGoBack():
            web.goBack()

    listeners = {
        paste: _Click(do_paste), go: _Click(navigate), back: _Click(go_back),
        close: _Click(lambda: finish(False)), use: _Click(lambda: finish(True)),
    }
    for button, listener in listeners.items():
        button.setOnClickListener(listener)
    editor_cb = _Editor(navigate)
    address.setOnEditorActionListener(editor_cb)
    _keep.extend([layout, web, value_cb, editor_cb, *listeners.values()])

    act.addContentView(layout, LP(LP.MATCH_PARENT, LP.MATCH_PARENT))
    web.loadUrl(gc.normalize_url(url))
    _state["open"] = True
    threading.Thread(target=poll_loop, daemon=True).start()
