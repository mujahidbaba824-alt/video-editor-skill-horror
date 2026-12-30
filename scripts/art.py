"""Draw the pictures on this computer's graphics card (FLUX.2 klein 4B, Apache 2.0, free).

  art.py cast   --project DIR                       model sheets and places from story.json
  art.py part   --project DIR --part N [--only id,id]   every shot of a part, with its layers and poses
  art.py sheet  --project DIR [--part N]            one contact sheet to look at
  add --redo to draw again with a new seed

A picture that exists is kept, so an interrupted run continues where it stopped.
"""
import argparse, gc, hashlib, os, sys, time
from pathlib import Path
import numpy as np
from common import *

MODEL = HOME / "models" / "klein"
AW, AH = 1344, 768
STYLE = ("Frame from an adult 2D animated TV cartoon, limited cutout animation. Clean even black ink outlines around every shape, flat cel colours, "
         "one hard-edged shadow tone. "
         "Painted flat background with thin ink lines and a few scratch marks on the walls. No text, no letters, no logo, no watermark, no border.")

PEOPLE = "Realistic adult body proportions seven heads tall, small slim oval heads, small irises in white eyes, heavy eyelids, plain simplified hands."
OBJECTS = "Nobody in the picture, only the place and the objects, all of them plain and lifeless."      # words about eyes would put eyes on door handles


# ---------- model ----------
def embed(prompts):
    """Text to numbers on the processor, stored on disk, so the 8 GB card is free for drawing."""
    import torch
    d = CACHE / "embeds"; d.mkdir(exist_ok=True); f = {p: d / (hashlib.sha1(p.encode()).hexdigest() + ".pt") for p in prompts}
    todo = [p for p in f if not f[p].exists()]
    if todo:
        from diffusers import Flux2KleinPipeline
        pipe = Flux2KleinPipeline.from_pretrained(str(MODEL), transformer=None, vae=None, torch_dtype=torch.bfloat16, local_files_only=True); t = time.time()
        for p in todo:
            with torch.inference_mode(): e = pipe.encode_prompt(p, device="cpu")[0]
            torch.save(e, f[p])
        print(f"{len(todo)} prompts read in {time.time() - t:.0f} s", flush=True); del pipe; gc.collect()
    return {p: torch.load(f[p]) for p in f}


def wait_for_card(need=6000):
    """A game or another program may hold the graphics memory. Wait for it, never close it."""
    said = False
    while True:
        free = int(run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"]).stdout.split()[0])
        if free >= need: return
        if not said: print(f"WAITING: only {free} MB of graphics memory is free, {need} needed. Another program (a game?) is using it.", flush=True); said = True
        time.sleep(20)


class Painter:
    def __init__(s):
        import torch
        from diffusers import Flux2KleinPipeline, Flux2Transformer2DModel
        s.t = torch; tr = Flux2Transformer2DModel.from_pretrained(str(MODEL / "transformer"), torch_dtype=torch.bfloat16, local_files_only=True)
        tr.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=torch.bfloat16)      # 8 bit storage: 4 GB instead of 8
        s.p = Flux2KleinPipeline.from_pretrained(str(MODEL), transformer=tr, text_encoder=None, tokenizer=None, torch_dtype=torch.bfloat16, local_files_only=True).to("cuda")
        s.p.set_progress_bar_config(disable=True); s.p.vae.enable_tiling()

    def draw(s, e, out, refs=(), seed=1, size=(AW, AH), small=False):
        from PIL import Image
        t = time.time(); im = [Image.open(r).convert("RGB") if isinstance(r, (str, Path)) else r for r in refs]
        if small: im = [x.resize((896, 512), Image.LANCZOS) for x in im]
        with s.t.inference_mode():
            r = s.p(image=im or None, prompt_embeds=e.to("cuda", s.t.bfloat16), width=size[0], height=size[1], num_inference_steps=4, guidance_scale=1.0, generator=s.t.Generator("cpu").manual_seed(seed)).images[0]
        Path(out).parent.mkdir(parents=True, exist_ok=True); r.save(out); print(f"{Path(out).name} {time.time() - t:.1f} s", flush=True); return r


# ---------- layers ----------
_net = None
def matte(path):
    """Soft cut-out of the foreground, 0-255."""
    global _net
    import cv2, onnxruntime as ort
    if _net is None: _net = ort.InferenceSession(str(HOME / "models/birefnet-lite.onnx"), providers=["CPUExecutionProvider"])
    im = cv2.imdecode(np.fromfile(str(path), np.uint8), 1); x = cv2.resize(im, (1024, 1024))[..., ::-1].astype(np.float32) / 255
    x = ((x - [.485, .456, .406]) / [.229, .224, .225]).astype(np.float32).transpose(2, 0, 1)[None]; y = _net.run(None, {_net.get_inputs()[0].name: x})[0].squeeze(); y = 1 / (1 + np.exp(-y)) if y.min() < 0 or y.max() > 1 else y
    return cv2.resize((y * 255).astype(np.uint8), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC)


def rd(p):
    import cv2
    return cv2.imdecode(np.fromfile(str(p), np.uint8), 1)


def wr(p, im):
    import cv2
    cv2.imencode(".png", im)[1].tofile(str(p))


def changed(a, b, thr=26):
    import cv2
    d = cv2.absdiff(cv2.GaussianBlur(a, (7, 7), 0), cv2.GaussianBlur(b, (7, 7), 0)).max(2); return (d > thr).astype(np.uint8)


def figure_mask(pic, plate):
    """The figure = what the cut-out finds AND what is different from the empty room. In a close view the drawing model
    often leaves hair or a face behind in the empty room; then most of the cut-out still changed and all of it is the figure."""
    import cv2
    m = matte(pic); d = cv2.dilate(cv2.morphologyEx(changed(rd(pic), plate), cv2.MORPH_CLOSE, np.ones((25, 25))), np.ones((9, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats((m > 40).astype(np.uint8)); out = np.zeros_like(m)
    for k in range(1, n):
        if st[k, 4] < 400: continue
        w = lab == k; w = cv2.dilate(w.astype(np.uint8), np.ones((5, 5))) > 0; part = (d[lab == k] > 0).mean(); out = np.maximum(out, np.where(w, m if part > .5 else m * (d > 0), 0))
    return out.astype(np.uint8)


def empty_room(base, plate, m):
    """The room without the figure: the redrawn picture only behind the figure, and a fill where the figure was left standing."""
    import cv2
    far = cv2.dilate((m > 20).astype(np.uint8), np.ones((31, 31))); left = cv2.morphologyEx(((m > 60) & (changed(base, plate, 14) == 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((15, 15)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(left); h, w = far.shape; hole = np.isin(lab, [k for k in range(1, n) if st[k, 4] > h * w * .002]).astype(np.uint8)
    if hole.any():
        q = 4; hole = cv2.dilate(hole, np.ones((61, 61))) & far; x = cv2.resize(plate, (w // q, h // q), interpolation=cv2.INTER_AREA)
        fill = cv2.GaussianBlur(cv2.resize(cv2.inpaint(x, cv2.resize(hole, (w // q, h // q), interpolation=cv2.INTER_NEAREST), 6, cv2.INPAINT_TELEA), (w, h), interpolation=cv2.INTER_CUBIC), (15, 15), 0)
        k = cv2.GaussianBlur(hole * 255, (21, 21), 0)[..., None] / 255.; plate = (plate * (1 - k) + fill * k).astype(np.uint8)
    s = cv2.GaussianBlur(far * 255, (31, 31), 0)[..., None] / 255.; return (base * (1 - s) + plate * s).astype(np.uint8)


def face_patch(base, edit, fig):
    """Keep only the spot that changed (mouth or eyes) and drop the rest. None if the edit moved the whole picture."""
    import cv2
    h, w = base.shape[:2]; d = changed(base, edit, 52) * (fig > 100); d = cv2.morphologyEx(cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones((3, 3))), cv2.MORPH_CLOSE, np.ones((13, 13)))
    n, lab, st, ce = cv2.connectedComponentsWithStats(d); m = np.zeros((h, w), np.uint8)
    for i in range(1, n):
        if h * w * .00005 < st[i, 4] < h * w * .03: m[lab == i] = 255
    if not m.any() or (m > 0).mean() > .06: return None
    return cv2.GaussianBlur(cv2.dilate(m, np.ones((9, 9))), (9, 9), 0)


# ---------- jobs ----------
def story_of(P, D):
    S = load(P / "story.json"); st = {x["n"]: x for x in S["stories"]}; J = load(D / "shots.json"); cur = J.get("story", 1); out = []
    for sh in J["shots"]:
        if sh.get("type") == "card": cur = sh["story"]
        elif not sh.get("type"): out.append((sh, st[cur]))
    return out


def run_jobs(jobs, redo=0):
    jobs = [j for j in jobs if redo or not Path(j["out"]).exists()]
    if not jobs: return
    wait_for_card(); E = embed(sorted({j["prompt"] for j in jobs})); pt = Painter()
    for j in jobs: pt.draw(E[j["prompt"]], j["out"], j.get("refs", ()), j.get("seed", 1) + redo * 1000 + (int(time.time()) % 997 if redo else 0), j.get("size", (AW, AH)), j.get("small"))
    del pt; gc.collect(); import torch; torch.cuda.empty_cache()


def cast(a):
    P = Path(a.project); jobs = []
    for s in load(P / "story.json")["stories"]:
        lk = s["look"]["prompt"]
        for k, v in s["cast"].items():
            if a.only and k not in a.only.split(","): continue
            jobs.append(dict(prompt=f"{STYLE} {PEOPLE} Character model sheet on a plain flat light grey background: the same person shown twice side by side, left a full body standing front view, right a large head and shoulders portrait, neutral face. {v}", out=P / f"art/s{s['n']}_{k}.png", seed=s["n"] * 10 + len(jobs)))
        for k, v in s.get("places", {}).items():
            if a.only and k not in a.only.split(","): continue
            jobs.append(dict(prompt=f"{STYLE} {OBJECTS} {v} {lk}", out=P / f"art/s{s['n']}_place_{k}.png", seed=s["n"] * 10 + len(jobs)))
    run_jobs(jobs, a.redo); print("DONE cast")


def part(a):
    P = Path(a.project); D = P / f"part_{a.part:02d}"; A = D / "art"; A.mkdir(parents=True, exist_ok=True)
    L = [(sh, st) for sh, st in story_of(P, D) if not a.only or sh["id"] in a.only.split(",")]
    if a.redo:
        for sh, _ in L:
            for f in A.glob(sh["id"] + ".*png"): f.unlink()
            (A / f"{sh['id']}.png").unlink(missing_ok=True)
    one, two = [], []
    for n, (sh, st) in enumerate(L):
        i, who, pl = sh["id"], sh.get("cast", []), sh.get("place"); refs = [P / f"art/s{st['n']}_{c}.png" for c in who] + ([P / f"art/s{st['n']}_place_{pl}.png"] if pl else []); base = A / f"{i}.png"
        miss = [str(r) for r in refs if not r.exists()]
        if miss: sys.exit("Draw the cast and places first: " + ", ".join(miss))
        say = " ".join(f"{c.capitalize()} is the person on the model sheet in image {k + 1}, same face, hair and clothes: {st['cast'][c]}" for k, c in enumerate(who)) + (f" The place is the one in image {len(refs)}, seen from the camera position described." if pl else "")
        sd = sh.get("seed", st["n"] * 100 + int(hashlib.sha1(i.encode()).hexdigest(), 16) % 90)
        one.append(dict(prompt=f"{STYLE} {PEOPLE if who or sh.get('people') else OBJECTS} {sh['scene']} {say} {st['look']['prompt']}", out=base, refs=refs, small=True, seed=sd))
        keep = " Keep everything else exactly the same: same line art, same colours, same framing, same position."
        ed = lambda k, p: two.append(dict(prompt=p + keep, out=A / f"{i}.{k}.png", refs=[base], seed=sd))
        flat = sh.get("flat") or not who
        if not flat:
            ed("raw", "Remove all people from this picture and show the empty background behind them." + (" Remove also " + sh["remove"] + "." if sh.get("remove") else ""))
            if sh.get("faces", True): ed("blink", "The people in this picture have their eyes closed, eyelids drawn as a curved line.")
            if sh.get("talk"): ed("talk", f"{(sh.get('speaker') or who[0]).capitalize()} is talking, the mouth is open showing teeth.")
        for k, q in enumerate(sh.get("states", [])): ed(f"s{k + 1}", q["edit"])
    run_jobs(one, 0); run_jobs(two, 0)
    for sh, st in L:                                   # layers
        i = sh["id"]; pl, raw = A / f"{i}.plate.png", A / f"{i}.raw.png"
        if not raw.exists() or (A / f"{i}.mask.png").exists(): continue
        plate = rd(raw); base = rd(A / f"{i}.png"); m = figure_mask(A / f"{i}.png", plate)
        if (m > 128).mean() < .004: print(f"{i}: no figure found, shown as a flat picture"); continue
        wr(pl, empty_room(base, plate, m)); plate = rd(pl)
        for k in range(len(sh.get("states", []))): wr(A / f"{i}.s{k + 1}.mask.png", figure_mask(A / f"{i}.s{k + 1}.png", plate))
        for k in ("blink", "talk"):
            f = A / f"{i}.{k}.png"
            if f.exists():
                q = face_patch(base, rd(f), m)
                if q is None: print(f"{i}: {k} not usable, left out"); f.unlink()
                else: wr(A / f"{i}.{k}.mask.png", q)
        wr(A / f"{i}.mask.png", m)                     # last: its presence says that this shot is finished
    print("DONE part", a.part)


def sheet(a):
    import cv2
    P = Path(a.project); fs = sorted((P / "art").glob("*.png")) if not a.part else [P / f"part_{a.part:02d}/art/{sh['id']}{k}.png" for sh, _ in story_of(P, P / f"part_{a.part:02d}") for k in (["", ".plate", ".talk", ".blink"] + [f".s{n + 1}" for n in range(len(sh.get("states", [])))] if a.layers else [""])]
    ims = []
    for f in fs:
        if f.exists(): x = cv2.resize(rd(f), (480, 274), interpolation=cv2.INTER_AREA); cv2.putText(x, f.stem, (6, 22), 0, .65, (0, 0, 0), 4); cv2.putText(x, f.stem, (6, 22), 0, .65, (0, 255, 255), 2); ims.append(x)
    ims += [np.zeros_like(ims[0])] * (-len(ims) % 4); o = P / ("art_sheet.jpg" if not a.part else f"part_{a.part:02d}/art_sheet.jpg"); cv2.imencode(".jpg", np.vstack([np.hstack(ims[k:k + 4]) for k in range(0, len(ims), 4)]))[1].tofile(str(o)); print(o)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["cast", "part", "sheet"]); ap.add_argument("--project", required=True); ap.add_argument("--part", type=int)
    ap.add_argument("--only"); ap.add_argument("--redo", action="store_true"); ap.add_argument("--layers", action="store_true"); a = ap.parse_args(); a.redo = int(a.redo)
    dict(cast=cast, part=part, sheet=sheet)[a.cmd](a)
