"""Sound effects: real recordings (public domain, CC0, from the FSD50K collection), cut and set in a room here.
The few made from code are sounds that are electronic anyway, and stand-ins when a recording is missing.
A file HOME/sfx/<name>.wav or .mp3 replaces any of them.

  sfx.py fetch           download and prepare the recordings (setup.ps1 does it)
  sfx.py list            names
  sfx.py demo OUT.wav    every effect once, for listening
"""
import sys
import numpy as np
from common import *


def tt(s): return np.arange(int(s * SR)) / SR
def noise(s, seed=1): return np.random.default_rng(seed).normal(0, 1, int(s * SR))


def band(x, lo, hi, order=4):
    f = np.fft.rfftfreq(len(x), 1 / SR); f[0] = 1e-3
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (lo / f) ** (2 * order)) / np.sqrt(1 + (f / hi) ** (2 * order)), len(x))


def norm(x, p=.9): return x / (np.abs(x).max() + 1e-9) * p
def env(n, a, r): t = np.arange(n) / SR; return np.minimum(t / a, 1) * np.minimum((n / SR - t) / r, 1).clip(0)


def place(total, items):
    y = np.zeros(int(total * SR))
    for at, x in items:
        i = int(at * SR); x = x[:len(y) - i]; y[i:i + len(x)] += x
    return y


def room(x, s=.5, wet=.25, seed=9):
    ir = noise(s, seed) * np.exp(-tt(s) * 6 / s); ir = band(ir, 150, 4000); n = len(x) + len(ir)
    w = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)
    return norm(np.pad(x, (0, len(ir))) + norm(w) * np.abs(x).max() * wet)


def thump(f=70, d=.25, seed=1):
    t = tt(d); return np.sin(2 * np.pi * (f * t + 6 * (1 - np.exp(-t * 40)))) * np.exp(-t * 18) + .35 * band(noise(d, seed), 200, 1800) * np.exp(-t * 60)


def knock(): return room(place(1.3, [(i * .3, thump(130, .22, i) * (1 - .08 * i)) for i in range(3)]))
def bang(): return room(place(1.6, [(i * .42, thump(80, .4, i)) for i in range(3)]), .8, .4)
def heartbeat(): return place(3.4, [(i * .85 + o, thump(48, .3, 3) * g) for i in range(4) for o, g in ((0, 1), (.26, .7))])


def footsteps(): return room(place(2.6, [(i * .52, band(noise(.14, i), 120, 2400) * np.exp(-tt(.14) * 38) + .8 * thump(75, .14, i)) for i in range(5)]), .4, .2)
def snowsteps(): return place(3, [(i * .6, band(noise(.32, i), 900, 7000) * np.sin(np.pi * tt(.32) / .32) ** 1.5 * (.6 + .4 * (noise(.32, i + 9) > .3))) for i in range(5)])
def run_(): return room(place(2, [(i * .27, thump(85, .13, i) + .6 * band(noise(.13, i), 200, 3000) * np.exp(-tt(.13) * 40)) for i in range(7)]), .3, .15)


def creak():
    t = tt(1.7); f = 95 + 60 * np.sin(2 * np.pi * .45 * t) + 25 * np.interp(t, np.linspace(0, 1.7, 14), np.random.default_rng(4).normal(0, 1, 14))
    ph = np.cumsum(f) / SR; x = (ph % 1 < .12).astype(float) * (1 + .3 * noise(1.7, 3))
    y = sum(band(x, c * .88, c * 1.12, 3) * g for c, g in ((620, 1), (1350, .7), (2500, .35))); return room(y * env(len(t), .15, .5), .6, .3)


def doorslam(): return room(place(1.4, [(0, 1.3 * thump(58, .5, 2)), (.05, band(noise(.2, 5), 300, 3500) * np.exp(-tt(.2) * 35))]), .9, .45)
def handle(): return room(place(1.2, [(d, band(noise(.05, i), 1800, 7000) * np.exp(-tt(.05) * 110)) for i, d in enumerate((0, .09, .3, .38, .62, .7, .74))]), .3, .15)
def wind(): t = tt(6); n = noise(6, 2); a = .5 + .5 * np.sin(2 * np.pi * .21 * t + 1); return (band(n, 180, 520, 2) * a + .5 * band(n, 480, 900, 5) * a ** 3) * env(len(t), 1.2, 1.6)
def rain(): t = tt(6); return (band(noise(6, 5), 700, 9000, 2) + .5 * band(noise(6, 6), 200, 900, 2)) * env(len(t), .8, 1.2)
def thunder(): t = tt(4.2); return (band(noise(4.2, 8), 25, 190, 3) * (.3 + .7 * np.abs(np.sin(5 * t + 2 * np.sin(3 * t)))) + .18 * band(noise(4.2, 9), 200, 1800) * np.exp(-t * 4)) * np.exp(-t * .9) * env(len(t), .03, 1.5)


def ring():
    one = lambda: (np.sin(2 * np.pi * 440 * tt(1)) + np.sin(2 * np.pi * 480 * tt(1))) * env(SR, .01, .03) * (.6 + .4 * np.sign(np.sin(2 * np.pi * 20 * tt(1))))
    return place(2.8, [(0, one()), (1.7, one())])


def buzz(): one = lambda: np.tanh(3 * np.sin(2 * np.pi * 165 * tt(.42))) * env(int(.42 * SR), .02, .04); return band(place(1.4, [(0, one()), (.6, one())]), 120, 1200)
def message(): return place(.7, [(0, np.sin(2 * np.pi * 880 * tt(.3)) * np.exp(-tt(.3) * 14)), (.11, np.sin(2 * np.pi * 1320 * tt(.45)) * np.exp(-tt(.45) * 11))])
def siren(): t = tt(4); f = 780 + 330 * np.sin(2 * np.pi * .5 * t); return band(np.tanh(2 * np.sin(2 * np.pi * np.cumsum(f) / SR)), 400, 2200) * env(len(t), .8, 1.4)
def engine(): t = tt(4); x = ((t * 38) % 1 - .5) + .6 * ((t * 57.3) % 1 - .5) + .4 * noise(4, 4); return band(x, 30, 320, 2) * env(len(t), .5, 1.2)
def clock(): return room(place(4, [(i * .5, band(noise(.03, i % 2), 1500 + 700 * (i % 2), 6000) * np.exp(-tt(.03) * 160)) for i in range(8)]), .2, .12)
def static(): return band(noise(1.4, 3), 500, 8000, 2) * (.6 + .4 * np.sign(np.sin(2 * np.pi * 9 * tt(1.4)))) * env(int(1.4 * SR), .02, .1)
def glass(): return room(place(1.3, [(d, np.sin(2 * np.pi * f * tt(.4)) * np.exp(-tt(.4) * 16) * g) for d, f, g in zip(np.random.default_rng(2).uniform(0, .3, 26) ** 1.5 * 2, np.random.default_rng(3).uniform(2200, 8500, 26), np.random.default_rng(4).uniform(.3, 1, 26))] + [(0, band(noise(.25, 7), 2000, 10000) * np.exp(-tt(.25) * 22) * 2)]), .4, .2)
def breath(): h = lambda s, lo, hi: band(noise(.9, s), lo, hi, 2) * np.sin(np.pi * tt(.9) / .9) ** 2; return place(3.8, [(0, h(1, 900, 4200)), (1, .8 * h(2, 400, 2200)), (2, h(3, 900, 4200)), (2.9, .8 * h(4, 400, 2200))])


def hit(): t = tt(1.1); return .8 * np.sin(2 * np.pi * (46 * t + 9 * (1 - np.exp(-t * 18)))) * np.exp(-t * 5) + .3 * band(noise(1.1, 2), 80, 1500) * np.exp(-t * 30)
def boom(): t = tt(2.8); return np.sin(2 * np.pi * (33 * t + 8 * (1 - np.exp(-t * 9)))) * np.exp(-t * 1.7) + .5 * band(noise(2.8, 3), 30, 300) * np.exp(-t * 3)
def whoosh(): t = tt(.7); return band(noise(.7, 4), 300, 3000, 2) * np.sin(np.pi * t / .7) ** 2.5
def riser(): t = tt(2.6); u = t / 2.6; return (.5 * band(noise(2.6, 5), 400, 5000, 2) + .3 * sum(np.sin(2 * np.pi * (f * t + 45 * t ** 2)) for f in (180, 191, 203))) * u ** 2.6
def drone(): t = tt(7); return sum(np.sin(2 * np.pi * f * t + p) for f, p in ((41, 0), (43.3, 1), (61.7, 2), (82.9, .5))) * env(len(t), 2, 2.5)
def stinger():
    t = tt(2.2); x = sum(((t * f * (1 + .004 * np.sin(2 * np.pi * 7 * t + i))) % 1 - .5) for i, f in enumerate((740, 784, 831, 1109, 1175, 392)))
    return room(band(x, 300, 6000, 2) * np.exp(-t * 2) * np.minimum(t / .008, 1) + 1.4 * thump(42, 2.2, 1), 1, .4)
def click(): return noise(.05, 1) * np.exp(-tt(.05) * 160)


MADE = dict(knock=knock, bang=bang, heartbeat=heartbeat, footsteps=footsteps, snowsteps=snowsteps, run=run_, creak=creak,
            doorslam=doorslam, handle=handle, wind=wind, rain=rain, thunder=thunder, ring=ring, buzz=buzz, message=message,
            siren=siren, engine=engine, clock=clock, static=static, glass=glass, breath=breath, hit=hit, boom=boom,
            whoosh=whoosh, riser=riser, drone=drone, stinger=stinger, click=click)


# name: (recording, from, to, speed, low cut, high cut, room seconds, room amount). Speed below 1 is slower and deeper.
REAL = {
    "knock": ("412858", 1.33, 2.5, .94, 60, 9000, .8, .3), "bang": ("315935", 0, 2.4, .94, 40, 9000, .9, .25),
    "creak": ("273466", .3, 3.6, .92, 90, 9000, .9, .3), "creak_long": ("352987e", .4, 7.8, .8, 120, 6000, 1, .35),
    "doorslam": ("421478", 0, 1.2, .88, 35, 8000, 1.2, .4), "handle": ("364682e", 0, 1.7, 1, 150, 9000, .5, .2),
    "keys": ("232918", 1.8, 5.6, 1, 200, 9000, .4, .15), "footsteps": ("388504", 0, 4.2, .9, 60, 7000, .9, .35),
    "stairs": ("265754", 7.9, 12.2, .92, 60, 7000, .9, .3), "floorboard": ("164494", .75, 1.7, .85, 90, 8000, .8, .3),
    "run": ("394859", 5.2, 8.6, 1, 90, 9000, .3, .08), "snowsteps": ("382275", .1, 5, .95, 90, 9000, .2, .05),
    "breath": ("434548", .3, 4.6, .95, 120, 7000, .3, .1), "pant": ("386573", .3, 3.6, .95, 80, 7000, .3, .1),
    "whisper": ("193818", 1.4, 7.6, .88, 200, 7000, 1.4, .4), "wind": ("256862", 1, 24, .9, 60, 3500, 0, 0),
    "rain": ("398741", 1, 22, 1, 150, 8000, 0, 0), "rain_window": ("243774", .5, 19.5, 1, 120, 6000, 0, 0),
    "thunder": ("394071", 1.2, 11, .85, 28, 4000, 1.5, .25), "ring": ("332073", 0, 3.6, 1, 250, 7500, .8, .25),
    "buzz": ("369839", .75, 5.2, 1, 90, 6000, .3, .12), "siren": ("159750", .8, 15, 1, 250, 2600, 1.6, .5),
    "engine": ("405322", 0, 8, 1, 45, 5000, 0, 0), "clock": ("418896", 0, 2, 1, 200, 8000, .7, .25),
    "static": ("102698", 4.02, 7.8, 1, 350, 3600, 0, 0), "glass": ("203368", 0, .8, .92, 200, 12000, .8, .3),
    "scream": ("222537", .1, 2.6, .9, 300, 2600, 2, .7), "drip": ("389656", .1, 9, .9, 500, 7000, 1.6, .6),
    "owl": ("398734", 1, 3.9, .95, 250, 3000, 1.6, .5), "dog": ("35296", .5, 6, 1, 350, 3000, 1.6, .5),
    "crickets": ("134772", .3, 22, 1, 1800, 9000, 0, 0), "gate": ("394673", 5.1, 10.2, .85, 200, 6000, 1, .35),
    "pickup": ("406244e", 0, .43, 1, 90, 8000, .3, .12), "hangup": ("406240e", 0, .43, 1, 90, 8000, .3, .12),
    "riser": ("10347", .9, 3.74, .82, 90, 5000, .5, .15), "stinger": ("10360", 0, 4, .78, 70, 5200, 1.8, .4),
    "boom": ("430977", 0, 5.3, .7, 25, 1200, 1.5, .25), "hit": ("421478", 0, 1.2, .5, 28, 1500, 1.2, .3),
    "train": ("417660", 2.6, 30, .85, 35, 5000, .8, .15), "latch": ("34585e", 0, 3, 1, 120, 9000, .5, .2),
    "drone": ("10332", 1, 7.9, .45, 40, 1100, 2.5, .8), "moan": ("396536", .1, 2.2, .4, 60, 3000, 2.5, .8),
}
# Loudest third of a second in dB (the voice sits near -14). Beds are felt more than heard; scares stay under the voice too.
BEDS = {"wind": -37, "rain": -37, "rain_window": -36, "crickets": -41, "clock": -36, "drip": -38, "engine": -33, "siren": -35, "drone": -31, "static": -36, "train": -27}
LOUD = {"knock": -22, "bang": -19, "doorslam": -20, "thunder": -25, "stinger": -20, "boom": -20, "hit": -21, "riser": -25, "scream": -29, "whisper": -31,
        "ring": -27, "buzz": -29, "message": -30, "glass": -24, "owl": -35, "dog": -36, "whoosh": -34, "heartbeat": -25, "breath": -31, "pant": -31, "moan": -29,
        "click": -32, "pickup": -29, "hangup": -28, "footsteps": -29, "snowsteps": -31, "run": -29}      # all others -28


def prepare(name):
    rec, a, b, speed, lo, hi, rs, wet = REAL[name]; x = read_audio(CACHE / "sfx_raw" / f"{rec.strip('e')}.wav").astype(np.float64)
    x = x[int(a * SR):int(b * SR)]; x = np.interp(np.arange(0, len(x) - 1, speed), np.arange(len(x)), x); x = band(x, lo, hi, 3)
    if name not in ("clock", "riser"):                      # hiss between the sounds goes down, the sounds stay
        k = SR // 50; e = np.sqrt(np.convolve(x ** 2, np.ones(k) / k, "same")); fl = np.percentile(e, 12) * 2.2
        if name not in BEDS and np.percentile(e, 95) > 3 * fl: g = np.clip((e / (fl + 1e-9)) ** 1.6, .06, 1); x *= np.convolve(g, np.hanning(k) / np.hanning(k).sum(), "same")
    n = len(x); fi, fo = (.8, 1.5) if name in BEDS and name not in ("clock", "engine", "static") else (.004, min(.25, n / SR / 5))
    if name == "clock": x = np.tile(x, 6)
    elif name != "riser": x = x * env(n, fi, fo)
    if name == "stinger": x = place(4.6, [(0, norm(x)), (0, .8 * get("boom")[:int(4 * SR)])])
    if rs: x = room(x, rs, wet)
    write_wav(SFXDIR / f"{name}.wav", norm(x).astype(np.float32))


def fetch():
    import time, urllib.request
    try: import truststore; truststore.inject_into_ssl()
    except ImportError: pass
    raw = CACHE / "sfx_raw"; raw.mkdir(exist_ok=True); kept = {"boom": 0}
    for name in sorted(REAL, key=lambda n: kept.get(n, 1)):
        rec = REAL[name][0]; f = raw / f"{rec.strip('e')}.wav"
        for i in range(6):
            if f.exists(): break
            try:
                u = f"https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/main/clips/{'eval' if rec[-1] == 'e' else 'dev'}/{f.name}"
                f.with_suffix(".tmp").write_bytes(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()); f.with_suffix(".tmp").replace(f)
            except OSError as e: print("again", name, e); time.sleep(3)
        if f.exists(): prepare(name)
    print("recordings ready:", len(list(SFXDIR.glob("*.wav"))), "of", len(REAL))


def names(): return set(MADE) | set(REAL) | {p.stem for p in SFXDIR.glob("*.*")} | {"silence"}


def get(name):
    own = [p for p in SFXDIR.glob("*.*") if p.stem == name]
    if not own and name not in MADE: sys.exit(f"The recording {name} is missing. Run: sfx.py fetch")
    x = (read_audio(own[0]) if own else MADE[name]()).astype(np.float64); k = int(.3 * SR); c = np.cumsum(np.pad(x ** 2, (1, k)))
    x = x * 10 ** (BEDS.get(name, LOUD.get(name, -28)) / 20) / (np.sqrt((c[k:] - c[:-k]).max() / k) + 1e-9); return (x * min(1, min(.7, 10 ** ((BEDS.get(name, LOUD.get(name, -28)) + 17) / 20)) / np.abs(x).max())).astype(np.float32)


if __name__ == "__main__":
    if sys.argv[1:2] == ["demo"]:
        write_wav(sys.argv[2], np.concatenate([np.concatenate([get(k), np.zeros(SR // 2, np.float32)]) for k in sorted(names() - {"silence"})]) * 2)
    if sys.argv[1:2] == ["fetch"]: fetch(); sys.exit()
    print(" ".join(sorted(names())))
