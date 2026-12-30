"""Turns the user's idea into shots: what the camera sees, what moves, and what is said (often nothing)."""
import json, logging, re
import agnes, net
from common import Friendly

STYLES = {   # names shown to the user are in ui/text.js
 "auto": "",
 "real": "photorealistic live-action footage, natural light, sharp detail, 35mm lens",
 "cinema": "cinematic film still, dramatic lighting, shallow depth of field, rich color grading, anamorphic",
 "cartoon3d": "3D animated family film render, soft rounded characters, warm global illumination, vivid colors",
 "anime": "anime illustration, clean line art, expressive, luminous painted background",
 "comic": "comic book panel art, bold ink outlines, halftone dots, dynamic angle, saturated colors",
 "water": "delicate watercolor painting, visible paper texture, soft bleeding pigments",
 "oil": "classical oil painting, visible brush strokes, rich chiaroscuro",
 "clay": "stop-motion clay model scene, handmade plasticine texture, miniature set, studio lighting",
 "pixel": "detailed 16-bit pixel art scene, limited palette",
 "paper": "layered paper cut-out diorama, soft shadows between layers, craft texture",
 "neon": "futuristic neon-lit scene, rain reflections, magenta and cyan glow, atmospheric haze",
 "retro": "1970s vintage film look, faded warm colors, film grain, light leaks",
 "flat": "minimal flat vector illustration, simple geometric shapes, bold limited palette",
 "dark": "dark fantasy concept art, moody fog, intricate detail, moonlit",
}
KINDS = ("film", "pictures", "words")
LANGS = {"en": "English", "es": "Spanish", "fr": "French", "it": "Italian", "pt": "Brazilian Portuguese"}
WPS = {"en": 2.65, "es": 2.6, "fr": 2.7, "it": 2.5, "pt": 2.5}   # spoken words per second
TALK = {"none": 0, "light": .36, "full": .9}   # share of the video in which somebody speaks

def n_shots(secs, film=False): return max(3, round(secs / (3.75 if film else 5)))
def words(t): return len(t.split())

def _json(t):
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S)
    a, b = t.find("{"), t.rfind("}")
    return json.loads(t[a:b + 1])

def _clean(s):
    s = re.sub(r"[*_#`~\[\]{}<>|\\]", "", str(s))
    s = re.sub(r"[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F\u200d]", "", s)
    return re.sub(r"\s+", " ", s).strip()

def style_text(o):
    custom = _clean(o.get("custom_style") or "")
    return custom or STYLES.get(o.get("style"), "")

DIRECT = ('"look" (one sentence in English fixing the art style, palette, light and setting, so every shot matches), '
          '"cast" (array, at most 3, of recurring characters or key objects, each an object with "name" and "looks": an exact English description of face, hair, build, clothes and colors; empty array if nothing recurs), ')
SHOT = ('"show" describes in English, in under 40 words, the first frame of the shot: who (use the names from "cast"), where, framing. '
        '"move" describes in English, in under 35 words, what visibly happens during the shot: one clear physical action a camera could film, with a start and an end, plus moving surroundings such as wind, water, light or crowds. '
        '"camera" is one camera movement in English, such as "slow push in", "tracking alongside", "low angle, rising", "handheld follow" or "static". '
        "Never ask for text, letters or logos on screen. Vary the framing: mix wide shots, medium shots and close-ups. ")

def _shot(s):
    try: sec = float(s.get("seconds") or 5)
    except (TypeError, ValueError): sec = 5
    return {"say": _clean(s.get("say") or ""), "show": _clean(s["show"]), "move": _clean(s.get("move") or ""), "camera": _clean(s.get("camera") or "slow push in"), "seconds": min(10, max(3, sec))}

def _cast(j):
    c = j.get("cast") if isinstance(j.get("cast"), list) else []
    return [{"name": _clean(x["name"])[:40], "looks": _clean(x["looks"])[:300]} for x in c if isinstance(x, dict) and x.get("name") and x.get("looks")][:3]

def _post(j): return {"caption": str(j.get("caption") or "").strip()[:400], "hashtags": [("#" + re.sub(r"\W", "", str(h))) for h in (j.get("hashtags") or [])][:8]}

def write(o, wait):
    secs, lang, talk = o["seconds"], o["lang"], o.get("talk", "light")
    n, total = n_shots(secs, o.get("kind") == "film"), int(secs * WPS[lang] * TALK[talk])
    if talk == "none":
        voice = 'There is no narrator at all: the story must be completely clear from what happens on screen. Set "say" to "" in every shot.'
    elif talk == "light":
        voice = (f'The pictures tell the story and the narrator says very little: {int(total*.7)} to {total} words in the whole video, in short lines on at most {max(1, round(n*.5))} of the shots. '
                 'In all other shots "say" is "". The first and last shots are the best places for a line. Never narrate what can already be seen.')
    else:
        voice = f'The narrator speaks throughout. All the "say" text together must be {int(total*.93)} to {total} words, so about {max(5, total//n)} words per shot.'
    sysm = ("You are a film director who makes short videos for social media. Reply with one JSON object only, no other text. Keys: "
            '"title" (max 6 words), ' + DIRECT + '"shots" (array of objects with "seconds", "show", "move", "camera", "say"), "caption" (one catchy sentence to post with the video), "hashtags" (array of 5 strings). '
            + SHOT + '"say" is the exact words a narrator speaks over the shot: natural, plain, no emojis, no stage directions. '
            "Tell one small story with a beginning, a turn and an ending that lands. The first shot must hook the viewer at once with something surprising in motion. "
            "Do not invent statistics, quotes or claims about real people, and do not show real people.")
    user = (f"Idea: {o['prompt']}\n\nVisual style: {style_text(o) or 'choose the visual style that best fits the idea'}\nLanguage of title, say, caption and hashtags: {LANGS[lang]}\n"
            f"Exactly {n} shots, whose \"seconds\" (3 to 6 each) add up to {secs}. {voice}")
    msgs = [{"role": "system", "content": sysm}, {"role": "user", "content": user}]
    last = best = None
    for _ in range(3):
        try:
            raw = net.chat(msgs, wait); j = _json(raw); shots = [_shot(s) for s in j["shots"]]
            if len(shots) < 2 or any(not s["show"] for s in shots): raise ValueError("incomplete script")
            if talk == "none":
                for s in shots: s["say"] = ""
            while len(shots) > 3 and (len(shots) > n + 1 or words(" ".join(s["say"] for s in shots)) > max(total, 1) * 1.15 and talk == "full"):
                shots.pop(-2)      # keep the hook and the ending
            got = words(" ".join(s["say"] for s in shots))
            r = {"title": _clean(j.get("title") or "")[:60] or o["prompt"][:40], "look": _clean(j.get("look") or ""), "cast": _cast(j), "shots": shots, **_post(j)}
            if best is None or abs(got - total) < abs(best[0] - total): best = (got, r)
            if talk == "none" or got >= total * (.78 if talk == "full" else .3) and got <= total * 1.6: return r
            logging.warning("script has %d of %d words, asking again", got, total)
            more = (f"That is only {got} spoken words, which is too short. Keep the story and the {n} shots, but make every \"say\" two full sentences or one long one, about {max(8, round(total * 1.1 / n))} words each, with more detail and feeling."
                    if got < total else f"That is {got} spoken words, which is too much. Keep the shots, but cut the narrator to at most {total} words in all.")
            msgs = msgs[:2] + [{"role": "assistant", "content": raw[-9000:]}, {"role": "user", "content": more + " Reply with the whole JSON object again."}]
        except net.Http as e:
            last = e; break
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            last = e; logging.warning("script reply unusable: %r", e)
    if best and (talk != "full" or best[0] >= max(12, total * .35)): return best[1]   # a little short is still a video
    logging.error("script failed: %r", last)
    if isinstance(last, net.Http) and last.code == 0: raise Friendly("e_net")
    if isinstance(last, net.Http) and last.code == 402 and (last.retry or 0) > 600: raise Friendly("e_script_quota")
    raise Friendly("e_script")

def split_own(text):
    """The user's exact words, cut into shots at sentence ends."""
    text = _clean(text.replace("\n", " \n "))
    sents = [s.strip() for s in re.findall(r"[^.!?…]+[.!?…]*[\"”’»)]*", text) if re.search(r"\w", s)]
    parts = []
    for s in sents:
        while words(s) > 22:
            w = s.split(); cut = next((i for i in range(15, 6, -1) if w[i][-1] in ",;:"), 13)
            parts.append(" ".join(w[:cut + 1])); s = " ".join(w[cut + 1:])
        if s: parts.append(s)
    out = []
    for p in parts:
        if out and words(out[-1]) + words(p) <= 13 and words(out[-1]) < 9: out[-1] += " " + p
        else: out.append(p)
    return out

def own_words(o, wait):
    lines = split_own(o["prompt"])
    if not lines: raise Friendly("e_own")
    est = words(o["prompt"]) / WPS[o["lang"]]
    if est > 66: raise Friendly("e_long", s=round(est), w=int(56 * WPS[o["lang"]]))
    if o["kind"] != "words": lines += [""] * max(0, 3 - len(lines))   # short text: let the pictures finish the story
    r = {"title": " ".join(lines[0].split()[:6]).strip(" .,!?"), "look": "", "cast": [], "shots": [_shot({"say": l, "show": l or lines[0], "seconds": 5}) for l in lines], "caption": "", "hashtags": []}
    if o["kind"] == "words": return r
    msgs = [{"role": "system", "content": 'You are a film director. A narrator reads the numbered lines, one per shot. Reply with one JSON object only. Keys: "title" (max 6 words), ' + DIRECT + f'"shots" (array of exactly {len(lines)} objects with "show", "move", "camera"), "caption" (one sentence to post with the video), "hashtags" (array of 5 strings). ' + SHOT},
            {"role": "user", "content": f"Visual style: {style_text(o) or 'whatever fits best'}\nLanguage of title, caption, hashtags: {LANGS[o['lang']]}\n" + "\n".join(f"{i+1}. {l or '(no words: a closing shot that ends the story)'}" for i, l in enumerate(lines))}]
    try:
        j = _json(net.chat(msgs, wait))
        if len(j["shots"]) == len(lines):
            for s, d in zip(r["shots"], j["shots"]): d = _shot(d); s.update(show=d["show"] or s["show"], move=d["move"], camera=d["camera"])
        r.update(look=_clean(j.get("look") or ""), cast=_cast(j), title=_clean(j.get("title") or "")[:60] or r["title"], **_post(j))
    except Friendly: raise
    except Exception as e:   # not essential: the words themselves describe the pictures
        logging.warning("picture ideas failed, using the words: %r", e)
    return r

def make(o, wait):
    try: return own_words(o, wait) if o["kind"] == "words" or o.get("own") else write(o, wait)
    except agnes.Refused as e: logging.warning("script refused: %s", e); raise Friendly("e_refused")

def _join(*x): return ". ".join(p.rstrip(". ") for p in x if p) + "."
def _who(sc, text): return "; ".join(f"{c['name']}: {c['looks']}" for c in sc["cast"] if c["name"].lower() in text.lower() or len(sc["cast"]) == 1)
def cast_prompt(sc, o):
    return _join(style_text(o), "Character reference: " + "; ".join(f"{c['name']}: {c['looks']}" for c in sc["cast"]), sc["look"], "Each shown once, full body, side by side, facing the viewer, plain light background, even light. No text, no letters")
def still_prompt(sc, x, o, ref=False):
    return _join(style_text(o), "The reference picture only shows who the characters are: keep their faces, clothes and colors, but place them in a completely new scene with a new pose, angle and framing, caught in the middle of the action, looking at what they do and not at the camera" if ref else "", x["show"], _who(sc, x["show"]), sc["look"], "A single full-frame image, no borders, no text, no letters")
def plain_prompt(sc, o): return _join(style_text(o) or "beautiful cinematic scenery", f"Scenic, peaceful background about {sc['title']}", "No people, no text")
def clip_prompt(sc, x, o, still):
    b = x.get("beats") or []
    if len(b) > 1:   # one order, several shots: the free queue is counted in orders
        t = [f"{'Shot 1' if not k else f'Cut to shot {k + 1}'}, {round(y['from'])} to {round(y['to'])} seconds: {y['show'].rstrip('. ')}. {y['move'].rstrip('. ')}. Camera: {y['camera'].rstrip('. ')}" for k, y in enumerate(b)]
        return _join(style_text(o), f"{len(b)} shots with clean cuts between them", *t, "The same characters, clothes and places in every shot", _who(sc, " ".join(y["show"] for y in b)), sc["look"],
                     "Smooth believable motion. Natural sound of the scenes only: nobody speaks, no music. No text, no subtitles")
    return _join(style_text(o), "" if still else x["show"], "" if still else _who(sc, x["show"]), x["move"] or "gentle natural movement in the scene", f"Camera: {x['camera']}", "" if still else sc["look"],
                 "One continuous take with no cuts, smooth believable motion, consistent characters. Natural sound of the scene only: nobody speaks, no music. No text, no subtitles")

def takes(sc, tl, most=12.3):
    """Groups neighbouring shots into as few orders of up to 12 seconds as possible, evenly filled."""
    c = tl["cuts"] + [tl["total"]]; n = len(sc["shots"]); best = [(0, 0.0, 0)] + [None] * n
    for j in range(1, n + 1):
        for i in range(j):
            d = c[j] - c[i]
            if best[i] and (d <= most or i == j - 1):
                q = (best[i][0] + 1, best[i][1] + d * d, i)
                if best[j] is None or q < best[j]: best[j] = q
    g, j = [], n
    while j: g.insert(0, (best[j][2], j)); j = best[j][2]
    r = []
    for i, j in g:
        x = sc["shots"][i:j]; r.append({**x[0], "say": " ".join(y["say"] for y in x if y["say"]), "beats": [{**y, "from": c[i + k] - c[i], "to": c[i + k + 1] - c[i]} for k, y in enumerate(x)]})
    return {**sc, "shots": r}, {"cuts": [c[i] for i, _ in g], "total": tl["total"]}
