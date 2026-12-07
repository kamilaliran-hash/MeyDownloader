"""Shared logic for the Browser grabber (Windows + Android).

The grabber opens any web page in a built-in browser. While the user plays the
video, a small script reads which media URLs the page has loaded (from the
browser's resource list and <video>/<audio> tags). Those URLs are then ranked
and handed to yt-dlp, which can download HLS (.m3u8), DASH (.mpd) and plain
video files. Copy-protected (DRM) streams cannot be downloaded.
"""
import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

COLLECT_JS = r"""
(function(){
  try { performance.setResourceTimingBufferSize(5000); } catch(e) {}
  var re = /\.(m3u8|mpd|mp4|m4v|webm|mov|mkv|flv|f4v|mp3|m4a|aac|ogg|opus)(\?|#|$)|mime=video|mime=audio|\/manifest|master\.json|playlist\.json|\/hls\/|\/dash\//i;
  var out = {media: [], frames: [], title: document.title || "", page: location.href,
             ua: navigator.userAgent};
  var seen = {};
  function add(u){
    if (!u || typeof u !== "string" || u.indexOf("http") !== 0 || seen[u]) return;
    seen[u] = 1; out.media.push(u);
  }
  try { performance.getEntriesByType("resource").forEach(function(e){ if (re.test(e.name)) add(e.name); }); } catch(e) {}
  try { document.querySelectorAll("video,audio,source").forEach(function(v){
          add(v.currentSrc || v.src); }); } catch(e) {}
  try { document.querySelectorAll("iframe").forEach(function(f){
          if (f.src && f.src.indexOf("http") === 0 && out.frames.indexOf(f.src) < 0) out.frames.push(f.src); }); } catch(e) {}
  return JSON.stringify(out);
})()
"""

_DROP_PARAMS = {"bytestart", "byteend", "range", "rn", "rbuf"}
_SEGMENT = re.compile(r"\.(ts|m4s|cmfv|cmfa)(\?|$)|/seg-\d|/segment|/chunk-|/frag", re.I)
_SKIP_HOSTS = ("googlevideo.com", "doubleclick", "googlesyndication", "googleads",
               "adservice", "imasdk", "moatads", "adnxs", "scorecardresearch")


def _normalize(url):
    """Drop byte-range params so partial-chunk URLs (e.g. Facebook CDN) give the full file."""
    p = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
         if k.lower() not in _DROP_PARAMS]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), ""))


def _kind(url):
    low = url.lower()
    if ".m3u8" in low or "/hls/" in low:
        return 0, "HLS stream"
    if ".mpd" in low or "/dash/" in low or "/manifest" in low:
        return 1, "DASH stream"
    if re.search(r"\.(mp4|m4v|webm|mov|mkv|flv|f4v)(\?|$)", low) or "mime=video" in low:
        return 2, "Video file"
    if re.search(r"\.(mp3|m4a|aac|ogg|opus)(\?|$)", low) or "mime=audio" in low:
        return 4, "Audio file"
    return 3, "Media"


def merge(state, raw_json):
    """Merge one collector result into state {items:{url:{...}}, frames:[], ua:''}."""
    try:
        data = json.loads(raw_json) if isinstance(raw_json, str) else (raw_json or {})
        if isinstance(data, str):                # Android returns a JSON-encoded string
            data = json.loads(data)
    except Exception:
        return state
    page, title = data.get("page", ""), data.get("title", "")
    state["ua"] = data.get("ua") or state.get("ua", "")
    state["page"] = page or state.get("page", "")
    for u in data.get("media", []):
        if any(h in u for h in _SKIP_HOSTS) or _SEGMENT.search(u):
            continue
        n = _normalize(u)
        if n not in state["items"]:
            state["items"][n] = {"url": n, "referer": page, "title": title}
    for f in data.get("frames", []):
        if f not in state["frames"] and not any(h in f for h in _SKIP_HOSTS):
            state["frames"].append(f)
    return state


def new_state():
    return {"items": {}, "frames": [], "ua": "", "page": ""}


def normalize_url(text):
    """What the user typed in the address bar -> a URL (or a Google search)."""
    t = (text or "").strip()
    if not t:
        return "https://www.google.com"
    if t.startswith(("http://", "https://")):
        return t
    if " " in t or "." not in t:
        from urllib.parse import quote_plus
        return "https://www.google.com/search?q=" + quote_plus(t)
    return "https://" + t


def ranked(state, limit=25):
    """[{url, referer, title, label}] best first."""
    out = []
    for it in state["items"].values():
        rank, kind = _kind(it["url"])
        host = urlsplit(it["url"]).netloc.replace("www.", "")
        name = urlsplit(it["url"]).path.rsplit("/", 1)[-1][:40]
        out.append(dict(it, rank=rank, label=f"{kind}  ·  {host}  ·  {name}"))
    out.sort(key=lambda x: x["rank"])
    return out[:limit]


def count(state):
    return len(state["items"])
