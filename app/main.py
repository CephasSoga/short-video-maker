"""Short Video Maker: starts a small private page on this PC only and opens it in its own window."""
import http.server, json, logging, logging.handlers, os, re, secrets, shutil, subprocess, sys, threading, time, urllib.parse, urllib.request, webbrowser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import tr
from common import APP, HERE, WIN, Cancelled, Friendly, data_dir, load_json, save_json, videos_dir
LOG = os.path.join(data_dir(), "log.txt")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[logging.handlers.RotatingFileHandler(LOG, maxBytes=500_000, backupCount=1, encoding="utf-8")])
VERSION = "2.1.0"
TOKEN = secrets.token_urlsafe(18)
SETTINGS = os.path.join(data_dir(), "settings.json"); INSTANCE = os.path.join(data_dir(), "running.json"); JOBS = os.path.join(data_dir(), "jobs")
job = None; lock = threading.Lock(); seen = polled = time.time(); PAGE = [""]

def forget(j):
    try: os.remove(os.path.join(j.dir, "job.json"))
    except OSError: pass

def resume():
    """A video that was cut short by a restart can be continued."""
    global job
    import make
    for d in (os.listdir(JOBS) if os.path.isdir(JOBS) else []):
        o = load_json(os.path.join(JOBS, d, "job.json"))
        if o:
            job = make.Job(d, o, os.path.join(JOBS, d)); job.status, job.error = "failed", ("e_resume", {})
            sc = load_json(job.p("script.json")); job.title = sc["title"] if sc else ""
            job.shots = [{"say": "", "state": x["state"], "thumb": os.path.exists(job.p(f"thumb{i}.jpg"))} for i, x in enumerate((load_json(job.p("film.json")) or {}).get("shots", []))]
            return

def awake(on):
    if WIN:
        import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (1 if on else 0))   # keep the PC from sleeping mid-video

def work(j):
    awake(True)
    try:
        j.run(); logging.info("finished %s", j.result); forget(j)
        if time.time() - polled > 20: open_window(PAGE[0])   # the window was closed meanwhile: show the result
    except Cancelled: j.status = "cancelled"
    except Friendly as e: j.status, j.error = "failed", (e.key, e.kw); logging.warning("stopped: %s", e)
    except Exception as e:
        j.status = "cancelled" if j.cancelled else "failed"; logging.exception("job failed")
        full = shutil.disk_usage(data_dir()).free < 300_000_000
        j.error = ("e_disk" if full else "e_bug", {})
    finally:
        awake(False)
        if j.status == "cancelled": shutil.rmtree(j.dir, ignore_errors=True)

def settings(**kw):
    """Changes some settings and keeps the others. None removes one."""
    d = load_json(SETTINGS, {}) or {}; d.update(kw); save_json(SETTINGS, {k: v for k, v in d.items() if v is not None})

def options(d):
    import agnes, make, music, script, voice
    lang = d.get("lang") if d.get("lang") in voice.VOICES else "en"; vs = voice.VOICES[lang]
    v = int(d.get("voice", 0)); v = v if 0 <= v < len(vs) else 0
    text = str(d.get("prompt", "")).strip()[:3000]
    if len(text) < 3: raise Friendly("e_empty")
    kind = d.get("kind") if d.get("kind") in script.KINDS else "film"
    talk = d.get("talk") if d.get("talk") in (*script.TALK, "own") else "light"
    own = talk == "own" or kind == "words"
    if own and len(text.split()) < 8: raise Friendly("e_own")
    if kind == "film" and not agnes.key(): raise Friendly("e_connect")
    return {"prompt": text, "kind": kind, "style": d.get("style") if d.get("style") in script.STYLES else "auto", "custom_style": str(d.get("custom_style", ""))[:300], "own": own, "talk": talk,
            "seconds": int(d["seconds"]) if d.get("seconds") in (15, 30, 45, 60) else 30, "lang": lang, "sid": vs[v][1],
            "shape": d.get("shape") if d.get("shape") in make.SHAPES else "tall", "music": d.get("music") if d.get("music") in music.MOODS else "calm", "captions": bool(d.get("captions", True)), "fast": kind == "film" and d.get("fast") is True}

def start(opts=None, fast=None):
    global job
    import make
    with lock:
        if job and job.status == "working" and not job.cancelled: raise Friendly("e_busy")
        if opts is None:   # continue after a problem, or film again the scenes that stayed pictures
            if not job or not (job.status == "failed" or job.status == "done" and job.stills): raise Friendly("e_nothing")
            jid, opts, d = job.id, job.o, job.dir
            if fast is not None: opts["fast"] = fast
        else:
            shutil.rmtree(JOBS, ignore_errors=True); jid = secrets.token_hex(6); d = os.path.join(JOBS, jid)
        os.makedirs(d, exist_ok=True); save_json(os.path.join(d, "job.json"), opts); job = make.Job(jid, opts, d); threading.Thread(target=work, args=(job,), daemon=True).start()

def videos():
    d = videos_dir(); posts = load_json(os.path.join(data_dir(), "posts.json"), {}) or {}; r = []
    for n in os.listdir(d):
        if n.lower().endswith(".mp4"): r.append({"name": n, "time": os.path.getmtime(os.path.join(d, n)), "post": posts.get(n, "")})
    return sorted(r, key=lambda x: -x["time"])[:60]

def vpath(name):
    n = os.path.basename(name); p = os.path.join(videos_dir(), n)
    if n != name or not n.lower().endswith(".mp4") or not os.path.isfile(p): raise Friendly("e_gone")
    return p

def say(x): return tr(x[0], **x[1]) if x else ""

def state():
    import agnes, update
    j = job; r = {"job": None, "connected": bool(agnes.key()), "update": update.public()}
    if j:
        note = tr("n_still1") if j.stills == 1 else tr("n_still", n=j.stills) if j.stills else ""
        r["job"] = {"id": j.id, "status": "cancelled" if j.cancelled else j.status, "stage": tr(j.stage), "step": j.stage, "pct": j.pct, "detail": say(j.detail), "eta": j.eta, "error": say(j.error), "code": j.error and j.error[0],
                    "result": j.result, "title": j.title, "note": note, "shape": j.o["shape"], "kind": j.o["kind"], "full": j.full and not j.finish, "fast": bool(j.o.get("fast")), "cost": round(sum(1 for x in j.shots if x.get("state") in ("wait", "still")) * agnes.PRICE * (j.o["seconds"] / max(1, len(j.shots)) + 1), 2), "shots": [dict(x) for x in j.shots]}
    return r

class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass
    def out(s, code, body, ct="application/json; charset=utf-8", extra=()):
        if not isinstance(body, bytes): body = json.dumps(body, ensure_ascii=False).encode()
        s.send_response(code); s.send_header("Content-Type", ct); s.send_header("Content-Length", str(len(body))); s.send_header("Cache-Control", dict(extra).get("Cache-Control", "no-store"))
        for k, v in extra:
            if k != "Cache-Control": s.send_header(k, v)
        s.end_headers()
        if s.command != "HEAD": s.wfile.write(body)
    def ok(s):   # only our own window may talk to the app, not other web pages
        global seen
        q = urllib.parse.urlsplit(s.path); s.q = dict(urllib.parse.parse_qsl(q.query)); s.u = urllib.parse.unquote(q.path)
        if s.headers.get("Host") != f"127.0.0.1:{s.server.server_port}" or not secrets.compare_digest(s.q.get("t", "") or s.headers.get("X-Token", ""), TOKEN):
            s.out(403, {"error": tr("e_open")}); return False
        seen = globals()["polled"] = time.time(); return True
    def do_GET(s):
        if not s.ok(): return
        try:
            if s.u == "/":
                import agnes, i18n, music, script, voice
                boot = {"styles": list(script.STYLES), "langs": list(script.LANGS), "wps": script.WPS, "voices": {k: [x[0] for x in v] for k, v in voice.VOICES.items()}, "moods": music.MOODS, "version": VERSION, "token": TOKEN, "lang": i18n.lang(), "price": agnes.PRICE, "clips": [k for k in script.STYLES if os.path.exists(os.path.join(HERE, "ui", f"look_{k}.mp4"))]}
                ui = lambda n: open(os.path.join(HERE, "ui", n), encoding="utf-8").read()
                h = ui("index.html").replace("/*TEXT*/", ui("text.js")).replace("/*BOOT*/", json.dumps(boot, ensure_ascii=False).replace("<", "\\u003c"))
                return s.out(200, h.replace("?t=TOKEN", "?t=" + TOKEN).encode(), "text/html; charset=utf-8")
            if s.u.startswith("/ui/") and re.fullmatch(r"[A-Za-z0-9_-]+\.(jpg|ttf|woff2|mp4)", s.u[4:]):
                p = os.path.join(HERE, "fonts" if s.u.endswith(("ttf", "woff2")) else "ui", s.u[4:])
                if s.u.endswith("mp4"): return s.video(p)
                return s.out(200, open(p, "rb").read(), "image/jpeg" if s.u.endswith("jpg") else "font/ttf" if s.u.endswith("ttf") else "font/woff2", [("Cache-Control", "max-age=86400")])
            m = re.fullmatch(r"/shot/([0-9a-f]+)/(\d+)\.(jpg|mp4)", s.u)
            if m:   # scenes of the video being made
                if not job or job.id != m[1]: raise Friendly("e_gone")
                p = job.p(f"thumb{int(m[2])}.jpg" if m[3] == "jpg" else f"clip{int(m[2])}.mp4")
                if not os.path.isfile(p): raise Friendly("e_gone")
                return s.video(p) if m[3] == "mp4" else s.out(200, open(p, "rb").read(), "image/jpeg")
            if s.u == "/icon": return s.out(200, open(os.path.join(HERE, "icon.ico"), "rb").read(), "image/x-icon")
            if s.u == "/api/state": return s.out(200, state())
            if s.u == "/api/videos": return s.out(200, videos())
            if s.u == "/api/log": return s.out(200, {"log": f"{APP} {VERSION}, {sys.getwindowsversion() if WIN else sys.platform}, {os.cpu_count()} cores\n" + "".join(open(LOG, encoding="utf-8", errors="replace").readlines()[-80:])})
            if s.u.startswith("/video/"): return s.video(vpath(s.u[7:]))
            s.out(404, {"error": "Not found"})
        except Friendly as e: s.out(404, {"error": tr(e.key, **e.kw)})
        except (ConnectionError, TimeoutError): pass
        except Exception: logging.exception("GET %s", s.u); s.out(500, {"error": tr("e_bug")})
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
            if s.u == "/api/bye": globals()["seen"] = time.time() - 225; globals()["polled"] = 0; return s.out(200, {})   # window closed: leave in 15 s unless it comes back
            if s.u == "/api/make": start(options(d))
            elif s.u == "/api/retry": start(None, d["fast"] if isinstance(d.get("fast"), bool) else None)
            elif s.u == "/api/pace":   # change between free and fast filming while a video is waiting
                if job and job.o["kind"] == "film": job.o["fast"] = d.get("fast") is True; save_json(job.p("job.json"), job.o)
            elif s.u == "/api/cancel":
                if job: job.stop()
            elif s.u == "/api/finish":
                if job: job.finish = True
            elif s.u == "/api/show":
                p = vpath(d["name"]) if d.get("name") else videos_dir()
                if WIN: subprocess.Popen(f'explorer /select,"{p}"' if d.get("name") else ["explorer", p])
                else: logging.info("show %s", p)
            elif s.u == "/api/delete": os.remove(vpath(d["name"]))
            elif s.u == "/api/lang": settings(lang="fr" if d.get("lang") == "fr" else "en")
            elif s.u == "/api/update":
                import update
                if d.get("check"):
                    if not update.check(VERSION): raise Friendly("e_update")
                elif job and job.status == "working" and not job.cancelled: raise Friendly("e_busy")
                else: update.install(leave)
            elif s.u == "/api/key":
                import agnes
                if d.get("remove"): settings(agnes=None)
                else:
                    k = re.sub(r"\s", "", str(d.get("key", ""))).strip("\"'")
                    if not re.fullmatch(r"[\x21-\x7e]{16,300}", k): raise Friendly("e_keyform")
                    agnes.test(k); settings(agnes=k)
            else: return s.out(404, {"error": "Not found"})
            s.out(200, state())
        except Friendly as e: s.out(400, {"error": tr(e.key, **e.kw), "code": e.key})
        except Exception: logging.exception("POST %s", s.u); s.out(500, {"error": tr("e_bug")})

def leave():
    try: os.remove(INSTANCE)
    except OSError: pass
    logging.info("closing"); os._exit(0)

def open_window(url):
    if os.environ.get("SVM_NOWINDOW"): return
    if WIN:
        roots = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            for r in roots:
                p = os.path.join(r, rel)
                if r and os.path.exists(p):
                    try: subprocess.Popen([p, "--app=" + url, "--user-data-dir=" + os.path.join(data_dir(), "window"), "--window-size=1320,880", "--force-dark-mode", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-background-mode"]); return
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
        if k.get("account") and k.get("token"): settings(account=k["account"], token=k["token"])
    try: resume()
    except Exception: logging.exception("resume")
    http.server.ThreadingHTTPServer.daemon_threads = True
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("SVM_PORT", 0))), H)
    save_json(INSTANCE, {"port": srv.server_port, "token": TOKEN}); threading.Thread(target=srv.serve_forever, daemon=True).start()
    logging.info("started %s on port %s", VERSION, srv.server_port); PAGE[0] = f"http://127.0.0.1:{srv.server_port}/?t={TOKEN}"; open_window(PAGE[0])
    import update
    shutil.rmtree(os.path.join(data_dir(), "update"), ignore_errors=True); threading.Thread(target=update.watch, args=(VERSION,), daemon=True).start()
    while True:   # leave quietly a few minutes after the window is closed, but never in the middle of a video
        time.sleep(5)
        if job and job.status == "working" or update.state["state"] in ("download", "install"): globals()["seen"] = time.time()
        if time.time() - seen > 240: break
    try: os.remove(INSTANCE)
    except OSError: pass

if __name__ == "__main__":
    try: main()
    except Exception as e:
        logging.exception("startup"); fatal(tr("fatal", e=e))
