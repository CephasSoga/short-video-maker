"""Narration. Runs as its own process: python voice.py job.json"""
import json, os, sys, wave
import numpy as np
VOICES = {   # names are in ui/text.js
 "en": [("woman_warm", 3), ("woman_bright", 2), ("man_calm", 16), ("man_deep", 14), ("woman_uk", 21), ("man_uk", 26)],
 "es": [("woman", 28), ("man", 29)], "fr": [("woman", 30)], "it": [("woman", 35), ("man", 36)], "pt": [("woman", 42), ("man", 43)]}
ESPEAK = {"es": "es", "fr": "fr", "it": "it", "pt": "pt-br"}

def trim(x, sr):
    e = np.convolve(np.abs(x), np.ones(240) / 240, "same"); on = np.nonzero(e > .008)[0]
    if len(on) == 0: return x
    return x[max(0, on[0] - int(.03 * sr)): on[-1] + int(.07 * sr)]

def main(job):
    import sherpa_onnx as so
    j = json.load(open(job, encoding="utf-8")); os.chdir(os.path.join(j["models"], "kokoro")); k = "."   # relative paths: the speech engine cannot open folders with accents in their name
    kc = so.OfflineTtsKokoroModelConfig(model=f"{k}/model.int8.onnx", voices=f"{k}/voices.bin", tokens=f"{k}/tokens.txt", data_dir=f"{k}/espeak-ng-data",
        lexicon=(f"{k}/lexicon-gb-en.txt" if 20 <= j["sid"] <= 27 else f"{k}/lexicon-us-en.txt"), lang=ESPEAK.get(j["lang"], ""))
    tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(kokoro=kc, num_threads=max(1, min(6, (os.cpu_count() or 2) - 1))), max_num_sentences=1))
    for i, p in enumerate(j["phrases"]):
        a = tts.generate(p["text"], sid=j["sid"], speed=j["speed"])
        x = np.asarray(a.samples, dtype=np.float32)
        if len(x) < 1000: raise SystemExit("empty speech for: " + p["text"])
        x = trim(x, a.sample_rate)
        with wave.open(p["out"], "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(a.sample_rate)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        print("done", i, flush=True)

if __name__ == "__main__":
    main(sys.argv[1])
