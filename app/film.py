"""Films every shot with Agnes: a still first frame, then a real moving clip from it.
Free accounts may order about one clip a minute, so orders go out steadily while finished clips come back in any order.
Everything finished is kept on disk; a shot that cannot be filmed becomes an animated picture, and the user is told."""
import io, logging, os, re, subprocess, time
import numpy as np
from PIL import Image
import agnes, script
from common import Friendly, ffmpeg, load_json, popen_flags, save_json
from net import Http, fetch

GAP = [float(os.environ.get("SVM_GAP_FILM", "21")), float(os.environ.get("SVM_GAP_FILM_SLOW", "62"))]   # try the faster pace, settle for the slower one
KNOCK = float(os.environ.get("SVM_KNOCK", "3"))   # a full free queue turns orders away at no cost and opens for moments, so it pays to ask often
POLL = float(os.environ.get("SVM_POLL", "10"))
pace = {"gap": GAP[0], "next": 0.0}

def run_ff(*a): return subprocess.run([ffmpeg(), "-hide_banner", *a], stdin=subprocess.DEVNULL, capture_output=True, timeout=180, **popen_flags())

def probe(path):
    t = run_ff("-i", path).stderr.decode("utf-8", "replace")
    d, v = re.search(r"Duration: (\d+):(\d+):([\d.]+)", t), re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", t)
    if not d or not v: raise ValueError("not a video: " + t[-300:])
    return {"dur": int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]), "w": int(v[1]), "h": int(v[2]), "sound": "Audio:" in t}

def first_frame(path): return Image.open(io.BytesIO(run_ff("-i", path, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-").stdout)).convert("RGB")

def sideways(frame, still):
    """Portrait clips sometimes arrive lying on their side. Returns the ffmpeg transpose number that fixes this one, or None."""
    from make import cover
    w, h = (36, 64) if still.height > still.width else (64, 36) if still.width > still.height else (48, 48)
    def small(im): a = np.asarray(cover(im, w * 4, h * 4).resize((w, h), Image.BOX).convert("L"), np.float32); return (a - a.mean()) / (a.std() + 1e-3)
    s = small(still); score = {t: float((small(frame.rotate(r, expand=True)) * s).mean()) for t, r in ((None, 0), (2, 90), (1, 270))}
    best = max(score, key=score.get); logging.info("clip direction %s", score)
    return best if best and score[best] > score[None] + .2 and score[best] > .35 else None

class Film:
    def __init__(s, job, sc, tl, wait):
        s.j, s.sc, s.tl, s.wait, s.o = job, sc, tl, wait, job.o; s.ratio = agnes.RATIO[s.o["shape"]]; s.path = job.p("film.json")
        s.d = load_json(s.path) or {"ref": None, "refdone": False, "shots": [{"still": None, "at": 0, "nostill": False, "id": None, "sent": 0, "tries": 0, "soft": False, "state": "wait", "rot": None} for _ in sc["shots"]]}
        for i, x in enumerate(s.d["shots"]): job.shots[i]["state"] = x["state"]; job.shots[i]["thumb"] = os.path.exists(job.p(f"thumb{i}.jpg"))
    def save(s): save_json(s.path, s.d)
    def set(s, i, state): s.d["shots"][i]["state"] = s.j.shots[i]["state"] = state; s.save()
    def img(s, i, k=0): return s.j.p(f"img{i}_{k}.png" if k else f"img{i}.png")
    def clip(s, i): return s.j.p(f"clip{i}.mp4")

    def reference(s):
        """One picture of the characters, so that they look the same in every shot."""
        if s.d["refdone"]: return
        if s.sc["cast"]:
            s.j.at("cast", 16)
            try:
                raw, s.d["ref"] = agnes.image(script.cast_prompt(s.sc, s.o), "16:9", s.wait); s.d["refat"] = time.time()
                Image.open(io.BytesIO(raw)).convert("RGB").save(s.j.p("cast.png"))
            except (agnes.Refused, KeyError, ValueError, OSError) as e: logging.warning("no reference picture: %r", e); s.d["ref"] = None
        s.d["refdone"] = True; s.save()

    def still(s, i, k=0):
        x, sh = s.sc["shots"][i], s.d["shots"][i]; x = x["beats"][k] if k else x; ref = s.d["ref"] if s.d["ref"] and script._who(s.sc, x["show"]) and time.time() - s.d.get("refat", 0) < 3000 else None
        tries = [(script.still_prompt(s.sc, x, s.o, True), [ref])] if ref else []
        tries += [(script.still_prompt(s.sc, x, s.o), []), (script.plain_prompt(s.sc, s.o), [])]
        for q, (p, refs) in enumerate(tries):
            try:
                raw, url = agnes.image(p, s.ratio, s.wait, refs); im = Image.open(io.BytesIO(raw)).convert("RGB"); break
            except (agnes.Refused, KeyError, IndexError, ValueError, OSError) as e: logging.warning("still %d try %d: %r", i, q, e)
        else:
            if not k: sh["nostill"] = True; s.save()
            return False
        im.save(s.img(i, k) + ".tmp", "PNG"); os.replace(s.img(i, k) + ".tmp", s.img(i, k))
        if k: return True
        s.j.thumb(i, im)
        sh.update(still=url, at=time.time(), nostill=url is None); s.set(i, "still"); return True

    def order(s, i):
        x, sh = s.sc["shots"][i], s.d["shots"][i]; use = sh["still"] if sh["tries"] < 2 else None
        if sh["tries"] < 2 and not use: sh["tries"] = 2
        a, b = s.tl["cuts"][i], (s.tl["cuts"] + [s.tl["total"]])[i + 1]; secs = max(4, min(12, int(np.ceil(b - a - .05))))
        sh["id"] = agnes.film(script.clip_prompt(s.sc, {**x, "move": "", "beats": [{**y, "move": "gentle natural movement"} for y in x.get("beats", [])]} if sh["soft"] else x, s.o, use), secs, s.ratio, use, m := agnes.PAID if s.o.get("fast") else agnes.VIDEO)
        sh["model"] = m; sh["sent"] = time.time(); s.set(i, "film"); logging.info("shot %d ordered, %d s, try %d", i, secs, sh["tries"])

    def again(s, i, refused=False):
        sh = s.d["shots"][i]; sh["id"] = None
        sh["tries"] = max(1 if not sh["soft"] else 2, sh["tries"] + 1) if refused else sh["tries"] + 1
        sh["soft"] = sh["soft"] or refused
        if sh["tries"] >= 3: logging.warning("shot %d stays a picture", i); s.set(i, "picture")
        else: s.set(i, "still" if os.path.exists(s.img(i)) else "wait")

    def fetch(s, i, url):
        sh = s.d["shots"][i]; tmp = s.clip(i) + ".tmp"
        raw = agnes.patient(lambda: fetch(url, timeout=180)[0], s.wait, 3); open(tmp, "wb").write(raw)
        info = probe(tmp); f = first_frame(tmp)
        if info["dur"] < 1: raise ValueError("clip too short")
        if sh["tries"] < 2 and os.path.exists(s.img(i)): sh["rot"] = sideways(f, Image.open(s.img(i)).convert("RGB"))
        else:
            seen = [q["rot"] for q in s.d["shots"] if q["state"] == "ready"]; sh["rot"] = max(set(seen), key=seen.count) if seen else None
            if sh["rot"]: f = f.rotate(90 if sh["rot"] == 2 else 270, expand=True)
            s.j.thumb(i, f)
        os.replace(tmp, s.clip(i)); sh.update(info); s.set(i, "ready"); logging.info("shot %d filmed: %s", i, info)

    def shoot(s):
        n = len(s.d["shots"]); s.reference(); moved = time.time(); polled = {}; offline = 0; full = False; was = s.o.get("fast")
        for i, x in enumerate(s.d["shots"]):   # continuing an earlier try
            if x["state"] == "ready" and not os.path.exists(s.clip(i)): x["state"] = "wait"; x["id"] = None
            if x["still"] and time.time() - x["at"] > 3000: x["still"] = None   # web addresses of pictures do not last
        while True:
            todo = [i for i, x in enumerate(s.d["shots"]) if x["state"] not in ("ready", "picture")]; ready = n - len(todo)
            if not todo: break
            unsent = [i for i in todo if not s.d["shots"][i]["id"]]; now = time.time()
            s.j.full = full
            if s.j.finish:   # the user would rather not wait for the queue
                for i in todo:
                    if not os.path.exists(s.img(i)) and not s.still(i): s.j.bare(i)
                    s.set(i, "picture")
                break
            half = sum(.35 for i in todo if s.d["shots"][i]["id"]) + sum(.12 for i in unsent if s.d["shots"][i]["still"])
            s.j.at("film", 17 + int(53 * (ready + half) / n), ("film_queue" if full else "film_n", {"done": ready, "n": n}), len(unsent) * pace["gap"] + (540 if unsent else max([60] + [540 - (now - s.d["shots"][i]["sent"]) for i in todo])) + n * 6)
            if now - moved > 8 * 3600: raise Friendly("e_full")
            try:
                can = [i for i in unsent if s.d["shots"][i]["still"] or s.d["shots"][i]["nostill"] or s.d["shots"][i]["tries"] >= 2]
                draw = [i for i in unsent if i not in can]
                if s.o.get("fast") != was: was = s.o.get("fast"); pace["next"] = 0; full = False
                if can and now >= pace["next"]:
                    i = can[0]
                    try: s.order(i); pace["next"] = time.time() + (min(5, pace["gap"]) if was else pace["gap"]); moved = time.time(); full = False; offline = 0
                    except Http as e:
                        if not full: logging.warning("order: %s", e)
                        try: w = agnes.sort_out(e)
                        except agnes.Refused: s.again(i, True); continue
                        except Friendly as f: raise Friendly("e_balance") if f.key == "e_credit" and s.o.get("fast") else f
                        if e.code == 429: pace["gap"] = GAP[1]; w = max(w, min(pace["gap"], 62))
                        elif e.code == 0: offline += 1
                        else: full = "queue" in e.body.lower() or full; w = KNOCK if "queue" in e.body.lower() else min(w, 20)
                        if offline > 6: raise Friendly("e_net")
                        pace["next"] = time.time() + w * (1 if w == KNOCK else min(1, GAP[1] / 62))
                    except agnes.Refused as e: logging.warning("shot %d refused: %s", i, e); s.again(i, True)
                    except (KeyError, ValueError, TypeError) as e: logging.warning("order answer: %r", e); pace["next"] = time.time() + pace["gap"]; s.again(i)
                elif draw: s.still(draw[0]); moved = time.time()
                for i in todo:
                    x = s.d["shots"][i]
                    if not x["id"] or time.time() - polled.get(i, x["sent"]) < POLL: continue
                    polled[i] = time.time(); s.j.check()
                    try: st, url = agnes.clip(x["id"], x.get("model") or agnes.VIDEO); offline = 0
                    except Http as e:
                        if e.code == 404 and time.time() - x["sent"] > 900: s.again(i); continue   # new clips can stay invisible for minutes
                        if e.code != 404: agnes.sort_out(e)
                        if e.code == 429: polled = {q: time.time() + POLL for q in todo}
                        offline += e.code == 0
                        if offline > 12: raise Friendly("e_net")
                        continue
                    if st == "ready":
                        try: s.fetch(i, url); moved = time.time()
                        except (Http, ValueError, OSError, subprocess.SubprocessError) as e: logging.warning("clip %d unusable: %r", i, e); s.again(i)
                    elif st == "failed": s.again(i, any(w in str(url).lower() for w in ("policy", "sensitive", "moderation", "inappropriate", "filter")))
                    elif time.time() - x["sent"] > 25 * 60: s.again(i)
            except agnes.Refused as e: logging.warning("unexpected refusal: %s", e); s.wait.sleep(POLL)
            s.wait.sleep(min(1, POLL / 4))
        for i, x in enumerate(s.d["shots"]):
            if x["state"] == "picture" and not os.path.exists(s.img(i)) and not s.still(i): s.j.bare(i)
            if x["state"] != "ready":
                s.set(i, "picture"); n = len(s.sc["shots"][i].get("beats", []))
                for k in range(1, n):   # a picture for every shot this scene should have had
                    s.j.at("pics", 70)
                    if not os.path.exists(s.img(i, k)): s.still(i, k)

    def segments(s):
        """What the finished video is cut from: filmed scenes, and a picture per shot where filming failed."""
        c = s.tl["cuts"] + [s.tl["total"]]; r = []
        for i, x in enumerate(s.d["shots"]):
            if x["state"] == "ready": r.append({"a": c[i], "clip": s.clip(i), "shot": x}); continue
            for k, y in enumerate(s.sc["shots"][i].get("beats") or [{"from": 0}]):
                if not k or os.path.exists(s.img(i, k)): r.append({"a": c[i] + y["from"], "img": s.img(i, k)})
        return r

class Reader:
    """Plays one filmed shot frame by frame at the size and pace of the finished video."""
    def __init__(s, path, W, H, fps, shot, secs):
        s.n = W * H * 3; slow = max(1, (secs + .05) / max(.5, shot["dur"] - .04)); f = [f"transpose={shot['rot']}"] if shot.get("rot") else []
        f += [f"setpts={slow:.4f}*(PTS-STARTPTS)", f"fps={fps}", f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={W}:{H}", "unsharp=5:5:0.45:3:3:0", "setsar=1"]
        s.p = subprocess.Popen([ffmpeg(), "-hide_banner", "-loglevel", "error", "-i", path, "-an", "-vf", ",".join(f), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0, **popen_flags())
        s.last = np.zeros((H, W, 3), np.uint8); s.got = 0
    def next(s, buf):
        new = np.empty_like(s.last); m = memoryview(new).cast("B"); k = 0
        while k < s.n:
            r = s.p.stdout.readinto(m[k:])
            if not r: break
            k += r
        if k == s.n: s.last = new; s.got += 1
        buf[:] = s.last
    def close(s):
        if s.p.poll() is None: s.p.kill()
        s.p.stdout.close(); s.p.wait()

def sound(path, sr, tmp):
    """The clip's own sound as stereo samples, or None when it has none worth hearing."""
    r = run_ff("-loglevel", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(sr), "-f", "s16le", "-y", tmp)
    if r.returncode or not os.path.exists(tmp): return None
    x = np.fromfile(tmp, "<i2").astype(np.float32).reshape(-1, 2) / 32768; os.remove(tmp)
    if len(x) < sr // 4: return None
    level = float(np.sqrt((x ** 2).mean()))
    return x * min(6, .09 / level) if level > .002 else None
