#!/usr/bin/env python3
"""把 upem=1024 的 TTF 重缩放到 256（对齐 OPPO DIY 包的元数据：upem/advance=256）。

用法：python3 rescale_256.py 输入.ttf 输出.ttf [--family 名字] [--height 167]
"""
import argparse
from fontTools.ttLib import TTFont


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--family", default="")
    ap.add_argument("--height", type=int, default=167)
    a = ap.parse_args()

    f = TTFont(a.src)
    upem = f["head"].unitsPerEm
    s = 256 / upem
    glyf = f["glyf"]
    hmtx = f["hmtx"]

    for name in f.getGlyphOrder():
        g = glyf[name]
        if g.numberOfContours == 0:
            continue
        if g.isComposite():
            continue
        g.coordinates = type(g.coordinates)(
            [(int(round(x * s)), int(round(y * s))) for x, y in g.coordinates]
        )
        g.recalcBounds(glyf)
        adv, lsb = hmtx[name]
        hmtx[name] = (max(0, int(round(adv * s))), lsb)

    h = f["head"]
    h.unitsPerEm = 256
    h.xMin = int(round(h.xMin * s)); h.yMin = int(round(h.yMin * s))
    h.xMax = int(round(h.xMax * s)); h.yMax = int(round(h.yMax * s))
    f["hhea"].ascent = 224
    f["hhea"].descent = -32
    f["hhea"].lineGap = 0
    f["OS/2"].sTypoAscender = 224
    f["OS/2"].sTypoDescender = -32
    f["OS/2"].sTypoLineGap = 0
    f["OS/2"].usWinAscent = 224
    f["OS/2"].usWinDescent = 32
    f["OS/2"].sxHeight = int(a.height * 0.65)
    f["OS/2"].sCapHeight = a.height

    if a.family:
        for nid in (1, 4, 6, 16):
            for rec in f["name"].names:
                if rec.nameID == nid:
                    if nid == 6:
                        rec.string = f"{a.family}-Regular"
                    elif nid == 4:
                        rec.string = f"{a.family} Regular"
                    else:
                        rec.string = a.family

    f.save(a.dst)
    print(f"OK {a.dst}  upem=256  字形 {f['maxp'].numGlyphs}")


if __name__ == "__main__":
    main()
