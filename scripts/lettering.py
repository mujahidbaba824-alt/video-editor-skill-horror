"""Text pictures in any language. Skia shapes the letters, so Urdu, Arabic, Hindi and the others join correctly."""
import unicodedata
from functools import lru_cache
import numpy as np
import skia
from PIL import Image
from common import *

TL = skia.textlayout


def rtl(s): return any(unicodedata.bidirectional(c) in ("R", "AL") for c in s)
def joined(s): return any(0x590 <= ord(c) < 0x1100 or ord(c) >= 0xFB1D and ord(c) < 0xFF00 for c in s)      # scripts that can't be typed letter by letter
def latin(s): return all(ord(c) < 0x250 or 0x2000 <= ord(c) < 0x2200 for c in s)


@lru_cache(1)
def fonts():
    prov = TL.TypefaceFontProvider(); f = Path("C:/Windows/Fonts"); have = []
    for name, p in (("card", FONTS / "Ultra-Regular.ttf"), ("urdu", FONTS / "NotoNastaliqUrdu.ttf"), ("body", f / "segoeuib.ttf"), ("heavy", f / "seguibl.ttf"), ("indic", f / "NirmalaB.ttf"), ("indic2", f / "Nirmala.ttc"),
                    ("cjk", f / "msyhbd.ttc"), ("jp", f / "YuGothB.ttc"), ("kr", f / "malgunbd.ttf"), ("thai", f / "LeelaUIb.ttf")):
        if p.exists():
            t = skia.Typeface.MakeFromFile(str(p))
            if t:
                if name == "urdu": t = t.makeClone(skia.FontArguments().setVariationDesignPosition(skia.FontArguments.VariationPosition(skia.FontArguments.VariationPosition.Coordinates([skia.FontArguments.VariationPosition.Coordinate(int.from_bytes(b"wght", "big"), 700.0)])))) or t
                prov.registerTypeface(t, name); have.append(name)
    fc = TL.FontCollection(); fc.setDefaultFontManager(prov); return fc, have, prov


def draw(text, size, width=99999, align="center", kind="body", lang="", fill=(255, 255, 255), stroke=0):
    """RGBA picture just as large as the text."""
    fc, have, _ = fonts(); fam = (["urdu"] if lang == "ur" and rtl(text) else []) + (["card", "heavy"] if kind == "card" else []) + ["body", "indic", "indic2", "cjk", "jp", "kr", "thai"]; fam = [x for x in fam if x in have]
    s = "\u2067" + text + "\u2069" if rtl(text) else text; layers = []
    for pen in ([stroke] if stroke else []) + [0]:
        ts = TL.TextStyle(); ts.setFontFamilies(fam); ts.setFontSize(size * (1.1 if fam[0] == "urdu" else 1)); ts.setLocale(lang or "en")
        if kind == "card" and latin(text): ts.setLetterSpacing(size * .13)
        pt = skia.Paint(AntiAlias=True, Color=skia.Color(0, 0, 0) if pen else skia.Color(*fill))
        if pen: pt.setStyle(skia.Paint.kStroke_Style); pt.setStrokeWidth(pen * 2); pt.setStrokeJoin(skia.Paint.kRound_Join)
        ts.setForegroundColor(pt); ps = TL.ParagraphStyle(); ps.setTextStyle(ts); ps.setTextAlign({"left": TL.TextAlign.kLeft, "right": TL.TextAlign.kRight, "center": TL.TextAlign.kCenter}[align])
        b = TL.ParagraphBuilder.make(ps, fc, skia.Unicodes.ICU.Make()); b.pushStyle(ts); b.addText(s); p = b.Build(); p.layout(min(width, 6000)); p.layout(min(width, int(np.ceil(p.LongestLine)) + 4)); layers.append(p)
    pad = int(size * .6) + stroke; w, h = int(layers[0].LongestLine) + 2 * pad + 8, int(layers[0].Height) + 2 * pad
    sf = skia.Surface(w, h)
    for p in layers: p.paint(sf.getCanvas(), pad, pad)
    a = sf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType); im = Image.fromarray(a, "RGBA") if a.flags["C_CONTIGUOUS"] else Image.fromarray(a.copy(), "RGBA"); return im.crop(im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox() or (0, 0, 1, 1))
