"""Makes the sample picture and moving clip of every look shown in the app, with the real Agnes service. Needs SVM_AGNES_KEY and OUT."""
import io, logging, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
out = os.environ["OUT"]; os.makedirs(out, exist_ok=True); logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
import agnes, film, make, script
call0 = agnes.call; full = [0]
def call(path, *a, **k):   # a readable log
    t = time.time()
    try: r = call0(path, *a, **k)
    except Exception as e:
        full[0] += "queue_full" in str(e)
        if "queue_full" not in str(e) or full[0] % 20 == 1: logging.info("CALL %s %s (queue full %d times)", path.split("?")[0], str(e)[:400], full[0])
        raise
    logging.info("CALL %s %.1fs %s", path.split("?")[0], time.time() - t, str(r)[:500]); return r
agnes.call = call
from PIL import Image
L = {
 "real": ("A surfer in a yellow wetsuit riding inside a glowing turquoise wave, seen from the water", "The surfer glides forward through the tube while the wave curls over and spray flies past the camera"),
 "cinema": ("A woman in a red coat stands on a rainy city street at night, warm shop lights and wet asphalt behind her", "She slowly turns her head toward the camera while rain falls and a tram passes behind her"),
 "cartoon3d": ("A small round baby dragon peeks out of a brick bread oven, flour on its nose, cosy bakery", "The dragon sneezes a tiny puff of sparks, blinks in surprise and smiles"),
 "anime": ("A girl with short dark hair and a satchel stands on a grassy hill above the sea, huge white summer clouds", "Wind sweeps through the grass and her hair while clouds drift and a small train passes along the coast"),
 "comic": ("A masked heroine in a teal cape leaps between skyscrapers at dusk, extreme low angle", "She soars toward the camera, cape snapping in the wind, city lights rushing below"),
 "water": ("A little boat with a paper lantern on a misty lake among pink water lilies", "The boat drifts gently forward, the lantern sways and ripples spread across the water"),
 "oil": ("A tall sailing ship in a violent storm, one beam of golden light breaking through the clouds", "The ship pitches over a huge wave while torn sails and sea foam move in the wind"),
 "clay": ("A clay penguin in an apron stands behind a tiny pancake stall with a frying pan", "The penguin flips a pancake high into the air and catches it, steam rising"),
 "pixel": ("A knight stands before a castle with waterfalls, floating islands and a big moon", "Waterfalls flow, banners wave, clouds scroll by and the knight raises a glowing sword"),
 "paper": ("A paper whale swims through layered paper clouds above a tiny paper town", "The whale glides slowly across, tail waving, while paper clouds slide past in layers"),
 "neon": ("A rider on a sleek motorcycle on an elevated road through a towering futuristic city", "The motorcycle speeds forward, neon reflections streaking over the wet road and rider"),
 "retro": ("A turquoise convertible drives along a desert highway, red mesas on the horizon", "The car drives toward the camera, dust rising, a scarf fluttering from the passenger side"),
 "flat": ("A cyclist crosses a hill in front of a huge orange sun, simple mountains and birds", "The cyclist pedals across, wheels turning, while the sun rises and birds flap past"),
 "dark": ("A hooded traveller with a lantern faces an enormous stag with glowing antlers in a black forest", "The stag slowly lowers its head, embers drift from its antlers and fog rolls between the trees"),
}
if os.environ.get("ONLY"): L = {k: v for k, v in L.items() if k in os.environ["ONLY"].split()}
o = {"prompt": "looks", "style": "real", "custom_style": "", "kind": "film", "own": False, "talk": "none", "seconds": 5 * len(L), "lang": "en", "shape": "tall", "sid": 3}
sc = {"title": "Looks", "look": "", "cast": [], "caption": "", "hashtags": [], "shots": [{"say": "", "show": a + ". Main subject in the centre of the picture", "move": b, "camera": "slow push in", "seconds": 5, "style": k} for k, (a, b) in L.items()]}
sp, cp = script.still_prompt, script.clip_prompt   # every shot has its own look here
script.still_prompt = lambda s, x, o, ref=False: sp(s, x, {**o, "style": x["style"]}, ref); script.clip_prompt = lambda s, x, o, st: cp(s, x, {**o, "style": x["style"]}, st)
j = make.Job("looks", o, out); w = make.Wait(j); j.board(sc); t0 = time.time()
f = film.Film(j, sc, {"cuts": [i * 5.0 for i in range(len(L))], "total": 5.0 * len(L)}, w)
try: f.shoot()
finally:
    print("took %d s" % (time.time() - t0))
    for i, k in enumerate(L):
        x = f.d["shots"][i]; print(k, x["state"], x["rot"], x.get("dur"), x["tries"])
        if os.path.exists(f.img(i)): Image.open(f.img(i)).save(f"{out}/look_{k}.png")
        if x["state"] == "ready": os.replace(f.clip(i), f"{out}/look_{k}.mp4")
