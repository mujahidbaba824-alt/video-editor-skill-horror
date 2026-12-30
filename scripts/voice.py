"""Voiceover: transcribe, then re-time and split into ~60 s parts.

  voice.py transcribe VOICE --project DIR [--lang fr] [--model large-v3-turbo]
  voice.py listen CLIP [--lang en]                 words of a source clip with times
  voice.py split --project DIR --stories "0,41,83" [--part 60] [--pauses "12:1.2,30:0.9"] [--card 2.0] [--tail 5.5]

--stories: the sentence each story begins with. Silence for the story card goes in front of it.
--tail: silence for the end card after the last word (0 = none).

Only silence between sentences is changed. Words are never cut or reordered.
"""
import argparse, os, sys
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
from pathlib import Path
import numpy as np
from common import *


def add_cuda_dlls():
    base = Path(sys.prefix) / "Lib/site-packages/torch"      # torch brings its own CUDA files
    for d in base.glob("lib"):
        os.add_dll_directory(str(d))
        os.environ["PATH"] = str(d) + os.pathsep + os.environ["PATH"]


def joined(ws):
    """Whisper splits words such as quelqu'un and là-bas. A piece without a space in front belongs to the word before it."""
    out = []
    for w in ws:
        if out and w.word[0] in "'’-" and len(w.word) > 1: out[-1]["t"] += w.word.strip(); out[-1]["e"] = round(w.end, 3)
        else: out.append(dict(t=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3)))
    return out


def recognise(wav, lang_in, model_name):
    add_cuda_dlls()
    from faster_whisper import WhisperModel

    pcm = np.frombuffer(run([tool("ffmpeg"), "-v", "error", "-i", wav, "-f", "f32le", "-ac", 1,
                             "-ar", 16000, "-"]).stdout, dtype=np.float32)

    def go(device, ctype, model):
        m = WhisperModel(model, device=device, compute_type=ctype)
        segs, info = m.transcribe(pcm, language=lang_in, word_timestamps=True,
                                  vad_filter=True, condition_on_previous_text=False)
        return joined(w for s in segs for w in s.words if w.word.strip()), info.language
    try:
        words, lang = go("cuda", "float16", model_name)
    except Exception as ex:
        print("GPU not usable, using CPU:", str(ex)[:160])
        words, lang = go("cpu", "int8", model_name)
    return words, lang


def true_gaps(words, wav):
    """Whisper hides pauses inside word times. Find them in the sound itself and correct the times."""
    x = read_audio(wav); k = SR // 100; m = len(x) // k
    r = np.sqrt((x[:m * k].reshape(m, k) ** 2).mean(1)); sp = np.median(r[r > np.percentile(r, 50)])
    quiet = r < min(max(np.percentile(r, 5) * 2.5, sp * .04), sp * .15)
    for a, b in zip(words, words[1:]):
        i0, i1 = int((a["s"] * .7 + a["e"] * .3) * 100), int((b["s"] * .15 + b["e"] * .85) * 100); best = (0, 0); st = None
        for i in range(i0, min(i1, m) + 1):
            if i < min(i1, m) and quiet[i]:
                st = i if st is None else st
            elif st is not None:
                if i - st > best[1] - best[0]: best = (st, i)
                st = None
        if best[1] - best[0] >= 20:
            a["e"], b["s"] = round(best[0] / 100, 3), round(best[1] / 100, 3)
    return words


def listen(a):
    words, lang = recognise(a.clip, a.lang, a.model); print("language", lang); line = []
    for i, w in enumerate(words):
        line.append(w)
        if w["t"][-1] in ".?!" or i + 1 == len(words) or words[i + 1]["s"] - w["e"] > .7:
            print(f'{line[0]["s"]:.2f}-{line[-1]["e"]:.2f} ' + " ".join(x["t"] for x in line)); line = []


def transcribe(a):
    P = Path(a.project); P.mkdir(parents=True, exist_ok=True)
    wav = P / "voice_full.wav"
    # one loudness pass on the whole file, so every part has the same level
    run([tool("ffmpeg"), "-y", "-v", "error", "-i", a.voice, "-af",
         # light clean-up: less rumble and boxiness, clearer consonants, even level
         "highpass=f=75,equalizer=f=280:t=q:w=1:g=-1.5,equalizer=f=3500:t=q:w=1:g=2,"
         "acompressor=threshold=-22dB:ratio=2:attack=8:release=140,loudnorm=I=-15:TP=-1.5:LRA=9", "-ac", 1, "-ar", SR, wav])
    words, lang = recognise(wav, a.lang, a.model)
    if lang == "hi" and not a.lang:          # spoken Urdu and Hindi sound alike; this channel writes Urdu
        print("Sounds like Urdu or Hindi: written as Urdu. For Hindi use --lang hi."); words, lang = recognise(wav, "ur", a.model)
    if not words:
        sys.exit("No speech found in the voiceover.")
    words = true_gaps(words, wav); sents, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        if w["t"][-1] in ".?!…۔؟।" and gap > 0.05 or gap > 0.5 or \
                (cur[-1]["e"] - cur[0]["s"] > 16 and gap > 0.25):
            sents.append(cur); cur = []
    if cur:
        sents.append(cur)
    out = [dict(i=i, s=c[0]["s"], e=c[-1]["e"], text=" ".join(w["t"] for w in c), words=c)
           for i, c in enumerate(sents)]
    dur = len(read_audio(wav)) / SR
    save(P / "transcript.json", dict(lang=lang, duration=round(dur, 2), sentences=out))
    print(f"language={lang} duration={dur:.1f}s sentences={len(out)}")
    for s in out:
        print(f'[{s["i"]}] {s["s"]:.1f}-{s["e"]:.1f} {s["text"]}')


def split(a):
    P = Path(a.project)
    T = load(P / "transcript.json"); S = T["sentences"]
    au = read_audio(P / "voice_full.wav")
    extra = {int(k): float(v) for k, v in (x.split(":") for x in a.pauses.split(",") if x)}
    first = {int(x) for x in a.stories.split(",") if x.strip()}
    if not first or first - {x["i"] for x in S}:
        sys.exit("--stories must name existing sentences, starting with the first one.")
    # cut point = quietest 20 ms inside the gap between two sentences
    cuts = [0]
    for x, y in zip(S, S[1:]):
        lo, hi = int(x["e"] * SR), max(int(y["s"] * SR), int(x["e"] * SR) + 1)
        n = SR // 50
        steps = range(lo, max(hi - n, lo + 1), n // 2)
        cuts.append(min(steps, key=lambda q: float(np.abs(au[q:q + n]).mean())) + n // 2)
    cuts.append(len(au))
    blocks = []
    for k, s in enumerate(S):
        c0, c1 = cuts[k], cuts[k + 1]
        nxt = S[k + 1]["s"] if k + 1 < len(S) else s["e"] + 0.5
        gap = max(0.0, nxt - s["e"])
        # keep up to 0.12 s before and 0.25 s after the words, rest is silence
        b0 = max(c0, int((s["s"] - 0.12) * SR)); b1 = min(c1, int((s["e"] + 0.25) * SR))
        want = min(max(gap, 0.38), 1.0)
        want = max(want, extra.get(k, 0))
        nb0 = max(c1, int((nxt - 0.12) * SR)) if k + 1 < len(S) else c1
        kept = (b1 / SR - s["e"]) + (nxt - nb0 / SR if k + 1 < len(S) else 0)
        piece = au[b0:b1].copy()
        f = min(240, len(piece) // 4)
        if f:
            piece[:f] *= np.linspace(0, 1, f); piece[-f:] *= np.linspace(1, 0, f)
        blocks.append((s, b0 / SR, piece, max(0.0, want - max(0, kept))))
    lens = [len(p) / SR + sil + (a.card if s["i"] in first else 0) for s, _, p, sil in blocks]
    ends = np.cumsum(lens)
    n = max(1, int(T["duration"] / a.part + 0.5))       # 10 min -> 10 parts
    n = min(n, len(blocks))
    bounds, prev = [], 0
    for k in range(1, n):
        cand = range(prev + 1, len(blocks) - (n - k) + 1)
        # a part should end on a full sentence, not at a comma or a breath
        full = lambda q: S[q - 1]["text"][-1] in ".?!…۔؟।" or S[q]["text"][0].isupper()
        j = min(cand, key=lambda q: abs(ends[q - 1] - ends[-1] * k / n) + (0 if full(q) else 12))
        bounds.append(j); prev = j
    bounds = [0] + bounds + [len(blocks)]
    t_global, summary = 0.0, []
    for k in range(n):
        chunk, sents, cards, t = [], [], [], 0.0
        for s, b0, piece, sil in blocks[bounds[k]:bounds[k + 1]]:
            if s["i"] in first:
                cards.append(round(t, 3)); chunk.append(np.zeros(int(a.card * SR), np.float32)); t += int(a.card * SR) / SR
            sh = t - b0
            sents.append(dict(i=s["i"], s=round(s["s"] + sh, 3), e=round(s["e"] + sh, 3), text=s["text"],
                              words=[dict(t=w["t"], s=round(w["s"] + sh, 3), e=round(w["e"] + sh, 3))
                                     for w in s["words"]]))
            chunk += [piece, np.zeros(int(sil * SR), np.float32)]
            t += len(piece) / SR + int(sil * SR) / SR
        end = round(t, 3)
        if k == n - 1 and a.tail:
            chunk.append(np.zeros(int(a.tail * SR), np.float32)); t += int(a.tail * SR) / SR
        frames = int(np.ceil(t * FPS)); dur = frames / FPS   # whole frames: joins stay in sync
        x = np.concatenate(chunk); x = np.pad(x, (0, int(round(dur * SR)) - len(x)))
        D = P / f"part_{k+1:02d}"; D.mkdir(exist_ok=True)
        write_wav(D / "voice.wav", x)
        save(D / "timing.json", dict(part=k + 1, of=n, duration=round(dur, 4),
                                     global_start=round(t_global, 4), cards=cards, voice_end=end, sentences=sents))
        summary.append(dict(part=k + 1, duration=round(dur, 2), first=sents[0]["i"], last=sents[-1]["i"]))
        t_global += dur
    save(P / "parts.json", summary)
    for s in summary:
        print(s)


ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
t = sp.add_parser("transcribe"); t.add_argument("voice"); t.add_argument("--project", required=True)
t.add_argument("--lang"); t.add_argument("--model", default="large-v3"); t.set_defaults(f=transcribe)
l = sp.add_parser("listen"); l.add_argument("clip"); l.add_argument("--lang"); l.add_argument("--model", default="large-v3"); l.set_defaults(f=listen)
s = sp.add_parser("split"); s.add_argument("--stories", default="0"); s.add_argument("--card", type=float, default=2.0); s.add_argument("--tail", type=float, default=5.5); s.add_argument("--project", required=True)
s.add_argument("--part", type=float, default=60); s.add_argument("--pauses", default=""); s.set_defaults(f=split)
if __name__ == "__main__":
    a = ap.parse_args(); a.f(a)
