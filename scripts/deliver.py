"""Join the parts and deliver:  deliver.py --project DIR --title "Video title" [--out "E:/fbi m"]

Writes <out>/<title>/<title>.mp4 and Description.txt (text of DIR/description.txt plus the music credits). Nothing else goes there.
"""
import argparse, re, sys
from pathlib import Path
import numpy as np
from common import *
ap = argparse.ArgumentParser(); ap.add_argument("--project", required=True); ap.add_argument("--title", required=True); ap.add_argument("--out", default="E:/fbi m"); a = ap.parse_args()
P = Path(a.project); parts = [P / f"part_{x['part']:02d}" for x in load(P / "parts.json")]
miss = [d.name for d in parts if not (d / f"{d.name}.mp4").exists()]
if miss: sys.exit("Not rendered yet: " + ", ".join(miss))
if not (P / "description.txt").exists(): sys.exit("Write DIR/description.txt first.")
name = re.sub(r'[<>:"/\\|?*]', "", a.title).strip(" ."); O = Path(a.out) / name; O.mkdir(parents=True, exist_ok=True); mp4 = O / f"{name}.mp4"
(P / "list.txt").write_text("".join(f"file '{d.name}/{d.name}.mp4'\n" for d in parts), encoding="utf-8")
write_wav(P / "final.wav", np.concatenate([read_audio(d / "mix.wav", 2) for d in parts]))
run([tool("ffmpeg"), "-y", "-v", "error", "-f", "concat", "-safe", 0, "-i", P / "list.txt", "-i", P / "final.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", mp4])
tracks = sorted({track_of(m) for d in parts for m in load(d / "shots.json")["music"]}); own = [t for t in tracks if t not in sum(MOODS.values(), [])]
cred = "Music:\n" + "\n".join(f'"{t}" Kevin MacLeod (incompetech.com)' for t in tracks if t not in own) + "\nLicensed under Creative Commons: By Attribution 4.0 License\nhttps://creativecommons.org/licenses/by/4.0/\n"
(O / "Description.txt").write_text((P / "description.txt").read_text(encoding="utf-8").strip() + "\n\n" + cred, encoding="utf-8")
def dur(f): return float(run([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).stdout)
want, got = sum(x["duration"] for x in load(P / "parts.json")), dur(mp4)
print("DONE", mp4, f"{got:.1f} s, parts add up to {want:.1f} s", "OK" if abs(want - got) < .5 else "LENGTH IS WRONG"); [print("Add a credit for your own track:", t) for t in own]
