"""Online services: script writing and picture making. Everything here is free to use.

Two ways to get pictures:
  * no key: Pollinations "Classic" (one picture per 45 s, small logo in the corner)
  * free Cloudflare key: FLUX.2 klein 4B on Workers AI (seconds per picture, no logo)
"""
import base64, io, json, logging, os, random, ssl, time, urllib.error, urllib.parse, urllib.request, uuid, datetime
from common import Friendly, data_dir, load_json, save_json

IMG = os.environ.get("SVM_IMG_URL", "https://image.pollinations.ai")
TXT = os.environ.get("SVM_TXT_URL", "https://text.pollinations.ai")
CF = os.environ.get("SVM_CF_URL", "https://api.cloudflare.com/client/v4")
GAP = float(os.environ.get("SVM_GAP", "46"))   # the free service asks for 45 s between requests
CF_IMG = "@cf/black-forest-labs/flux-2-klein-4b"
CF_TXT = ["@cf/qwen/qwen3-30b-a3b-fp8", "@cf/meta/llama-3.2-3b-instruct"]
CF_DAILY = 80   # 10,000 free units a day / ~104 per picture = 96; stop early so it can never cost anything

class Http(Exception):
    def __init__(s, code, body, retry=None):
        super().__init__(f"HTTP {code}: {body[:300]!r}"); s.code, s.body, s.retry = code, body, retry

def _ctx():
    c = ssl.create_default_context()
    if not os.environ.get("SSL_CERT_FILE"):
        try:
            import certifi; c.load_verify_locations(certifi.where())
        except Exception: pass
    return c

def fetch(url, data=None, headers=None, timeout=120):
    r = urllib.request.Request(url, data=data, headers={"User-Agent": "ShortVideoMaker/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(r, timeout=timeout, context=_ctx()) as f:
            return f.read(), f.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        ra = e.headers.get("Retry-After")
        try: ra = float(ra) if ra else None
        except ValueError: ra = None
        raise Http(e.code, e.read()[:2000].decode("utf-8", "replace"), ra)
    except (urllib.error.URLError, OSError) as e:
        raise Http(0, str(e))

# ---- key ----
def key():
    k = load_json(os.path.join(data_dir(), "settings.json"), {}) or {}
    return (k.get("account"), k.get("token")) if k.get("account") and k.get("token") else None

def test_key(account, token):
    """Makes one tiny real picture, so a pass means it will truly work."""
    try:
        cf_image("a red apple on a white table", 512, 512, 1, (account, token), count=False)
    except Http as e:
        logging.warning("key test: %s", e)
        if e.code == 0: raise Friendly("Could not reach the internet. Check the connection and try again.")
        if e.code == 429: return   # valid, just used up for today
        raise Friendly("That key did not work. Check that both boxes were copied completely, and that the token was made with the “Workers AI” template.")

# ---- text ----
def _free_text(messages, wait):
    last = None
    for n in range(4):
        wait("text")
        try:
            b, _ = fetch(TXT + "/openai", json.dumps({"messages": messages, "seed": random.randrange(10**6), "response_format": {"type": "json_object"}}).encode(), {"Content-Type": "application/json"}, 90)
            wait.mark("text")
            return json.loads(b)["choices"][0]["message"]["content"]
        except Http as e:
            last = e; wait.mark("text", e.retry); logging.warning("text: %s", e)
            if e.code == 402 and (e.retry or 0) > 600: break   # today's free allowance is used
            if e.code in (400, 401, 403, 404, 413): break
            if e.code == 0 and n >= 1: break
        except (ValueError, KeyError, IndexError, TypeError) as e:
            last = e; wait.mark("text"); logging.warning("text reply: %r", e)
    raise last

def _cf_text(messages, k):
    last = None
    for m in CF_TXT:
        try:
            b, _ = fetch(f"{CF}/accounts/{k[0]}/ai/run/{m}", json.dumps({"messages": messages, "max_tokens": 3000}).encode(),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + k[1]}, 90)
            r = json.loads(b)["result"]
            t = r.get("response") or r["choices"][0]["message"]["content"]
            if isinstance(t, dict): t = json.dumps(t)
            return t
        except (Http, ValueError, KeyError, IndexError, TypeError) as e:
            last = e; logging.warning("cf text %s: %s", m, e)
    raise last

def chat(messages, wait):
    k = key()
    if k:
        try: return _cf_text(messages, k)
        except Exception: pass
    return _free_text(messages, wait)

# ---- pictures ----
def _check(raw):
    from PIL import Image
    im = Image.open(io.BytesIO(raw)); im.load()
    if min(im.size) < 200: raise ValueError("picture too small")
    return im.convert("RGB")

def _count(add=0):
    p = os.path.join(data_dir(), "usage.json"); d = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    u = load_json(p, {}) or {}
    n = (u.get("n", 0) if u.get("day") == d else 0) + add
    if add: save_json(p, {"day": d, "n": n})
    return n

def cf_image(prompt, w, h, seed, k, count=True):
    if count and _count() >= CF_DAILY:
        raise Friendly("Today’s free pictures are used up. They come back at midnight UTC. Press “Try again” then: finished pictures are kept.")
    bd = uuid.uuid4().hex
    body = "".join(f'--{bd}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n' for n, v in
                   (("prompt", prompt), ("width", w), ("height", h), ("seed", seed))) + f"--{bd}--\r\n"
    b, ct = fetch(f"{CF}/accounts/{urllib.parse.quote(k[0])}/ai/run/{CF_IMG}", body.encode(),
                  {"Content-Type": "multipart/form-data; boundary=" + bd, "Authorization": "Bearer " + k[1]}, 120)
    if count: _count(1)
    if not ct.startswith("image/"):
        j = json.loads(b); b = base64.b64decode((j.get("result") or j)["image"])
    return _check(b)

def free_image(prompt, w, h, seed):
    s = (768 * 768 / (w * h)) ** .5
    w, h = int(w * s) // 8 * 8, int(h * s) // 8 * 8
    q = urllib.parse.quote(prompt[:900], safe="")
    b, _ = fetch(f"{IMG}/prompt/{q}?width={w}&height={h}&seed={seed}&safe=true", timeout=150)
    return _check(b)

def picture(prompt, fallback_prompt, w, h, seed, wait):
    k = key(); last = None; n = -1; waits = 0
    while n < 4:
        n += 1
        p = prompt if n < 2 else fallback_prompt   # a refused prompt gets a plainer one
        try:
            if k: return cf_image(p, w, h, seed + n, k)
            wait("image")
            im = free_image(p, w, h, seed + n); wait.mark("image")
            return im
        except Http as e:
            last = e; logging.warning("picture try %d: %s", n, e)
            if k and e.code in (401, 403):
                raise Friendly("The picture key no longer works. Open Settings to replace or remove it, then press “Try again”.")
            if k and e.code == 429 and ("neurons" in e.body.lower() or "4006" in e.body):
                raise Friendly("Today’s free pictures are used up. They come back at midnight UTC. Press “Try again” then: finished pictures are kept.")
            if k: wait.sleep(e.retry or 4 * (n + 1))
            else:
                wait.mark("image", e.retry)
                if e.code in (402, 429, 503) and e.retry and waits < 40: waits += 1; n -= 1   # just "not yet": the free queue is shared
        except (ValueError, OSError, KeyError, TypeError) as e:
            last = e; logging.warning("picture try %d: %r", n, e); wait.mark("image")
    if isinstance(last, Http) and last.code == 0:
        raise Friendly("The internet connection dropped, or the free picture service is unreachable. Check the connection and press “Try again”: finished pictures are kept.")
    raise Friendly("The free picture service is busy or not answering right now. Press “Try again” in a few minutes: finished pictures are kept.")
