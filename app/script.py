"""Turns the user's idea into scenes: what is said and what is shown."""
import json, logging, re
import net
from common import Friendly

STYLES = {
 "auto": ("Match my idea", ""),
 "real": ("Realistic photo", "photorealistic photograph, natural light, sharp detail, 35mm lens"),
 "cinema": ("Movie look", "cinematic film still, dramatic lighting, shallow depth of field, rich color grading, anamorphic"),
 "cartoon3d": ("3D cartoon", "3D animated family film render, soft rounded characters, warm global illumination, vivid colors"),
 "anime": ("Anime", "anime illustration, clean line art, expressive, luminous painted background"),
 "comic": ("Comic book", "comic book panel art, bold ink outlines, halftone dots, dynamic angle, saturated colors"),
 "water": ("Watercolor", "delicate watercolor painting, visible paper texture, soft bleeding pigments"),
 "oil": ("Oil painting", "classical oil painting, visible brush strokes, rich chiaroscuro"),
 "clay": ("Clay", "stop-motion clay model scene, handmade plasticine texture, miniature set, studio lighting"),
 "pixel": ("Pixel art", "detailed 16-bit pixel art scene, limited palette"),
 "paper": ("Paper cut-out", "layered paper cut-out diorama, soft shadows between layers, craft texture"),
 "neon": ("Neon future", "futuristic neon-lit scene, rain reflections, magenta and cyan glow, atmospheric haze"),
 "retro": ("Vintage film", "1970s vintage film photo, faded warm colors, film grain, light leaks"),
 "flat": ("Flat graphic", "minimal flat vector illustration, simple geometric shapes, bold limited palette"),
 "dark": ("Dark fantasy", "dark fantasy concept art, moody fog, intricate detail, moonlit"),
}
LANGS = {"en": "English", "es": "Spanish", "fr": "French", "it": "Italian", "pt": "Brazilian Portuguese"}
WPS = {"en": 2.65, "es": 2.6, "fr": 2.7, "it": 2.5, "pt": 2.5}   # spoken words per second

def n_scenes(secs): return max(3, round(secs / 5.5))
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
    return custom or STYLES.get(o.get("style"), STYLES["auto"])[1]

def write(o, wait):
    secs, lang = o["seconds"], o["lang"]
    n, total = n_scenes(secs), int(secs * WPS[lang] * .93)
    st = style_text(o) or "choose the visual style that best fits the idea"
    sysm = ("You write short vertical social media videos. Reply with one JSON object only, no other text. Keys: "
            '"title" (max 6 words), "look" (one sentence in English fixing the art style, palette and the exact appearance of any recurring character, so every picture matches), '
            '"scenes" (array of objects with "say" and "show"), "caption" (one catchy sentence to post with the video), "hashtags" (array of 5 strings). '
            '"say" is the exact words the narrator speaks: natural, plain, no emojis, no stage directions. '
            '"show" describes in English, in under 35 words, one still picture for that moment: subject, action, setting, framing. Never ask for text, letters or logos in a picture. '
            "The first scene must hook the viewer in its first few words. The last scene must land the ending. Do not invent statistics, quotes or claims about real people.")
    user = (f"Idea: {o['prompt']}\n\nVisual style: {st}\nLanguage of title, say, caption and hashtags: {LANGS[lang]}\n"
            f"Exactly {n} scenes. All the \"say\" text together must be {int(total*.93)} to {total} words, so about {max(5, total//n)} words per scene.")
    msgs = [{"role": "system", "content": sysm}, {"role": "user", "content": user}]
    last = best = None
    for _ in range(3):
        try:
            raw = net.chat(msgs, wait); j = _json(raw)
            sc = [{"say": _clean(s["say"]), "show": _clean(s["show"])} for s in j["scenes"] if _clean(s.get("say", ""))]
            if len(sc) < 2 or any(not s["show"] for s in sc): raise ValueError("incomplete script")
            while len(sc) > 3 and words(" ".join(s["say"] for s in sc)) > total * 1.12:
                sc.pop(-2)      # keep the hook and the ending
            got = words(" ".join(s["say"] for s in sc))
            r = {"title": _clean(j.get("title") or "")[:60] or o["prompt"][:40], "look": _clean(j.get("look") or ""), "scenes": sc,
                 "caption": str(j.get("caption") or "").strip()[:400], "hashtags": [("#" + re.sub(r"\W", "", str(h))) for h in (j.get("hashtags") or [])][:8]}
            if best is None or got > best[0]: best = (got, r)
            if got >= total * .78: return r
            logging.warning("script has %d of %d words, asking for more", got, total)
            msgs = msgs[:2] + [{"role": "assistant", "content": raw[-6000:]}, {"role": "user", "content":
                f"That is only {got} spoken words, which is too short. Keep the story and the {n} scenes, but make every \"say\" two full sentences or one long one, about {max(8, round(total * 1.1 / n))} words each, with more detail and feeling. Reply with the whole JSON object again."}]
        except net.Http as e:
            last = e; break
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            last = e; logging.warning("script reply unusable: %r", e)
    if best and best[0] >= max(12, total * .35): return best[1]   # a little short is still a video; the pauses are spread out later
    logging.error("script failed: %r", last)
    if isinstance(last, net.Http) and last.code == 0:
        raise Friendly("Could not reach the free script-writing service. Check the internet connection and press “Try again”.")
    if isinstance(last, net.Http) and last.code == 402 and (last.retry or 0) > 600:
        raise Friendly("This internet connection has used up today’s free script writing. It comes back at midnight UTC. Until then, choose “Say my exact words” and type what the voice should say, or add the free key in Settings.")
    raise Friendly("The free script-writing service is busy right now. Press “Try again” in a few minutes, or choose “Say my exact words” and type what the voice should say.")

def split_own(text, secs_hint=None):
    """The user's exact words, cut into scenes at sentence ends."""
    text = _clean(text.replace("\n", " \n "))
    sents = [s.strip() for s in re.findall(r"[^.!?…]+[.!?…]*[\"”’)]*", text) if re.search(r"\w", s)]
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
    if not lines: raise Friendly("Type the words you want the voice to say first.")
    est = words(o["prompt"]) / WPS[o["lang"]]
    if est > 68: raise Friendly(f"That is about {round(est)} seconds of talking. The limit is 60, so please shorten it to about {int(58*WPS[o['lang']])} words.")
    r = {"title": " ".join(lines[0].split()[:6]).strip(" .,!?"), "look": "", "scenes": [{"say": l, "show": l} for l in lines], "caption": "", "hashtags": []}
    if o.get("style") == "words": return r
    msgs = [{"role": "system", "content": "Reply with one JSON object only. Keys: \"title\" (max 6 words), \"look\" (one English sentence fixing art style, palette and recurring characters), \"show\" (array of strings: for each numbered line, one still picture described in English in under 35 words; no text or logos in pictures), \"caption\" (one sentence to post with the video), \"hashtags\" (array of 5 strings)."},
            {"role": "user", "content": f"Visual style: {style_text(o) or 'whatever fits best'}\nLanguage of title, caption, hashtags: {LANGS[o['lang']]}\n" + "\n".join(f"{i+1}. {l}" for i, l in enumerate(lines))}]
    try:
        j = _json(net.chat(msgs, wait))
        if len(j["show"]) == len(lines):
            for s, d in zip(r["scenes"], j["show"]): s["show"] = _clean(d) or s["say"]
        r.update(look=_clean(j.get("look") or ""), title=_clean(j.get("title") or "")[:60] or r["title"], caption=str(j.get("caption") or "").strip()[:400],
                 hashtags=[("#" + re.sub(r"\W", "", str(h))) for h in (j.get("hashtags") or [])][:8])
    except Exception as e:   # not essential: the words themselves describe the pictures
        logging.warning("picture ideas failed, using the words: %r", e)
    return r

def make(o, wait):
    if o.get("style") == "words" or o.get("own"): return own_words({**o}, wait)
    return write(o, wait)

def picture_prompt(sc, look, o):
    st = style_text(o)
    return ". ".join(x.rstrip(". ") for x in (st, sc["show"], look) if x) + ". No text, no letters."
