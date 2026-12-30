"""Looks for a newer version on the app's GitHub page and, when the user agrees, downloads, checks and installs it."""
import hashlib, json, logging, os, re, subprocess, sys, threading, time, urllib.parse, urllib.request
from common import WIN, data_dir
import i18n, net

URL = os.environ.get("SVM_UPDATE_URL", "https://api.github.com/repos/CephasSoga/short-video-maker/releases/latest")
HOST = os.environ.get("SVM_UPDATE_HOST", "https://github.com/CephasSoga/short-video-maker/releases/download/")   # installers are accepted from nowhere else
found = None; state = {"state": "none", "pct": 0}; _lock = threading.Lock()

def number(v): return tuple(int(x) for x in re.findall(r"\d+", v)[:3])

def check(current):
    """True when the question could be answered, whatever the answer."""
    global found
    try:
        r = json.loads(net.fetch(URL, headers={"Accept": "application/vnd.github+json"}, timeout=20)[0]); v = r["tag_name"].lstrip("v")
        if number(v) <= number(current): found = None; return True
        a = next(a for a in r["assets"] if a["name"].endswith("Setup.exe")); sha = re.fullmatch(r"sha256:([0-9a-f]{64})", a.get("digest") or "")
        if not a["browser_download_url"].startswith(HOST) or not sha: raise ValueError("unexpected release")
        found = {"version": v, "url": a["browser_download_url"], "size": a["size"], "sha": sha[1], "notes": r.get("body") or ""}; logging.info("version %s is available", v); return True
    except Exception as e: logging.info("no update information: %s", str(e)[:150]); return False

def watch(current):
    while True: check(current); time.sleep(6 * 3600)

def notes(text, lang):
    """The part of the release notes in the user's language."""
    m = re.search(r"^## " + ("Français" if lang == "fr" else "English") + r"\s*\n(.*?)(?=^## |\Z)", text.replace("\r", ""), re.M | re.S)
    return [re.sub(r"[*_`]", "", l[2:]).strip() for l in (m[1] if m else "").split("\n") if l.startswith("- ")][:6]

def public(): return found and {"version": found["version"], "notes": notes(found["notes"], i18n.lang()), **state}

def install(leave):
    """Runs in the background. The installer waits for the app to close, replaces it and opens the new one."""
    with _lock:
        if not found or state["state"] in ("download", "install"): return
        state.update(state="download", pct=0)
    def run():
        try:
            d = os.path.join(data_dir(), "update"); os.makedirs(d, exist_ok=True); p = os.path.join(d, "setup.exe"); h = hashlib.sha256(); n = 0
            q = urllib.request.Request(found["url"], headers={"User-Agent": "ShortVideoMaker"})
            with urllib.request.urlopen(q, timeout=60, context=net._ctx()) as r, open(p + ".part", "wb") as f:
                while c := r.read(1 << 18): f.write(c); h.update(c); n += len(c); state["pct"] = min(99, 100 * n // max(1, found["size"]))
            if h.hexdigest() != found["sha"]: raise ValueError("the download is damaged")
            os.replace(p + ".part", p); state.update(state="install", pct=100); logging.info("installing %s", found["version"])
            if WIN: subprocess.Popen([p, "/UPDATE"] + (["/S"] if os.environ.get("SVM_UPDATE_SILENT") else []), close_fds=True)
            time.sleep(3); leave()
        except Exception: logging.exception("update"); state.update(state="failed", pct=0)
    threading.Thread(target=run, daemon=True).start()
