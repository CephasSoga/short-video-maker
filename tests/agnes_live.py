"""Films one short video's shots with the real Agnes service, using the app's own code. Needs SVM_AGNES_KEY. Saves stills, clips and a log to OUT."""
import json, logging, os, sys, time, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
out = os.environ["OUT"]; os.makedirs(out, exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=[logging.StreamHandler(), logging.FileHandler(out + "/log.txt", encoding="utf-8")])
import agnes, film, make, script
assert agnes.key(), "no key"
call0 = agnes.call
def call(path, body=None, k=None, timeout=180):   # note what the service really answers
    t = time.time()
    try: r = call0(path, body, k, timeout)
    except Exception as e: logging.info("CALL %s %.1fs %s", path.split("?")[0], time.time() - t, str(e)[:600]); raise
    logging.info("CALL %s %.1fs %s", path.split("?")[0], time.time() - t, json.dumps(r, ensure_ascii=False)[:900]); return r
agnes.call = call
agnes.test(agnes.key())
o = {"prompt": os.environ.get("IDEA", "A lonely lighthouse keeper befriends a whale"), "style": os.environ.get("STYLE", "cinema"), "custom_style": "", "kind": "film", "own": False, "talk": "light", "seconds": int(os.environ.get("SECS", "15")), "lang": "en", "shape": os.environ.get("SHAPE", "tall"), "sid": 3, "music": "calm", "captions": True}
j = make.Job("live", o, out); w = make.Wait(j); t0 = time.time()
sc = script.make(o, w); json.dump(sc, open(out + "/script.json", "w"), indent=1, ensure_ascii=False); print(json.dumps(sc, indent=1, ensure_ascii=False)); j.board(sc)
n = len(sc["shots"]); tl = j.layout([], j.needs([], n, True), [x["seconds"] for x in sc["shots"]], o["seconds"], 11.9); print(tl)
f = film.Film(j, sc, tl, w); f.shoot()
print("took %d s" % (time.time() - t0), json.dumps(f.d["shots"], indent=1)[:4000])
