"""Runs one video from idea to finished .mp4. Every finished step is kept, so 'Try again' continues where it stopped."""
import concurrent.futures as cf, ctypes, hashlib, logging, math, os, random, re, shutil, subprocess, sys, time, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import music, net, script, voice
from common import HERE, WIN, Cancelled, Friendly, ffmpeg, load_json, models_dir, popen_flags, save_json, videos_dir

FPS = 30
SHAPES = {"tall": (1080, 1920), "square": (1080, 1080), "wide": (1920, 1080)}
GEN = {"tall": (720, 1280), "square": (960, 960), "wide": (1280, 720)}
_next = {}   # earliest time each free service may be called again

class Wait:
    """Keeps to the free services' limits, and stops promptly when the user cancels."""
    def __init__(s, job): s.job = job
    def sleep(s, secs):
        end = time.time() + secs
        while time.time() < end:
            s.job.check(); time.sleep(min(.25, max(0, end - time.time())))
    def __call__(s, kind):
        left = _next.get(kind, 0) - time.time()
        if left > 600: raise Friendly(f"The free service needs a break. Press “Try again” in about {math.ceil(left/60)} minutes: finished parts are kept.")
        s.sleep(max(0, left))
    def mark(s, kind, retry=None): _next[kind] = time.time() + (retry + .2 if retry else net.GAP)

class Job:
    def __init__(s, jid, opts, folder):
        s.id, s.o, s.dir = jid, opts, folder; s.cancelled = False; s.proc = None
        s.stage, s.pct, s.detail, s.eta, s.status, s.error, s.result, s.scenes = "Starting", 0, "", None, "working", None, None, []
    def check(s):
        if s.cancelled: raise Cancelled()
    def at(s, stage, pct, detail="", eta=None): s.check(); s.stage, s.pct, s.detail, s.eta = stage, pct, detail, eta
    def p(s, n): return os.path.join(s.dir, n)

    def worker(s, args, on_line):
        """Runs voice/depth in a separate process, so a crash there cannot take the app down."""
        exe = sys.executable
        with open(s.p("worker.log"), "ab") as err:
            s.proc = subprocess.Popen([exe, "-I", "-X", "utf8", os.path.join(HERE, args[0])] + args[1:], stdout=subprocess.PIPE, stderr=err, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace", **popen_flags())
            n = 0
            try:
                for line in s.proc.stdout:
                    if line.startswith("done"): n += 1; on_line(n)
                    else: logging.info("%s: %s", args[0], line.strip()[:300])
                code = s.proc.wait()
            finally:
                if s.proc.poll() is None: s.proc.kill()
                s.proc = None
        s.check()
        if code: raise RuntimeError(f"{args[0]} failed with code {code}: " + open(s.p("worker.log"), encoding="utf-8", errors="replace").read()[-1500:])
    def stop(s):
        s.cancelled = True
        p = s.proc
        if p and p.poll() is None: p.kill()

    # ---- steps ----
    def run(s):
        o = s.o; wait = Wait(s)
        s.at("Writing the script", 2, "Turning your idea into scenes")
        sc = load_json(s.p("script.json"))
        if not sc: sc = script.make(o, wait); save_json(s.p("script.json"), sc)
        s.scenes = [x["say"] for x in sc["scenes"]]
        s.at("Recording the voice", 8, sc["title"])
        tl = load_json(s.p("timeline.json"))
        if not tl: tl = s.speak(sc); save_json(s.p("script.json"), sc); save_json(s.p("timeline.json"), tl)
        s.scenes = [x["say"] for x in sc["scenes"]]
        s.pictures(sc, wait)
        s.at("Putting the video together", 70)
        out = s.render(sc, tl)
        s.at("Finished", 100); s.status = "done"; s.result = out
        shutil.rmtree(s.dir, ignore_errors=True)

    def speak(s, sc):
        o = s.o; ph = []
        for i, x in enumerate(sc["scenes"]):
            for t in re.findall(r"[^.!?…]+[.!?…]*[\"”’)]*", x["say"]):
                if re.search(r"\w", t): ph.append({"scene": i, "text": t.strip()})
        target, own, speed = o["seconds"], o.get("own") or o["style"] == "words", 1.0
        lo, hi = (15, 60) if own else (max(15, target * .9), min(60, target * 1.05))
        for attempt in range(3):
            for k, p in enumerate(ph): p["out"] = s.p(f"v{k}.wav")
            sid = o["sid"]
            save_json(s.p("voicejob.json"), {"models": models_dir(), "lang": o["lang"], "sid": sid, "speed": speed, "phrases": ph})
            s.worker(["voice.py", s.p("voicejob.json")], lambda n: s.at("Recording the voice", 8 + 8 * n // len(ph), sc["title"]))
            for p in ph:
                with wave.open(p["out"]) as w: p["dur"] = w.getnframes() / w.getframerate()
            total = s.layout(ph, 0)[1]
            if total > hi and speed < 1.2: speed = min(1.2, speed * total / hi * 1.01); continue
            if total < lo and speed > .92 and not own: speed = max(.92, speed * total / lo); continue
            break
        while total > min(60, hi * 1.1) and not own and len(sc["scenes"]) > 3:   # still long: drop the scene before the ending
            d = len(sc["scenes"]) - 2; sc["scenes"].pop(d); ph = [p for p in ph if p["scene"] != d]
            for p in ph: p["scene"] -= p["scene"] > d
            total = s.layout(ph, 0)[1]
        if total > 60: raise Friendly("Those words take longer than 60 seconds to say. Please shorten them a little.")
        n = len(sc["scenes"])
        extra = min(2.5, max(0, lo - total) / n)   # short scripts get a little more air between scenes
        cuts, total = s.layout(ph, extra)
        return {"phrases": ph, "cuts": cuts, "total": max(total, 15.0)}

    @staticmethod
    def layout(ph, extra):
        t, cuts, cur = .25 + extra * .3, [0.0], 0
        for p in ph:
            if p["scene"] != cur: t += .12 + extra; cuts.append(t - .12 - extra * .3); cur = p["scene"]
            p["start"] = t; t += p["dur"] + .13
        return cuts, t + .9 + extra * .7

    def pictures(s, sc, wait):
        o = s.o; n = len(sc["scenes"]); w, h = GEN[o["shape"]]; seed = int(hashlib.md5(s.id.encode()).hexdigest()[:6], 16)
        fast = bool(net.key())
        for i, x in enumerate(sc["scenes"]):
            f = s.p(f"img{i}.png")
            if os.path.exists(f): continue
            left = n - i
            s.at("Making the pictures", 17 + 45 * i // n, f"Picture {i+1} of {n}", None if o["style"] == "words" else left * (6 if fast else net.GAP + 6) + 60)
            if o["style"] == "words": im = backdrop(w, h, seed + i, seed)
            else:
                plain = f"{script.style_text(o) or 'beautiful illustration'}, scenic background about {sc['title']}. No text."
                im = net.picture(script.picture_prompt(x, sc["look"], o), plain, w, h, seed + i * 17, wait)
            im.save(f + ".tmp", "PNG"); os.replace(f + ".tmp", f)
        if o["style"] == "words": return
        todo = [i for i in range(n) if not os.path.exists(s.p(f"dep{i}.png"))]
        if todo:
            s.at("Adding camera movement", 63)
            a = ["depth.py", os.path.join(models_dir(), "depth.onnx")]
            for i in todo: a += [s.p(f"img{i}.png"), s.p(f"dep{i}.png")]
            try: s.worker(a, lambda k: s.at("Adding camera movement", 63 + 7 * k // len(todo)))
            except RuntimeError: logging.exception("depth failed; using flat camera moves")   # still a good video

    # ---- the film itself ----
    def render(s, sc, tl):
        o = s.o; W, H = SHAPES[o["shape"]]; total = tl["total"]; frames = int(total * FPS); lib = _lib()
        s.at("Mixing voice and music", 70); audio(tl, o, s.p("audio.wav"), int(hashlib.md5(s.id.encode()).hexdigest()[:6], 16))
        caps = Captions(tl["phrases"], W, H, big=o["style"] == "words") if o.get("captions", True) or o["style"] == "words" else None
        cuts = tl["cuts"] + [total + 1]; X = .4; r = random.Random(s.id); moves = []
        for i in range(len(tl["cuts"])):
            moves.append(r.choice([m for m in range(len(MOVES)) if not moves or m != moves[-1]]))
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", sc["title"]).strip(" .")[:60] or "Video"
        out = os.path.join(videos_dir(), name + ".mp4"); k = 2
        while os.path.exists(out): out = os.path.join(videos_dir(), f"{name} ({k}).mp4"); k += 1
        tmp = s.p("out.mp4"); log = open(s.p("ffmpeg.log"), "wb")
        cmd = [ffmpeg(), "-y", "-hide_banner", "-loglevel", "warning", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", s.p("audio.wav"),
               "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "12M", "-bufsize", "20M",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "160k",
               "-movflags", "+faststart", "-shortest", tmp]
        s.proc = pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=log, stderr=log, **popen_flags())
        bands = max(1, min(8, os.cpu_count() or 2)); pool = cf.ThreadPoolExecutor(bands); cache = {}
        def shot(i):
            if i not in cache:
                for q in [q for q in cache if q < i - 1]: del cache[q]
                im = cover(Image.open(s.p(f"img{i}.png")).convert("RGB"), W, H)
                d = Image.open(s.p(f"dep{i}.png")).convert("L") if os.path.exists(s.p(f"dep{i}.png")) else Image.new("L", (64, 64), 128)
                if d.size != (64, 64): d = cover(d, W // 3, H // 3)
                cache[i] = np.ascontiguousarray(np.asarray(im)), np.ascontiguousarray(np.asarray(d))
            return cache[i]
        def draw(i, t, buf):
            im, d = shot(i); a = max(0, cuts[i] - X / 2); b = min(cuts[i + 1] + X / 2, total); p = (t - a) / max(.1, b - a)
            c = [ctypes.c_float(v) for v in MOVES[moves[i]](p, flat=d.shape == (64, 64))]
            args = (im.ctypes.data, im.shape[1], im.shape[0], d.ctypes.data, d.shape[1], d.shape[0], buf.ctypes.data, W, H)
            list(pool.map(lambda q: lib.warp(*args, H * q // bands, H * (q + 1) // bands, *c), range(bands)))
        A, B = np.empty((H, W, 3), np.uint8), np.empty((H, W, 3), np.uint8); t0 = time.time()
        try:
            for f in range(frames):
                t = f / FPS
                i = max(k for k in range(len(cuts) - 1) if cuts[k] <= t + X / 2)
                if i and t < cuts[i] + X / 2:      # cross-fade around each cut
                    m = (t - cuts[i] + X / 2) / X; m = m * m * (3 - 2 * m)
                    draw(i - 1, t, A); draw(i, t, B); lib.mix(A.ctypes.data, B.ctypes.data, A.size, int(m * 256))
                else: draw(i, t, A)
                if caps: caps.draw(lib, A, t)
                pr.stdin.write(A.data)
                if f % 15 == 0:
                    e = (time.time() - t0) / (f + 1) * (frames - f); s.at("Putting the video together", 71 + 28 * f // frames, "", e if f > 30 else None)
            pr.stdin.close()
            if pr.wait() != 0: raise OSError("ffmpeg failed")
        except OSError as e:
            s.check(); log.close(); raise RuntimeError(f"video writer: {e} " + open(s.p("ffmpeg.log"), errors="replace").read()[-1500:])
        finally:
            pool.shutdown()
            if pr.poll() is None: pr.kill(); pr.wait()
            s.proc = None; log.close()
        shutil.move(tmp, out)
        cap = (sc["caption"] + "\n\n" + " ".join(h for h in sc["hashtags"] if len(h) > 1)).strip()
        save_json(os.path.join(net.data_dir(), "posts.json"), {**(load_json(os.path.join(net.data_dir(), "posts.json"), {}) or {}), os.path.basename(out): cap})
        return os.path.basename(out)

def ease(p): return p + (p * p * (3 - 2 * p) - p) * .5
# each: zoom, pan x, pan y, parallax x, parallax y, depth zoom, rotation
MOVES = [
 lambda p, flat: (1.07 + .11 * ease(p), 0, -.006 * p, 0, 0, 0 if flat else .16 * p, 0),
 lambda p, flat: (1.19 - .11 * ease(p), 0, 0, 0, 0, 0 if flat else .16 * (1 - p), 0),
 lambda p, flat: (1.13, .03 * (ease(p) - .5), 0, 0 if flat else -.055 * (ease(p) - .5), 0, .04, 0),
 lambda p, flat: (1.13, -.03 * (ease(p) - .5), 0, 0 if flat else .055 * (ease(p) - .5), 0, .04, 0),
 lambda p, flat: (1.12 + .03 * p, 0, .03 * (.5 - ease(p)), 0, 0 if flat else .045 * (ease(p) - .5), .05, 0),
 lambda p, flat: (1.12 + .05 * p, .012 * math.sin(p * 3), 0, 0 if flat else .03 * math.sin(p * 3 + .6), 0, .08, .012 * (p - .5)),
]
_l = None
def _lib():
    global _l
    if _l is None:
        _l = ctypes.CDLL(os.path.join(HERE, "warp.dll" if WIN else "warp.so")); P, I, F = ctypes.c_void_p, ctypes.c_int, ctypes.c_float
        _l.warp.argtypes = [P, I, I, P, I, I, P, I, I, I, I] + [F] * 7; _l.mix.argtypes = [P, P, I, I]; _l.blend.argtypes = [P, I, I, P, I, I, I, I, I]
        for f in (_l.warp, _l.mix, _l.blend): f.restype = None
    return _l

def cover(im, W, H):
    s = max(W / im.width, H / im.height); w, h = max(W, round(im.width * s)), max(H, round(im.height * s))
    if (w, h) != im.size:
        im = im.resize((w, h), Image.LANCZOS)
        if s > 1.05 and im.mode == "RGB": im = im.filter(ImageFilter.UnsharpMask(2.2, 55, 2))
    x, y = (w - W) // 2, (h - H) // 2
    return im.crop((x, y, x + W, y + H))

PALETTES = ["1b1036 0d1b4c 7b2ff7 f107a3 2b86ff", "071e3d 0b3d5c 12b5a5 1f8ef1 6ee7d8", "2a0a2e 4a1033 ff5e62 ff9966 b5179e", "0b1026 1b1f5e 4361ee 7209b7 4cc9f0", "2b1400 4a1c10 ff7b00 ffb703 d62839", "04231f 0a3d3a 0ead69 3bceac 0f7ea8"]
def backdrop(w, h, seed, family):
    """Flowing colour background for the words-only style; needs no internet."""
    r = np.random.default_rng(seed); pal = PALETTES[family % len(PALETTES)]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); u, v = xx / w, yy / h
    cs = [np.array([int(c[i:i+2], 16) / 255 for i in (0, 2, 4)], np.float32) for c in pal.split()]
    img = cs[0] * (1 - v)[..., None] + cs[1] * v[..., None]
    for k in range(5):
        cx, cy, rad = r.uniform(-.1, 1.1), r.uniform(0, 1), r.uniform(.3, .65)
        g = np.exp(-(((u - cx) ** 2 + ((v - cy) * h / w) ** 2) / rad ** 2) * 2.0)[..., None] * .75
        img = img * (1 - g) + cs[2 + (k + seed) % (len(cs) - 2)] * g
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)); ov = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(ov)
    for k in range(4):
        x, y, q = r.uniform(0, w), r.uniform(0, h), r.uniform(.12, .5) * w
        d.ellipse([x - q, y - q, x + q, y + q], outline=(255, 255, 255, 38), width=max(2, w // 240))
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    return Image.fromarray(np.clip(np.asarray(im, np.int16) + r.integers(-3, 4, (h, w, 1)), 0, 255).astype(np.uint8))   # fine grain hides colour bands

class Captions:
    """Big social-style captions; the word being spoken is highlighted."""
    def __init__(s, phrases, W, H, big):
        s.W, s.H, s.big, s.cache = W, H, big, {}
        base = min(W, H); s.size = int(base * (.125 if big else .082)); s.y = int(H * (.5 if big else (.70 if H > W else .82)))
        s.font = ImageFont.truetype(os.path.join(HERE, "fonts", "Poppins-ExtraBold.ttf"), s.size); s.chunks = []
        maxw, maxc = (4, 22) if big else (3, 18)
        for p in phrases:
            ws = p["text"].split(); wt = [len(re.sub(r"\W", "", w)) + 1.6 + (3.2 if w[-1] in ",;:" else 0) for w in ws]
            t, k, cur = p["start"], p["dur"] / sum(wt), []
            for w, q in zip(ws, wt):
                if cur and (len(cur) >= maxw or len(" ".join(c[0] for c in cur)) + len(w) + 1 > maxc or cur[-1][0][-1] in ",;:"): s.chunks.append(cur); cur = []
                cur.append((w, t, t + q * k)); t += q * k
            if cur: s.chunks.append(cur)
        s.times = [(c[0][1] - .03, min(c[-1][2] + .25, s.chunks[i + 1][0][1] - .03 if i + 1 < len(s.chunks) else 1e9)) for i, c in enumerate(s.chunks)]
    def image(s, i, act):
        if (i, act) in s.cache: return s.cache[i, act]
        s.cache = {k: v for k, v in s.cache.items() if k[0] == i}
        ws = [c[0] for c in s.chunks[i]]; f = s.font; sp = f.getlength(" "); limit = s.W * .86; big = max(f.getlength(w) for w in ws)
        if big > limit: f = f.font_variant(size=int(s.size * limit / big)); sp = f.getlength(" ")
        lines, x = [[]], 0
        for k, w in enumerate(ws):
            q = f.getlength(w)
            if lines[-1] and x + q > limit: lines.append([]); x = 0
            lines[-1].append((k, w, x)); x += q + sp
        lh = int(f.size * 1.18); st = max(4, f.size // 9); im = Image.new("RGBA", (int(limit) + 4 * st + 8, lh * len(lines) + 4 * st + f.size // 3))
        for sh in (1, 0):   # soft shadow first, then the letters
            d = ImageDraw.Draw(im)
            for n, l in enumerate(lines):
                off = (im.width - (l[-1][2] + f.getlength(l[-1][1]))) / 2
                for k, w, x in l:
                    col = (0, 0, 0, 150) if sh else ((255, 214, 10, 255) if k == act else (255, 255, 255, 255))
                    d.text((off + x, 2 * st + n * lh + (st if sh else 0)), w, font=f, fill=col, stroke_width=st, stroke_fill=(0, 0, 0, 150 if sh else 255))
            if sh: im = im.filter(ImageFilter.GaussianBlur(st))
        s.cache[i, act] = np.ascontiguousarray(np.asarray(im)); return s.cache[i, act]
    def draw(s, lib, buf, t):
        for i, (a, b) in enumerate(s.times):
            if a <= t < b:
                act = max([k for k, w in enumerate(s.chunks[i]) if w[1] - .03 <= t] or [0]); im = s.image(i, act)
                p = min(1, (t - a) / .1); lib.blend(buf.ctypes.data, s.W, s.H, im.ctypes.data, im.shape[1], im.shape[0], (s.W - im.shape[1]) // 2, s.y - im.shape[0] // 2 + int((1 - p) * s.size * .25), int(110 + 146 * p))
                return

def audio(tl, o, out, seed):
    sr = music.SR; n = int(tl["total"] * sr); v = np.zeros(n, np.float32); on = np.zeros(n, np.float32)
    for p in tl["phrases"]:
        with wave.open(p["out"]) as w: x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768; r = w.getframerate()
        m = int(len(x) * sr / r); y = np.fft.irfft(np.fft.rfft(x), m).astype(np.float32) * (m / len(x)) if m % 2 == 0 else np.interp(np.arange(m) * r / sr, np.arange(len(x)), x).astype(np.float32)
        i = int(p["start"] * sr); y = y[:max(0, n - i)]; v[i:i + len(y)] += y; on[i:i + len(y)] = 1
    v *= .8 / max(1e-3, np.abs(v).max()); mix = np.repeat(v[:, None], 2, 1)
    if o.get("music", "calm") != "none":
        q = sr // 100; e = on[::q]; g = np.empty(len(e)); c = 0.
        for i, z in enumerate(np.maximum(e, np.r_[e[12:], np.zeros(min(12, len(e)))][:len(e)])): c += (z - c) * (.12 if z > c else .035); g[i] = c   # music dips under the voice
        duck = np.interp(np.arange(n), np.arange(len(g)) * q, 1 - .62 * g)[:, None]
        mix = mix + music.make(o["music"], tl["total"], seed) * duck * .42
    mix /= max(1, np.abs(mix).max() / .95)
    with wave.open(out, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes((mix * 32767).astype("<i2").tobytes())
