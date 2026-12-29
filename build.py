"""Builds "dist/Short Video Maker Setup.exe" on Linux. Needs: python3, pip, nsis, gcc-mingw-w64-x86-64."""
import glob, hashlib, os, re, shutil, subprocess, sys, tarfile, urllib.request, zipfile
os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs("dl", exist_ok=True)
FILES = {
 "py.nupkg": ("https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg", "0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8"),
 "kokoro.tar.bz2": ("https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2", "986f8279096a8feeba7debbb229c9d878cb52caed46ad53279b2a0557bf121d7"),
 "depth.onnx": ("https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/depth_anything_v2_vits.onnx", "d2b11a11c1d4a12b47608fa65a17ee9a4c605b55ee1730c8e3b526304f2562be")}
# sherpa-onnx must stay on 1.12: version 2 silently skips words it does not know
WHEELS = ["numpy==1.26.4", "pillow==13.0.0", "onnxruntime==1.32.0", "sherpa-onnx==1.12.29", "sherpa-onnx-core==1.12.29", "certifi==2026.11.20", "imageio-ffmpeg==0.8.2", "msvc-runtime==14.51.36231"]
for n, (u, h) in FILES.items():
    p = "dl/" + n
    if not os.path.exists(p): print("downloading", n, flush=True); urllib.request.urlretrieve(u, p)
    got = hashlib.sha256(open(p, "rb").read()).hexdigest()
    if got != h: sys.exit(f"{n}: checksum is {got}, expected {h}")
subprocess.check_call([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--platform", "win_amd64", "--python-version", "3.12", "--only-binary=:all:", "-d", "dl/whl", *WHEELS])
if os.path.exists("stage2"): shutil.rmtree("stage2")
SP = "stage2/python/Lib/site-packages"
with zipfile.ZipFile("dl/py.nupkg") as z:
    skip = re.compile(r"tools/(include|libs|Lib/(site-packages|test|idlelib|tkinter|turtledemo|ensurepip))/")
    for i in z.namelist():
        if i.startswith("tools/") and not i.endswith("/") and not skip.match(i):
            o = "stage2/python/" + i[6:]; os.makedirs(os.path.dirname(o), exist_ok=True); open(o, "wb").write(z.read(i))
os.makedirs(SP)
drop = re.compile(r"(onnxruntime/(transformers|quantization|tools)/|.*/tests/|imageio_ffmpeg|[^/]*\.data/|msvc_runtime\.)")
for w in glob.glob("dl/whl/*.whl"):
    with zipfile.ZipFile(w) as z:
        for i in z.namelist():
            b = os.path.basename(i)
            if "msvc_runtime" in w and re.search(r"\.data/data/(msvcp140|msvcp140_1|msvcp140_2|msvcp140_atomic_wait|vcruntime140_threads|concrt140)\.dll$", i): open("stage2/python/" + b, "wb").write(z.read(i))
            elif re.search(r"binaries/ffmpeg.*\.exe$", i): os.makedirs("stage2/ffmpeg"); open("stage2/ffmpeg/ffmpeg.exe", "wb").write(z.read(i))
            elif not drop.match(i): z.extract(i, SP)
os.makedirs("stage2/models/kokoro"); shutil.copy("dl/depth.onnx", "stage2/models/")
with tarfile.open("dl/kokoro.tar.bz2") as t:
    for m in t.getmembers():
        r = m.name.split("/", 1)[-1]
        if m.isfile() and (r in ("LICENSE", "model.int8.onnx", "voices.bin", "tokens.txt", "lexicon-us-en.txt", "lexicon-gb-en.txt") or r.startswith("espeak-ng-data/")):
            m.name = r; t.extract(m, "stage2/models/kokoro", filter="data")
subprocess.check_call("x86_64-w64-mingw32-gcc -O3 -ffast-math -shared -static-libgcc -o app/warp.dll app/warp.c".split())
os.makedirs("dist", exist_ok=True)
subprocess.check_call(["makensis", "-V2", "installer.nsi"], env={"PATH": "/usr/bin:/bin", "HOME": "/tmp", "LANG": "C.UTF-8"})   # NSIS crashes when the environment is very large
print("built", os.path.getsize("dist/Short Video Maker Setup.exe"))
