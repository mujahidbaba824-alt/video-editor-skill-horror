"""Shared paths and helpers."""
import glob, json, os, shutil, subprocess, sys
from pathlib import Path

HOME = Path("E:/horror-video") if Path("E:/").exists() else Path.home() / "horror-video"
CACHE = HOME / "tmp"
OUT = Path("E:/fbi m") if Path("E:/").exists() else Path.home() / "Videos" / "Horror"      # finished videos
os.environ["TEMP"] = os.environ["TMP"] = str(CACHE)      # keep temporary files out of AppData
os.environ.setdefault("HF_HOME", str(HOME / "models"))
MUSIC = HOME / "music"
SFXDIR = HOME / "sfx"
FONTS = HOME / "fonts"
W, H, FPS, SR = 1920, 1080, 30, 48000
UA = {"User-Agent": "media-fetcher/1.0 (python-requests)"}
for d in (CACHE, MUSIC, SFXDIR, FONTS):
    d.mkdir(parents=True, exist_ok=True)
for s in (sys.stdout, sys.stderr):
    if hasattr(s, "reconfigure"):
        s.reconfigure(encoding="utf-8")


def tool(name):
    own = Path(f"C:/Tools/ffmpeg/bin/{name}.exe")  # outside AppData: avoids the bindflt.sys blue screen
    if own.exists():
        return str(own)
    p = shutil.which(name)
    if p:
        return p
    la = os.environ.get("LOCALAPPDATA", "")
    pats = [f"{la}/Microsoft/WinGet/Links/{name}.exe",
            f"{la}/Microsoft/WinGet/Packages/Gyan.FFmpeg*/**/{name}.exe",
            f"C:/Program Files/Blender Foundation/*/{name}.exe"]
    for pat in pats:
        hits = sorted(glob.glob(pat, recursive=True))
        if hits:
            return hits[-1]
    sys.exit(f"{name} not found. Run scripts/setup.ps1 first.")


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True)
    if r.returncode:
        sys.exit("FAILED: " + " ".join(map(str, cmd))[:400] + "\n" +
                 r.stderr.decode("utf-8", "replace")[-2500:])
    return r


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def save(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def read_audio(path, channels=1):
    import numpy as np
    r = run([tool("ffmpeg"), "-v", "error", "-i", path, "-f", "f32le",
             "-ac", channels, "-ar", SR, "-"])
    a = np.frombuffer(r.stdout, dtype=np.float32).copy()
    return a.reshape(-1, channels) if channels > 1 else a


def write_wav(path, a):
    import numpy as np, wave
    a = np.clip(a, -1, 1)
    ch = 1 if a.ndim == 1 else a.shape[1]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((a * 32767).astype("<i2").tobytes())


# Mood -> Kevin MacLeod tracks (incompetech.com, CC BY 4.0). A file of your own in HOME/music works with "track".
MOODS = {
    "calm": ["Long Note Four", "Lightless Dawn"],                  # normal life, nothing wrong yet
    "uneasy": ["Echoes of Time v2", "Lost Frontier"],              # the first odd detail
    "dread": ["Ossuary 6 - Air", "Dark Walk"],                     # alone, watched, waiting
    "horror": ["Unseen Horrors", "Gathering Darkness"],            # the threat is in the room
    "chase": ["Interloper", "Static Motion"],                      # running, fighting, breaking in
    "sad": ["Heartbreaking", "Sad Trio"],                          # grief, guilt
    "after": ["Dark Times", "Despair and Triumph"],                # police, what was learned, last words
}


def track_of(m):
    if "track" in m:
        return m["track"]
    if m.get("mood") not in MOODS:
        sys.exit(f'Unknown music mood {m.get("mood")}. Use: {", ".join(MOODS)}')
    return MOODS[m["mood"]][m.get("pick", 1) - 1]


# Card and end text by language of the voice. {n} is the number of the story.
SCREEN = {
    "en": ("STORY #{n}", "SUBSCRIBE"), "ur": ("کہانی نمبر {n}", "سبسکرائب کریں"), "fr": ("HISTOIRE N°{n}", "ABONNEZ-VOUS"), "de": ("GESCHICHTE {n}", "ABONNIEREN"),
    "es": ("HISTORIA N.º {n}", "SUSCRÍBETE"), "it": ("STORIA N.{n}", "ISCRIVITI"), "pt": ("HISTÓRIA {n}", "INSCREVA-SE"), "nl": ("VERHAAL {n}", "ABONNEER"),
    "hi": ("कहानी नंबर {n}", "सब्सक्राइब करें"), "ar": ("القصة {n}", "اشترك"), "tr": ("HİKÂYE {n}", "ABONE OL"), "ru": ("ИСТОРИЯ {n}", "ПОДПИШИСЬ"),
    "pl": ("HISTORIA {n}", "SUBSKRYBUJ"), "id": ("CERITA {n}", "SUBSCRIBE"), "sv": ("BERÄTTELSE {n}", "PRENUMERERA"), "ja": ("第{n}話", "チャンネル登録"),
}
DIGITS = {"ur": "۰۱۲۳۴۵۶۷۸۹", "ar": "٠١٢٣٤٥٦٧٨٩"}
SCRIPTS = {"ur": "ARABIC", "ar": "ARABIC", "fa": "ARABIC", "hi": "DEVANAGARI", "mr": "DEVANAGARI", "bn": "BENGALI", "ta": "TAMIL", "te": "TELUGU", "ru": "CYRILLIC", "uk": "CYRILLIC", "el": "GREEK", "ko": "HANGUL", "th": "THAI"}


def screen_text(lang, kind, n=1):
    if lang not in SCREEN: return ""
    num = "".join(DIGITS[lang][int(c)] for c in str(n)) if lang in DIGITS else str(n)
    return SCREEN[lang][kind == "end"].format(n=num)


def right_script(text, lang):
    """False when a text is clearly written in the script of another language."""
    import unicodedata
    names = [unicodedata.name(c, "") for c in text if c.isalpha()]
    if not names or lang in ("ja", "zh"): return True
    want = SCRIPTS.get(lang, "LATIN"); return sum(want in n for n in names) >= .5 * len(names)
