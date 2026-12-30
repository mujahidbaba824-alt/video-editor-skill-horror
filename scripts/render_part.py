"""Animate one part from its pictures:  render_part.py --project DIR --part N [--check | --preview | --audio-only]

Pictures come from art.py. This script adds the movement (camera, breathing, blinking, talking, changing pose),
weather, light, colour, text, music and effects. The format of shots.json is in references/shots.md.
"""
import argparse, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw
import sfx as SX
from common import *
from lettering import draw, joined, rtl

MOVES = {"push": (0, 0, 1), "pull": (0, 0, -1), "left": (-1, 0, .25), "right": (1, 0, .25), "up": (0, -1, .25), "down": (0, 1, .25), "still": (0, 0, .15)}
FX = {"snow", "blizzard", "rain", "dust", "fog", "embers"}
LIGHTS = {"flicker", "police", "tv", "lightning", "red", "headlights", "candle"}
ease = lambda x: x * x * (3 - 2 * x)


# ---------- text ----------
def block(text, size, width, align="center", **k): return draw(text, size, width, align, **k)


def paste(fr, im, x, y, a=1.0):
    im = np.asarray(im) if not isinstance(im, np.ndarray) else im; h, w = im.shape[:2]; x, y = int(x), int(y)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or a <= 0: return
    s = im[y0 - y:y1 - y, x0 - x:x1 - x]; al = s[:, :, 3:].astype(np.float32) / 255 * a
    fr[y0:y1, x0:x1] = (fr[y0:y1, x0:x1] * (1 - al) + s[:, :, 2::-1] * al).astype(np.uint8)      # fr is BGR


def card_frame(text, t, dur, lang, end=False):
    """White letters on black. Left-to-right text is typed letter by letter; joined scripts are wiped on."""
    fr = np.zeros((H, W, 3), np.uint8); im = card_img(text, lang, end); q = min(1, t / (.9 if not end else .7)); a = np.asarray(im)
    if joined(text): show = a.copy(); c = int(im.width * ease(q)); show[:, : im.width - c] = 0 if rtl(text) else show[:, : im.width - c]; show[:, c:] = 0 if not rtl(text) else show[:, c:]
    else: show = a.copy(); n = max(1, len(text)); show[:, int(im.width * min(1, int(q * n + 1) / n)):] = 0
    paste(fr, show, (W - im.width) // 2, (H - im.height) // 2 - (60 if end else 0), 1 if t < dur - .12 or end else 0)
    return fr


@lru_cache(8)
def card_img(text, lang, end):
    im = block(text, 170 if joined(text) else 150, W * .85, kind="card", lang=lang, fill=(170, 18, 26) if end else (255, 255, 255))
    if im.width > W * .8: im = im.resize((int(W * .8), int(im.height * W * .8 / im.width)), Image.LANCZOS)
    return im.rotate(8, expand=True, resample=Image.BICUBIC) if end else im


@lru_cache(64)
def label_img(text, lang): return block(text, 54, W * .5, align="right" if rtl(text) else "left", lang=lang, stroke=5)
@lru_cache(64)
def cap_img(text, lang): return block(text, 58, W * .78, lang=lang, stroke=6)


@lru_cache(64)
def bubble_img(text, lang, mine):
    b = block(text, 38, 400, align="right" if rtl(text) else "left", lang=lang, fill=(255, 255, 255) if mine else (235, 235, 238))
    im = Image.new("RGBA", (b.width + 48, b.height + 34)); ImageDraw.Draw(im).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 26, fill=(28, 116, 214, 255) if mine else (58, 58, 64, 255), outline=(10, 10, 12, 255), width=3)
    im.alpha_composite(b, (24, 14)); return im


def phone(fr, tx, t, lang):
    """A chat drawn over the scene. messages: [{"at": s, "text": "...", "me": false}]"""
    pw, ph = 560, 900; q = ease(min(1, t / .35)); x = int(W * tx.get("x", .68)) - pw // 2; y = int(H - ph * q + 30 + (1 - q) * 60) - 30 * int(q)
    im = Image.new("RGBA", (pw, ph)); d = ImageDraw.Draw(im); d.rounded_rectangle((0, 0, pw - 1, ph - 1), 56, fill=(14, 14, 18, 255), outline=(0, 0, 0, 255), width=6)
    d.rounded_rectangle((18, 18, pw - 19, ph - 19), 42, fill=(26, 26, 31, 255)); d.rectangle((18, 110, pw - 19, 113), fill=(60, 60, 66, 255))
    n = draw(tx.get("from", "…"), 38, lang=lang); im.alpha_composite(n, ((pw - n.width) // 2, 50)); by = 140
    for m in tx["messages"]:
        if t >= m["at"]:
            b = bubble_img(m["text"], lang, bool(m.get("me")))
            if by + b.height < ph - 30: im.alpha_composite(b, (pw - 40 - b.width if m.get("me") else 40, by)); by += b.height + 18
    paste(fr, im, x, y)


# ---------- picture ----------
def look(im, g):
    """Colour of the story. tint: one colour the whole story is washed in; strength 0-1; dark 0-1; contrast 1 = none."""
    x = im.astype(np.float32) / 255; k = g.get("strength", 0)
    if k:
        l = (x @ np.array([.114, .587, .299], np.float32))[..., None]; c = np.array(g.get("tint", [150, 110, 220])[::-1], np.float32) / 255
        duo = np.where(l < .5, 2 * l * c, 1 - 2 * (1 - l) * (1 - c)); x = x * (1 - k) + duo * k; x *= 1 - .3 * k * (1 - c / c.max())      # light skin takes the colour too
    x = (x - .5) * g.get("contrast", 1.05) + .5; d = g.get("dark", 0); x = x.clip(0, 1) ** (1 / (1 - d)) if d < 0 else x * (1 - d)      # lighter: lifts the middle, never burns the light parts
    return (x.clip(0, 1) * 255).astype(np.uint8)


def read(p, g=None):
    im = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_UNCHANGED)
    im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if im.shape[1] > W else cv2.INTER_CUBIC)
    return look(im, g) if g is not None and im.ndim == 3 else im


def tween(a, b, n=2):
    """Drawings between two poses, following the movement of the lines."""
    ga, gb = (cv2.resize(cv2.cvtColor(x[..., :3], cv2.COLOR_BGR2GRAY), (W // 3, H // 3)) for x in (a, b))
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); up = lambda f: cv2.resize(f, (W, H)) * 3
    f, r = up(dis.calc(ga, gb, None)), up(dis.calc(gb, ga, None)); gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); out = []
    for i in range(1, n + 1):
        q = ease(i / (n + 1)); A = cv2.remap(a, gx - f[..., 0] * q, gy - f[..., 1] * q, 1); B = cv2.remap(b, gx - r[..., 0] * (1 - q), gy - r[..., 1] * (1 - q), 1)
        out.append(A if q < .5 else B)      # no cross-fade: it would show two arms
    return out


class Scene:
    def __init__(s, sh, art, g, dur, voice, seed):
        s.sh, s.dur, s.voice = sh, dur, voice; s.rng = np.random.default_rng(seed); i = sh["id"]; p = lambda k: art / f"{i}{k}.png"
        s.states = sh.get("states", []); s.pics = [read(p(""), g)] + [read(p(f".s{n + 1}"), g) for n in range(len(s.states))]
        s.masks = [read(p(k)) for k in [".mask"] + [f".s{n + 1}.mask" for n in range(len(s.states))]] if p(".mask").exists() else None
        s.layered = s.masks is not None; s.plate = read(p(".plate"), g) if s.layered else None
        s.talk = (read(p(".talk"), g), read(p(".talk.mask"))) if p(".talk").exists() else None
        s.blink = (read(p(".blink"), g), read(p(".blink.mask"))) if p(".blink").exists() else None
        s.tw = {}; m = sh.get("camera", {}); m = {"move": m} if isinstance(m, str) else m; s.mv = MOVES[m.get("move", "push")]; s.amt = m.get("amount", 1); s.shake = m.get("shake", 0)
        s.blinks = []; t = s.rng.uniform(.7, 1.8)
        while t < dur: s.blinks.append(t); t += s.rng.uniform(2.2, 4.4)
        k = int(dur / 1.6) + 3; s.holds = s.rng.normal(0, 1, (k, 3)).clip(-1.6, 1.6)       # new small body position about every 1.6 s
        for n, q in enumerate(s.states):
            if s.layered:
                k = [np.dstack([s.pics[x], s.masks[x]]) for x in ((0 if "loop" in q else n), n + 1)]; s.tw[(0 if "loop" in q else n), n + 1] = tween(*k); s.tw[n + 1, 0] = s.tw[(0 if "loop" in q else n), n + 1][::-1]
        s.parts = {n: s.split(m) for n, m in enumerate(s.masks)} if s.layered else {}

    def split(s, m):
        """Each separate figure gets its own movement: a map of the figure number for every column."""
        n, lab, st, _ = cv2.connectedComponentsWithStats((m > 60).astype(np.uint8)); ok = [i for i in range(1, n) if st[i, 4] > W * H * .006]; res = []
        for j, i in enumerate(ok[:4]):
            x, y, w, h = st[i, :4]; res.append((m * (cv2.dilate((lab == i).astype(np.uint8), np.ones((5, 5))) > 0), y, y + h, j))
        return res or [(m, 0, H, 0)]

    def state(s, t):
        """Which pose is on screen: (picture, next picture, 0-1 between them)."""
        last, cur, since = 0, 0, 9
        for n, q in enumerate(s.states):
            if "loop" in q:                                   # moves between pose 0 and this one: waving, knocking, eating
                a, b = q.get("at", 0), q.get("to", s.dur)
                if a <= t < b: half = q["loop"] / 2; k = int((t - a) / half); return (0, n + 1, t - a - k * half) if k % 2 == 0 else (n + 1, 0, t - a - k * half)
            elif t >= q["at"]: last, cur, since = cur, n + 1, t - q["at"]
        return last, cur, since

    def picture(s, t):
        a, b, dt = s.state(t); n = 2; i = int(dt * FPS)
        if a != b and i < n and s.layered:                    # rooms change with a cut, figures move
            if (a, b) not in s.tw:
                stack = lambda k: np.dstack([s.pics[k], s.masks[k]])
                s.tw[a, b] = tween(stack(a), stack(b), n)
            x = s.tw[a, b][i]; return x[..., :3], [(x[..., 3], 0, H, 0)]
        im = s.pics[b]
        if b == 0:
            on = [s.blink] if s.blink and any(q <= t < q + .13 for q in s.blinks) else []
            if s.talk and any(x <= t < y for x, y in s.sh.get("talk", [])) and s.voice(t) > .25 and int(t * 7.5) % 2 == 0: on.append(s.talk)
            for pic, m in on: im = im.copy(); w = m > 0; al = m[w][:, None] / 255.; im[w] = (im[w] * (1 - al) + pic[w] * al).astype(np.uint8)
        return im, s.parts.get(b)

    def frame(s, t):
        im, parts = s.picture(t); q = t / s.dur; dx, dy, dz = s.mv; j = s.shake * 5 * np.array([np.sin(t * 23) + np.sin(t * 37), np.sin(t * 29 + 1) + np.sin(t * 41)])
        rate = .012 * s.dur ** .75 * s.amt                    # about 3-5 % for a normal shot
        def cam(depth):
            z = 1.045 + rate * depth * (q if dz >= 0 else 1 - q) * abs(dz); pan = W * rate * .8 * depth * (q - .5)
            return z, dx * pan + j[0] * depth, dy * pan * .6 + j[1] * depth
        def warp(src, depth, body=None):
            z, px, py = map(float, cam(depth)); u = (np.arange(W, dtype=np.float32) - W / 2) / z + W / 2 + px; u = u.astype(np.float32); v = (np.arange(H, dtype=np.float32) - H / 2) / z + H / 2 + py; v = v.astype(np.float32)
            if body is None: return cv2.remap(src, np.repeat(u[None], H, 0), np.repeat(v[:, None], W, 1), 1, borderMode=cv2.BORDER_REPLICATE)
            y0, y1, k = body; hgt = max(1, y1 - y0); up = ((y1 - v) / hgt).clip(0, 1); f = t / 1.6 + k * .37; i = int(f); e = ease(min(1, (f - i) / .45))
            ho = s.holds[(i + k) % len(s.holds)] * (1 - e) + s.holds[(i + 1 + k) % len(s.holds)] * e
            sway = (ho[0] * 9 + 2.5 * np.sin(t * 1.9 + k)) * up ** 2 * hgt / H; br = (np.sin(t * 2 * np.pi / 3.4 + k * 2) * 4 + ho[1] * 2.5) * up ** 1.2 * hgt / H
            return cv2.remap(src, (u[None] + sway[:, None]).astype(np.float32), np.repeat((v + br)[:, None].astype(np.float32), W, 1), 1, borderMode=cv2.BORDER_REPLICATE)
        if parts is None: return warp(im, 1)
        out = warp(s.plate, 1)
        for m, y0, y1, k in parts:
            a = cv2.merge([warp(m, 1.35, (y0, y1, k))] * 3); f = warp(im, 1.35, (y0, y1, k)); out = cv2.add(cv2.multiply(out, 255 - a, scale=1 / 255), cv2.multiply(f, a, scale=1 / 255))
        return out


# ---------- weather and light ----------
@lru_cache(8)
def drops(kind):
    r = np.random.default_rng(11); n = dict(snow=230, blizzard=620, rain=420, dust=70, embers=60)[kind]
    return r.uniform(0, 1, (n, 2)) * [W, H], r.uniform(.35, 1, n), r.uniform(0, 6.3, n)


@lru_cache(1)
def fogmap():
    r = np.random.default_rng(3); x = sum(cv2.resize(r.random((h, h * 4)).astype(np.float32), (W * 2, H), interpolation=cv2.INTER_CUBIC) * a for h, a in ((3, 1), (6, .5), (12, .25)))
    x = np.hstack([x, x[:, ::-1]]); x = (x - x.min()) / (x.max() - x.min()); return ((x - .4).clip(0) * 1.6 * np.linspace(.25, 1, H)[:, None]).astype(np.float32)


def weather(fr, kind, t):
    if kind == "fog":
        o = int(t * 38) % (W * 3); f = fogmap()[:, o:o + W]; a = cv2.merge([(f * 128).clip(0, 255).astype(np.uint8)] * 3); cv2.add(cv2.multiply(fr, 255 - a, scale=1 / 255), cv2.multiply(a, (.8, .78, .76, 0)), fr); return
    p, d, ph = drops(kind); vx, vy = dict(snow=(-28, 95), blizzard=(-620, 330), rain=(-150, 1750), dust=(9, -7), embers=(26, -80))[kind]
    x = (p[:, 0] + vx * t * d + 22 * np.sin(t * 1.3 + ph) * (kind != "rain")) % (W + 80) - 40; y = (p[:, 1] + vy * t * d) % (H + 80) - 40; ov = fr.copy(); S = 8
    col = dict(rain=(225, 215, 205), embers=(60, 140, 255)).get(kind, (250, 248, 245))
    for a, b, k in zip(x, y, d):
        P = (int(a * S), int(b * S))
        if kind == "rain": cv2.line(ov, P, (int((a - vx * .022 * k) * S), int((b - vy * .022 * k) * S)), col, 1 + (k > .8), cv2.LINE_AA, 3)
        elif kind == "blizzard": cv2.line(ov, P, (int((a + 16 * k) * S), int((b - 8 * k) * S)), col, 1 + int(k * 2.4), cv2.LINE_AA, 3)
        else: cv2.circle(ov, P, int(S * (1.2 + (3.4 if kind == "snow" else 1.6) * k * k)), col, -1, cv2.LINE_AA, 3)
    al = dict(rain=.42, dust=.3, embers=.8).get(kind, .72); cv2.addWeighted(ov, al, fr, 1 - al, 0, fr)


XX, YY = np.meshgrid(np.linspace(-1, 1, W, dtype=np.float32), np.linspace(-1, 1, H, dtype=np.float32))
VIG = (1 - .42 * ((XX ** 2 * .8 + YY ** 2 * .9) / 1.7).clip(0, 1) ** 1.3)[..., None]
VIG = (VIG * 255).astype(np.uint8).repeat(3, 2)


def light(fr, kind, t):
    if kind in ("flicker", "candle"):
        n = np.sin(t * 31) + np.sin(t * 47.3 + 1) + np.sin(t * 7.1); fr[:] = cv2.convertScaleAbs(fr, alpha=(.45 if n > 1.7 else 1) if kind == "flicker" else .93 + .035 * n)
    elif kind == "lightning":
        q = t % 4.2; f = 1.0 if .5 < q < .57 or .68 < q < .8 else max(0, 1 - (q - .8) * 3) * .5 if q >= .8 else 0; fr[:] = cv2.convertScaleAbs(fr, alpha=1 + .9 * f, beta=55 * f)
    else:
        if kind == "police": c, a, side = ((255, 60, 40), .5, 1) if t % .9 < .45 else ((50, 40, 255), .5, -1)
        elif kind == "tv": c, a, side = (255, 190, 140), .16 + .1 * np.sin(t * 9) * np.sin(t * 5.3), 0
        elif kind == "red": c, a, side = (30, 20, 220), .3 + .16 * np.sin(t * 3.4), 0
        else: c, a, side = (210, 240, 255), .55 * max(0, np.sin(min(3.14, t * .8))), np.cos(t * .8)      # headlights sweep past once
        g = np.exp(-((XX[::20, ::20] - side * .9) ** 2 * .8 + (YY[::20, ::20]) ** 2 * .4)) if side else np.ones((H // 20, W // 20), np.float32)
        add = (g[..., None] * np.array(c, np.float32) * a * .45).clip(0, 255).astype(np.uint8); cv2.add(fr, cv2.resize(add, (W, H)), fr)


# ---------- sound: the voice is never changed, music stays far under it ----------
def bed(track):
    if track == "synth":                      # dark drone, used when no track is available
        t = np.arange(SR * 40) / SR; b = 2 * np.pi / 40
        x = sum(a * np.sin(2 * np.pi * f * t) * (.6 + .4 * np.sin(b * k * t)) for f, a, k in ((55, .5, 3), (82.5, .25, 5), (110, .16, 7), (130.8, .1, 4)))
        x = (x * .3).astype(np.float32); return np.stack([x, x], 1)
    f = [p for p in MUSIC.glob("*.*") if p.stem == track]
    if not f: sys.exit(f"Music track '{track}' is not in {MUSIC}")
    return read_audio(f[0], 2)


def box(x, n):
    """Moving average over n samples, fast for long windows."""
    c = np.cumsum(np.concatenate([np.zeros(n // 2 + 1), x.astype(np.float64), np.zeros(n - n // 2 - 1)]))
    return np.maximum(0, (np.concatenate([c[n:], np.full(n, c[-1])])[:len(x)] - c[:len(x)]) / n)


def soften(x):
    """Bed music that never competes with speech: steady level, no sudden swells, room left for the voice."""
    k = SR // 2; p = np.sqrt(box((x ** 2).mean(1), 3 * SR)[::k]) + 1e-7
    g = np.clip((np.median(p) / p) ** .8, .2, 2.2)
    x = x * np.interp(np.arange(len(x)), np.arange(len(g)) * k, g)[:, None].astype(np.float32)
    n = 1 << 18; f = np.fft.rfftfreq(n, 1 / SR); lf = np.log2(np.maximum(f, 1))
    h = 1 - .6 * np.exp(-((lf - np.log2(2200)) / .9) ** 2)               # -8 dB where consonants live
    h *= 1 / np.sqrt(1 + (f / 6500) ** 6) * (1 - 1 / (1 + (f / 60) ** 4)); step = n // 2; win = np.hanning(n + 1)[:n, None]
    y = np.zeros((len(x) + 2 * n, 2), np.float32); z = np.concatenate([np.zeros((step, 2), np.float32), x, np.zeros((n + step, 2), np.float32)])
    for i in range(0, len(x) + step, step):
        y[i:i + n] += np.fft.irfft(np.fft.rfft(z[i:i + n] * win, axis=0) * h[:, None], n, axis=0)
    return y[step:step + len(x)]


def mix(D, J, T):
    v = read_audio(D / "voice.wav"); N = len(v); mus = np.zeros((N, 2), np.float32); fx = np.zeros(N, np.float32)
    k = SR // 10; e = np.sqrt(box(v ** 2, k)[::480])
    act = np.clip((e - .008) / .03, 0, 1); g = np.zeros_like(act); c = 0.0
    for i, a in enumerate(act):               # fast duck, slow release
        c += (a - c) * (.18 if a > c else .018); g[i] = c
    duck = np.interp(np.arange(N), np.arange(len(g)) * 480, g).astype(np.float32)
    f = D.parent / "settings.json"; cfg = dict(music_under_voice=-24, music_in_pauses=-22, effects=0)   # dB; music is relative to the voice
    if f.exists(): cfg.update(load(f))
    loud = 20 * np.log10(np.sqrt((v[np.abs(v) > .02] ** 2).mean()) + 1e-6) if (np.abs(v) > .02).any() else -17
    ref = loud - 2; lo, hi = cfg["music_under_voice"], cfg["music_in_pauses"]
    level = 10 ** ((ref + hi + (lo - hi) * duck) / 20)
    ms = J.get("music", [])
    for i, m in enumerate(ms):
        a = int(m.get("start", 0) * SR); b = min(N, int(m.get("end", ms[i + 1]["start"] + 2.5 if i + 1 < len(ms) else N / SR) * SR))
        if b <= a: continue
        x = soften(bed(track_of(m))); x = x / (np.sqrt((x ** 2).mean()) + 1e-6) * 10 ** (max(-6, min(3, m.get("gain", 0))) / 20)
        off = int(m.get("offset", T["global_start"] + a / SR) * SR) % len(x)
        y = np.take(x, np.arange(off, off + b - a) % len(x), axis=0)
        fi = int((.1 if a == 0 else 2.5) * SR); fo = int((.1 if b >= N else 2.5) * SR); en = np.ones(b - a, np.float32)
        fi, fo = min(fi, b - a), min(fo, b - a); en[:fi] *= np.linspace(0, 1, fi); en[-fo:] *= np.linspace(1, 0, fo)
        mus[a:b] += y * en[:, None]
    for s in J["shots"]:
        for z in ([s["sfx"]] if isinstance(s.get("sfx"), str) else s.get("sfx", [])):
            z = dict(name=z) if isinstance(z, str) else z; at = s["start"] + z.get("at", 0)
            if z["name"] == "silence":        # music drops out before a reveal
                a = max(0, int(at * SR)); b = min(N, a + int(z.get("dur", 1) * SR)); r = min(4800, (b - a) // 2)
                en = np.zeros(b - a, np.float32); en[:r] = np.linspace(1, 0, r); en[-r:] = np.linspace(0, 1, r); mus[a:b] *= en[:, None]; continue
            w = SX.get(z["name"]).astype(np.float32) * 10 ** ((cfg["effects"] + max(-6, min(4, z.get("gain", 0)))) / 20)
            if z["name"] in SX.BEDS or "dur" in z:      # a place sounds only as long as we see it
                nx = [q["start"] for q in J["shots"] if q["start"] > s["start"]] + [N / SR]; m = int((z.get("dur") or nx[0] + .7 - at) * SR)
                if m < len(w): w = w[:max(m, 1)].copy(); r = min(int(.8 * SR), len(w)); w[-r:] *= np.linspace(1, 0, r)
            a = int(at * SR) - (len(w) if z["name"] == "riser" else len(w) // 2 if z["name"] == "whoosh" else 0)   # riser ends on the cut
            if a < 0: w = w[-a:]; a = 0
            w = w[:max(0, N - a)]; fx[a:a + len(w)] += w * (1 - .45 * duck[a:a + len(w)])   # softer still while the narrator speaks
    out = v[:, None] + mus * level[:, None].astype(np.float32) + fx[:, None]
    pk = np.abs(out); lim = np.where(pk > .72, .72 + .14 * np.tanh((pk - .72) / .14), pk)
    return np.sign(out) * lim


# ---------- the part ----------
def validate(P, D, J, T, S):
    err, sh = [], J["shots"]; st = {x["n"]: x for x in S["stories"]}; cur = J.get("story", 1)
    if abs(sh[0]["start"]) > .01: err.append("the first shot must start at 0")
    for i, s in enumerate(sh):
        n = f"shot {i} ({s.get('id', s.get('type'))})"; end = sh[i + 1]["start"] if i + 1 < len(sh) else T["duration"]; d = end - s["start"]
        if d < .5: err.append(f"{n}: lasts {d:.2f} s")
        if s.get("type") in ("card", "end"):
            if not s.get("text"): err.append(f"{n}: needs text (no ready-made text for {S.get('lang')})")
            if s["type"] == "card": cur = s["story"]
            continue
        if cur not in st: err.append(f"{n}: story {cur} is not in story.json"); continue
        if d > 12: err.append(f"{n}: lasts {d:.1f} s, more than 12")
        if not (D / "art" / f"{s['id']}.png").exists(): err.append(f"{n}: no picture, run art.py")
        for c in s.get("cast", []):
            if c not in st[cur]["cast"]: err.append(f"{n}: {c} is not in the cast of story {cur}")
        if set(s.get("fx", [])) - FX: err.append(f"{n}: fx must be from {sorted(FX)}")
        if s.get("light") and s["light"] not in LIGHTS: err.append(f"{n}: light must be from {sorted(LIGHTS)}")
        m = s.get("camera", "push"); m = m if isinstance(m, str) else m.get("move", "push")
        if m not in MOVES: err.append(f"{n}: camera must be from {sorted(MOVES)}")
        for q in s.get("states", []):
            if "loop" not in q and not 0 < q.get("at", -1) < d: err.append(f"{n}: a pose needs loop, or at between 0 and {d:.1f}")
        if s.get("talk") and not s.get("cast"): err.append(f"{n}: talk needs cast")
    for s in sh:
        for z in ([s["sfx"]] if isinstance(s.get("sfx"), str) else s.get("sfx", [])):
            z = z if isinstance(z, str) else z["name"]
            if z not in SX.names(): err.append(f"unknown sfx {z}")
    if not J.get("music"): err.append("music is missing: every part needs a quiet bed")
    for m in J.get("music", []):
        if not any(x.stem == track_of(m) for x in MUSIC.glob("*.*")): err.append(f'music "{track_of(m)}" is not in {MUSIC}')
    for c in T.get("cards", []):
        if not any(s.get("type") == "card" and abs(s["start"] - c) < .1 for s in sh): err.append(f"a story card belongs at {c}")
    tl = P / "transcript.json"; tl = load(tl)["lang"] if tl.exists() else S.get("lang"); lang = S.get("lang") or tl
    if tl != lang: err.append(f"story.json says lang {lang}, but the voice is {tl}: text on screen must be in the language of the voice")
    for s in sh:                              # every word on screen is in the language of the voice
        x = s.get("text"); x = [x] if isinstance(x, str) else [] if not x else [m["text"] for m in x["messages"]] + [x.get("from", "")] if x.get("type") == "phone" else [x["text"]]
        for w in x:
            if not right_script(w, lang): err.append(f'"{w}" is not written in the script of {lang}')
    if err: sys.exit("\n".join(err))


def captions(T):
    out = []
    for s in T["sentences"]:
        cur = []
        for i, w in enumerate(s["words"]):
            cur.append(w)
            if len(cur) >= 7 or w["t"][-1] in ".,?!…۔؟،।;:" and len(cur) > 2 or i + 1 == len(s["words"]): out.append((cur[0]["s"], cur[-1]["e"], " ".join(x["t"] for x in cur))); cur = []
    return [(a, min(b + .4, out[i + 1][0]) if i + 1 < len(out) else b + .4, x) for i, (a, b, x) in enumerate(out)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--project", required=True); ap.add_argument("--part", type=int, required=True)
    for k in ("check", "preview", "audio-only"): ap.add_argument("--" + k, action="store_true")
    a = ap.parse_args(); P = Path(a.project); D = P / f"part_{a.part:02d}"; J, T, S = load(D / "shots.json"), load(D / "timing.json"), load(P / "story.json")
    lang = S.get("lang") or load(P / "transcript.json")["lang"]
    for s in J["shots"]:
        if s.get("type") in ("card", "end") and not s.get("text"): s["text"] = screen_text(lang, s["type"], s.get("story", 1))
    validate(P, D, J, T, S)
    if a.check: print("OK", len(J["shots"]), "shots"); return
    if not a.preview: write_wav(D / "mix.wav", mix(D, J, T))
    out = D / f"part_{a.part:02d}.mp4"; ff = tool("ffmpeg")
    if a.audio_only:
        run([ff, "-y", "-v", "error", "-i", out, "-i", D / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", D / "new.mp4"]); (D / "new.mp4").replace(out); print("DONE", out); return
    v = read_audio(D / "voice.wav"); e = np.sqrt(box(v ** 2, SR // 20)[::SR // 100]); e = e / (np.percentile(e, 92) + 1e-6); amp = lambda t: float(e[min(len(e) - 1, int(t * 100))])
    N = round(T["duration"] * FPS); caps = captions(T) if S.get("captions") else []; by = {x["n"]: x for x in S["stories"]}; cur = J.get("story", 1); pv = []; r = np.random.default_rng(5)
    grain = [r.normal(0, 3.2, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]; grain = [cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)[..., None].repeat(3, 2).astype(np.int8) for g in grain]
    if not a.preview:
        pipe = subprocess.Popen([ff, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(D / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                                 "-pix_fmt", "yuv420p", "-g", "60", "-video_track_timescale", "30000", "-c:a", "aac", "-b:a", "256k", "-shortest", str(out)], stdin=subprocess.PIPE)
    cv2.setNumThreads(1); pool = ThreadPoolExecutor(8)
    for i, sh in enumerate(J["shots"]):
        f0 = round(sh["start"] * FPS); f1 = round(J["shots"][i + 1]["start"] * FPS) if i + 1 < len(J["shots"]) else N; dur = (f1 - f0) / FPS; kind = sh.get("type")
        if kind == "card": cur = sh["story"]
        if not kind:
            g = {**by[cur]["look"].get("grade", {}), **sh.get("grade", {})}; sc = Scene(sh, D / "art", g, dur, lambda t, b=sh["start"]: amp(b + t), a.part * 100 + i)
        def one(f, sh=sh, f0=f0, i=i, dur=dur, kind=kind):
            t = (f - f0) / FPS
            if kind: return card_frame(sh["text"], t, dur, lang, kind == "end")
            fr = sc.frame(t)
            for k in sh.get("fx", []): weather(fr, k, t + i * 7)
            if sh.get("light"): light(fr, sh["light"], t)
            fr = cv2.multiply(fr, VIG, scale=1 / 255); fr = cv2.add(fr, grain[f % 6 if f % 2 else (f + 3) % 6], dtype=cv2.CV_8U); tx = sh.get("text")
            if isinstance(tx, dict):
                if tx.get("type") == "phone": phone(fr, tx, t, lang)
                elif tx.get("at", 0) <= t:
                    im = label_img(tx["text"], lang); al = min(1, (t - tx.get("at", 0)) / .3, max(0, (dur - t) / .2)); paste(fr, im, W - im.width - 90 if rtl(tx["text"]) else 90, H - im.height - 80, al)
            for x, y, c in caps:
                if x <= f / FPS < y: im = cap_img(c, lang); paste(fr, im, (W - im.width) // 2, H - im.height - 60); break
            return fr
        fs = list(range(f0, f1)) if not a.preview else [f0 + int((f1 - f0) * q) for q in ((.5,) if kind else (.15, .8))]; first = one(fs[0])      # fills the caches once
        for k in range(0, len(fs), 32):                       # small groups keep the memory low
            for f, fr in zip(fs[k:k + 32], pool.map(lambda f: first if f == fs[0] else one(f), fs[k:k + 32])):
                if a.preview: q = cv2.resize(fr, (640, 360), interpolation=cv2.INTER_AREA); cv2.putText(q, f"{i} {f / FPS:.1f}s", (8, 24), 0, .7, (0, 255, 255), 2); pv.append(q)
                else: pipe.stdin.write(fr.tobytes())
        if not a.preview: print(f"{f1}/{N}", flush=True)
    if a.preview:
        pv += [np.zeros_like(pv[0])] * (-len(pv) % 4); im = np.vstack([np.hstack(pv[k:k + 4]) for k in range(0, len(pv), 4)]); cv2.imencode(".jpg", im)[1].tofile(str(D / "preview.jpg")); print(D / "preview.jpg"); return
    pipe.stdin.close()
    if pipe.wait(): sys.exit("ffmpeg failed")
    print("DONE", out)


if __name__ == "__main__": main()
