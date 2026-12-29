"""Short Video Maker: starts a small private page on this PC only and opens it in its own window."""
import http.server, json, logging, logging.handlers, os, re, secrets, shutil, subprocess, sys, threading, time, urllib.parse, urllib.request, webbrowser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import APP, HERE, WIN, Cancelled, Friendly, data_dir, load_json, save_json, videos_dir
LOG = os.path.join(data_dir(), "log.txt")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[logging.handlers.RotatingFileHandler(LOG, maxBytes=500_000, backupCount=1, encoding="utf-8")])
VERSION = "1.0.0"
TOKEN = secrets.token_urlsafe(18)
SETTINGS = os.path.join(data_dir(), "settings.json"); INSTANCE = os.path.join(data_dir(), "running.json"); JOBS = os.path.join(data_dir(), "jobs")
job = None; lock = threading.Lock(); seen = time.time()

def awake(on):
    if WIN:
        import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (1 if on else 0))   # keep the PC from sleeping mid-video

def work(j):
    awake(True)
    try: j.run(); logging.info("finished %s", j.result)
    except Cancelled: j.status = "cancelled"
    except Friendly as e: j.status, j.error = "failed", str(e); logging.warning("stopped: %s", e)
    except Exception as e:
        j.status = "cancelled" if j.cancelled else "failed"; logging.exception("job failed")
        full = shutil.disk_usage(data_dir()).free < 300_000_000
        j.error = "Your PC is almost out of disk space. Free up about 1 GB, then press “Try again”." if full else "Something went wrong while making the video. Press “Try again”. If it keeps happening, press “Copy details” and send them to the person who gave you this app."
    finally:
        awake(False)
        if j.status == "cancelled": shutil.rmtree(j.dir, ignore_errors=True)

def options(d):
    import make, music, script, voice
    lang = d.get("lang") if d.get("lang") in voice.VOICES else "en"; vs = voice.VOICES[lang]
    v = int(d.get("voice", 0)); v = v if 0 <= v < len(vs) else 0
    text = str(d.get("prompt", "")).strip()[:3000]
    if len(text) < 3: raise Friendly("Type what the video should be about first.")
    style = d.get("style") if d.get("style") in script.STYLES or d.get("style") == "words" else "auto"
    own = bool(d.get("own")) or style == "words"
    if own and len(text.split()) < 8: raise Friendly("In this mode the voice says exactly what you type, so please write at least a sentence or two.")
    return {"prompt": text, "style": style, "custom_style": str(d.get("custom_style", ""))[:300], "own": own,
            "seconds": int(d["seconds"]) if d.get("seconds") in (15, 30, 45, 60) else 30, "lang": lang, "sid": vs[v][1],
            "shape": d.get("shape") if d.get("shape") in make.SHAPES else "tall", "music": d.get("music") if d.get("music") in music.MOODS else "calm", "captions": bool(d.get("captions", True))}

def start(opts=None):
    global job
    import make
    with lock:
        if job and job.status == "working": raise Friendly("A video is already being made. Please wait for it to finish.")
        if opts is None:
            if not job or job.status != "failed": raise Friendly("There is nothing to try again.")
            jid, opts, d = job.id, job.o, job.dir
        else:
            shutil.rmtree(JOBS, ignore_errors=True); jid = secrets.token_hex(6); d = os.path.join(JOBS, jid)
        os.makedirs(d, exist_ok=True); job = make.Job(jid, opts, d); threading.Thread(target=work, args=(job,), daemon=True).start()

def videos():
    d = videos_dir(); posts = load_json(os.path.join(data_dir(), "posts.json"), {}) or {}; r = []
    for n in os.listdir(d):
        if n.lower().endswith(".mp4"): r.append({"name": n, "time": os.path.getmtime(os.path.join(d, n)), "post": posts.get(n, "")})
    return sorted(r, key=lambda x: -x["time"])[:60]

def vpath(name):
    n = os.path.basename(name); p = os.path.join(videos_dir(), n)
    if n != name or not n.lower().endswith(".mp4") or not os.path.isfile(p): raise Friendly("That video is no longer there.")
    return p

def state():
    j = job
    return {"job": j and {"status": j.status, "stage": j.stage, "pct": j.pct, "detail": j.detail, "eta": j.eta, "error": j.error, "result": j.result, "scenes": j.scenes, "id": j.id}, "key": bool((load_json(SETTINGS, {}) or {}).get("token"))}

class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass
    def out(s, code, body, ct="application/json; charset=utf-8", extra=()):
        if not isinstance(body, bytes): body = json.dumps(body, ensure_ascii=False).encode()
        s.send_response(code); s.send_header("Content-Type", ct); s.send_header("Content-Length", str(len(body))); s.send_header("Cache-Control", "no-store")
        for k, v in extra: s.send_header(k, v)
        s.end_headers()
        if s.command != "HEAD": s.wfile.write(body)
    def ok(s):   # only our own window may talk to the app, not other web pages
        global seen
        q = urllib.parse.urlsplit(s.path); s.q = dict(urllib.parse.parse_qsl(q.query)); s.u = urllib.parse.unquote(q.path)
        if s.headers.get("Host") != f"127.0.0.1:{s.server.server_port}" or not secrets.compare_digest(s.q.get("t", "") or s.headers.get("X-Token", ""), TOKEN):
            s.out(403, {"error": "Please open the app from its icon."}); return False
        seen = time.time(); return True
    def do_GET(s):
        if not s.ok(): return
        try:
            if s.u == "/":
                import music, script, voice
                boot = {"styles": [[k, v[0]] for k, v in script.STYLES.items()] + [["words", "Words only"]], "langs": script.LANGS, "wps": script.WPS, "voices": {k: [x[0] for x in v] for k, v in voice.VOICES.items()}, "moods": music.MOODS, "version": VERSION, "token": TOKEN}
                h = open(os.path.join(HERE, "ui", "index.html"), encoding="utf-8").read().replace("/*BOOT*/", json.dumps(boot, ensure_ascii=False).replace("<", "\\u003c"))
                h = h.replace("/icon?t=", "/icon?t=" + TOKEN); return s.out(200, h.encode(), "text/html; charset=utf-8")
            if s.u == "/icon": return s.out(200, open(os.path.join(HERE, "icon.ico"), "rb").read(), "image/x-icon")
            if s.u == "/api/state": return s.out(200, state())
            if s.u == "/api/videos": return s.out(200, videos())
            if s.u == "/api/log": return s.out(200, {"log": f"{APP} {VERSION}, {sys.getwindowsversion() if WIN else sys.platform}, {os.cpu_count()} cores\n" + "".join(open(LOG, encoding="utf-8", errors="replace").readlines()[-80:])})
            if s.u.startswith("/video/"): return s.video(vpath(s.u[7:]))
            s.out(404, {"error": "Not found"})
        except Friendly as e: s.out(404, {"error": str(e)})
        except (ConnectionError, TimeoutError): pass
        except Exception: logging.exception("GET %s", s.u); s.out(500, {"error": "Something went wrong. Please try again."})
    def video(s, p):
        size = os.path.getsize(p); a, b = 0, size - 1; m = re.match(r"bytes=(\d*)-(\d*)$", s.headers.get("Range", ""))
        if m and (m[1] or m[2]):
            if m[1]: a = int(m[1]); b = min(int(m[2]), b) if m[2] else b
            else: a = max(0, size - int(m[2]))
            if a > b: return s.out(416, b"", extra=[("Content-Range", f"bytes */{size}")])
        s.send_response(206 if m else 200); s.send_header("Content-Type", "video/mp4"); s.send_header("Accept-Ranges", "bytes"); s.send_header("Content-Length", str(b - a + 1))
        if m: s.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        s.end_headers()
        with open(p, "rb") as f:
            f.seek(a); left = b - a + 1
            while left > 0:
                c = f.read(min(1 << 18, left))
                if not c: break
                s.wfile.write(c); left -= len(c)
    def do_POST(s):
        d = s.rfile.read(min(int(s.headers.get("Content-Length") or 0), 200_000))
        if not s.ok(): return
        try:
            d = json.loads(d or b"{}") if s.u != "/api/bye" else {}
            if s.u == "/api/bye": globals()["seen"] = time.time() - 225; return s.out(200, {})   # window closed: leave in 15 s unless it comes back
            if s.u == "/api/make": start(options(d))
            elif s.u == "/api/retry": start()
            elif s.u == "/api/cancel":
                if job: job.stop()
            elif s.u == "/api/show":
                p = vpath(d["name"]) if d.get("name") else videos_dir()
                if WIN: subprocess.Popen(f'explorer /select,"{p}"' if d.get("name") else ["explorer", p])
                else: logging.info("show %s", p)
            elif s.u == "/api/delete": os.remove(vpath(d["name"]))
            elif s.u == "/api/key":
                import net
                if d.get("remove"): save_json(SETTINGS, {})
                else:
                    a, t = str(d.get("account", "")).strip(), str(d.get("token", "")).strip()
                    if not re.fullmatch(r"[0-9a-fA-F]{32}", a): raise Friendly("The Account ID should be 32 letters and numbers. Please copy it again.")
                    if not re.fullmatch(r"[\x21-\x7e]{20,}", t): raise Friendly("The API token looks incomplete. Please copy it again.")
                    net.test_key(a, t); save_json(SETTINGS, {"account": a, "token": t})
            elif s.u == "/api/sharekey":
                k = load_json(SETTINGS, {}) or {}
                if not k.get("token"): raise Friendly("Add a key first.")
                p = os.path.join(videos_dir(), "picture-key.txt"); save_json(p, k)
                if WIN: subprocess.Popen(f'explorer /select,"{p}"')
            else: return s.out(404, {"error": "Not found"})
            s.out(200, state())
        except Friendly as e: s.out(400, {"error": str(e)})
        except Exception: logging.exception("POST %s", s.u); s.out(500, {"error": "Something went wrong. Please try again."})

def open_window(url):
    if os.environ.get("SVM_NOWINDOW"): return
    if WIN:
        roots = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            for r in roots:
                p = os.path.join(r, rel)
                if r and os.path.exists(p):
                    try: subprocess.Popen([p, "--app=" + url, "--user-data-dir=" + os.path.join(data_dir(), "window"), "--window-size=1180,860", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-background-mode"]); return
                    except OSError: logging.exception("window")
    webbrowser.open(url)

def fatal(msg):
    logging.error(msg)
    if WIN:
        import ctypes; ctypes.windll.user32.MessageBoxW(None, msg, APP, 0x10)

def main():
    i = load_json(INSTANCE)
    if i:   # already open? then just show it again
        try:
            r = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{int(i['port'])}/api/state?t={i['token']}", timeout=2)
            if r.status == 200: return open_window(f"http://127.0.0.1:{int(i['port'])}/?t={i['token']}")
        except Exception: pass
    kf = os.path.join(os.path.dirname(HERE), "picture-key.txt")   # put there by the installer
    if os.path.exists(kf) and not (load_json(SETTINGS, {}) or {}).get("token"):
        k = load_json(kf, {}) or {}
        if k.get("account") and k.get("token"): save_json(SETTINGS, {"account": k["account"], "token": k["token"]})
    http.server.ThreadingHTTPServer.daemon_threads = True
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("SVM_PORT", 0))), H)
    save_json(INSTANCE, {"port": srv.server_port, "token": TOKEN}); threading.Thread(target=srv.serve_forever, daemon=True).start()
    logging.info("started %s on port %s", VERSION, srv.server_port); open_window(f"http://127.0.0.1:{srv.server_port}/?t={TOKEN}")
    while True:   # leave quietly a few minutes after the window is closed, but never in the middle of a video
        time.sleep(5)
        if job and job.status == "working": globals()["seen"] = time.time()
        if time.time() - seen > 240: break
    try: os.remove(INSTANCE)
    except OSError: pass

if __name__ == "__main__":
    try: main()
    except Exception as e:
        logging.exception("startup"); fatal(f"{APP} could not start.\n\n{e}\n\nPlease restart the PC and try again.")
