"""Agnes AI: script, still frames and real moving clips, with the user's own free key.
The paid model is used only for a video whose owner chose fast filming; otherwise, if the free offer ends, requests are refused and the app says so."""
import base64, json, logging, os, urllib.parse
from common import Friendly, load_json
import i18n, net
from net import Http, fetch

BASE = os.environ.get("SVM_AGNES_URL", "https://apihub.agnes-ai.com")
CHAT, IMAGE, VIDEO = "agnes-3.0-flash", "agnes-image-2.5-flash", "agnes-video-2.5-flash"
PAID, PRICE = "agnes-video-2.5", .025   # dollars per second, https://wiki.agnes-ai.com/en/docs/pricing
RATIO = {"tall": "9:16", "square": "1:1", "wide": "16:9"}

class Refused(Exception):
    """The service will not make this particular scene; different words may work."""

def key(): return (load_json(i18n.settings_path(), {}) or {}).get("agnes") or os.environ.get("SVM_AGNES_KEY")

def call(path, body=None, k=None, timeout=180):
    h = {"Authorization": "Bearer " + (k or key() or "")}
    if body is not None: h["Content-Type"] = "application/json"
    raw, _ = fetch(BASE + path, None if body is None else json.dumps(body).encode(), h, timeout)
    return json.loads(raw)

def sort_out(e):
    """Turns a refusal into the right kind of error. Returns seconds to wait if trying again makes sense."""
    b = e.body.lower()
    if e.code == 401: raise Friendly("e_key")
    if e.code == 402 or any(w in b for w in ("insufficient", "quota is not enough", "balance", "arrears", "billing")): raise Friendly("e_credit")
    if any(w in b for w in ("content_policy", "content_filter", "sensitive", "moderation", "inappropriate", "safety")): raise Refused(e.body[:200])
    if e.code in (0, 408, 409, 425, 429) or e.code >= 500: return min(e.retry or (65 if e.code == 429 else 20), 120)
    if e.code == 403: raise Friendly("e_key")
    raise Refused(e.body[:200])

def patient(fn, wait, minutes=6):
    """Repeats a call while the service is merely busy."""
    left = minutes * 60; offline = 0
    while True:
        try: return fn()
        except Http as e:
            s = sort_out(e); logging.warning("agnes busy: %s", e)
            offline = offline + 1 if e.code == 0 else 0
            if offline > 4: raise Friendly("e_net")
            if left <= 0: raise Friendly("e_full")
            left -= s; wait.sleep(s)

def test(k):
    try: call("/v1/chat/completions", {"model": CHAT, "messages": [{"role": "user", "content": "Say OK"}], "max_tokens": 5}, k, 60)
    except Http as e:
        logging.warning("agnes key test: %s", e)
        if e.code == 0 or e.code >= 500: raise Friendly("e_offline")
        if e.code == 429: return
        if e.code == 402: raise Friendly("e_credit")
        raise Friendly("e_keybad")
    except ValueError: raise Friendly("e_offline")

def chat(messages, wait):
    r = patient(lambda: call("/v1/chat/completions", {"model": CHAT, "messages": messages, "max_tokens": 6000, "temperature": .8}), wait, 3)
    return r["choices"][0]["message"]["content"]

def image(prompt, ratio, wait, refs=()):
    """Returns (picture bytes, web address). The address lets the video service use the picture as a first frame."""
    body = {"model": IMAGE, "prompt": prompt[:3500], "size": "1K", "ratio": ratio, "extra_body": {"response_format": "url"}}
    if refs: body["extra_body"]["image"] = list(refs)
    wait("agnes_image")
    try: d = patient(lambda: call("/v1/images/generations", body), wait)["data"][0]
    finally: wait.mark("agnes_image", float(os.environ.get("SVM_GAP_IMAGE", "6.5")))   # free accounts: 10 pictures a minute
    if d.get("url"): return patient(lambda: fetch(d["url"], timeout=120)[0], wait), d["url"]
    return base64.b64decode(d["b64_json"]), None

def film(prompt, seconds, ratio, first_frame=None, model=VIDEO):
    """Orders one clip; returns its id. One call, no waiting: the caller keeps the pace."""
    body = {"model": model, "prompt": prompt[:3500], "mode": "keyframe" if first_frame else "text", "seconds": str(seconds), "size": "720P"}
    body.update({"first_frame": first_frame} if first_frame else {"aspect_ratio": ratio})   # a clip made from a picture takes the picture's shape
    r = call("/v1/videos", body); r = r.get("data") if isinstance(r.get("data"), dict) else r
    return r.get("video_id") or r.get("task_id") or r["id"]

def clip(vid, model=VIDEO):
    """(status, address): status is waiting, ready or failed."""
    r = call(f"/agnesapi?video_id={urllib.parse.quote(vid, safe='')}&model_name={model}", timeout=60)
    r = r.get("data") if isinstance(r.get("data"), dict) else r
    st = str(r.get("status", "")).lower(); meta = r.get("metadata") if isinstance(r.get("metadata"), dict) else {}
    url = r.get("url") or r.get("video_url") or meta.get("url")
    if st in ("completed", "succeeded", "success") and url: return "ready", url
    if st in ("failed", "error", "cancelled", "expired"): logging.warning("clip failed: %s", json.dumps(r)[:500]); return "failed", str(r.get("error"))
    return "waiting", None
