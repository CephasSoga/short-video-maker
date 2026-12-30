import os, sys, json, logging
APP = "Short Video Maker"
HERE = os.path.dirname(os.path.abspath(__file__))
WIN = sys.platform == "win32"

class Friendly(Exception):
    """An error the user is told about: a sentence from i18n.py, by its name."""
    def __init__(s, key, /, **kw): super().__init__(key); s.key, s.kw = key, kw

class Cancelled(Exception):
    pass

def data_dir():
    base = os.environ.get("SVM_DATA") or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local/share"), "ShortVideoMakerData")
    os.makedirs(base, exist_ok=True)
    return base

def videos_dir():
    if os.environ.get("SVM_VIDEOS"):
        d = os.environ["SVM_VIDEOS"]
    else:
        root = None
        if WIN:
            try:  # the real Videos folder, even if OneDrive moved it
                import ctypes, uuid
                g = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID("{18989B1D-99B5-455B-841C-AB7C74E4DDFC}").bytes_le)
                p = ctypes.c_wchar_p()
                if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
                    root = p.value
            except Exception:
                logging.exception("videos folder")
        d = os.path.join(root or os.path.join(os.path.expanduser("~"), "Videos"), APP)
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = os.path.join(data_dir(), "videos"); os.makedirs(d, exist_ok=True)
    return d

def models_dir():
    return os.environ.get("SVM_MODELS") or os.path.join(os.path.dirname(HERE), "models")

def ffmpeg():
    if os.environ.get("SVM_FFMPEG"):
        return os.environ["SVM_FFMPEG"]
    p = os.path.join(os.path.dirname(HERE), "ffmpeg", "ffmpeg.exe")
    if os.path.exists(p):
        return p
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def popen_flags():
    # no black console window, and lower priority so the PC stays usable
    return {"creationflags": 0x08000000 | 0x00004000} if WIN else {}

def load_json(p, default=None):
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default

def save_json(p, o):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)
