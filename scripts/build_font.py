#!/usr/bin/env python3
"""字形 JSON → TTF（Regular + Bold）

用法：
  python3 build_font.py 矢量目录 输出目录 --family TestHand --version 0.1.0 \
      [--fallback 系统字体.ttc --fallback-index 0]

- em = 1000，中文等宽 advance 1000
- 字库里没有的 ASCII / 标点，可从 fallback 字体临时借形（占位，之后用真手写替掉）
- 加粗版：轮廓多方向平移后求并集，近似膨胀，不会自交
"""
import argparse
import glob
import json
import math
import os
from datetime import date

import pathops
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

UNITS = 1000
ASCENT, DESCENT = 880, -120
DEFAULT_FALLBACK = "/usr/share/fonts/truetype/arphic/ukai.ttc"

ASCII = [chr(i) for i in range(0x20, 0x7F)]
CN_PUNCT = list("　、。，．；：？！“”‘’（）〔〕【】《》〈〉—…·～￥")
EXTRA = ASCII + CN_PUNCT


def load_glyphs(indir):
    glyphs = {}
    for f in sorted(glob.glob(os.path.join(indir, "U+*.json"))):
        with open(f, encoding="utf-8") as fp:
            g = json.load(fp)
        glyphs[g["char"]] = g
    return glyphs


def path_from_json(contours):
    p = pathops.Path()
    pen = p.getPen()
    for c in contours:
        segs = c["cubics"]
        if not segs:
            continue
        pen.moveTo((segs[0][0], segs[0][1]))
        for s in segs:
            pen.curveTo((s[2], s[3]), (s[4], s[5]), (s[6], s[7]))
        pen.closePath()
    p.simplify(fix_winding=True, keep_starting_points=False)
    return p


def path_from_font(font, ch, scale):
    """从 fallback 字体取轮廓，缩放到 em=1000。"""
    cmap = font.getBestCmap()
    code = ord(ch)
    if code not in cmap:
        return None
    name = cmap[code]
    gs = font.getGlyphSet()
    p = pathops.Path()
    pen = TransformPen(p.getPen(glyphSet=gs), (scale, 0, 0, scale, 0, 0))
    gs[name].draw(pen)
    p.simplify(fix_winding=True, keep_starting_points=False)
    adv = font["hmtx"][name][0] * scale
    return p, adv


def dilate(path, amount):
    """近似膨胀：向 16 个方向平移取并集。"""
    acc = pathops.Path()
    acc.addPath(path)
    for radius in (amount * 0.55, amount):
        for k in range(16):
            ang = 2 * math.pi * k / 16
            shifted = path.transform(translateX=radius * math.cos(ang),
                                     translateY=radius * math.sin(ang))
            acc = pathops.op(acc, shifted, pathops.PathOp.UNION,
                             fix_winding=True, keep_starting_points=True,
                             clockwise=True)
    return acc


def build(glyphs, out_path, family, style, bold=False, version="0.1.0",
          fallback=None):
    order = [".notdef"] + [f"uni{ord(c):04X}" for c in glyphs]
    glyph_dict, metrics = {}, {}
    borrowed = []

    for name in order:
        pen = TTGlyphPen(None)
        qpen = Cu2QuPen(pen, max_err=1.0, reverse_direction=False)
        if name == ".notdef":
            qpen.moveTo((80, -20))
            qpen.lineTo((80, 700))
            qpen.lineTo((920, 700))
            qpen.lineTo((920, -20))
            qpen.closePath()
            metrics[name] = (UNITS, 0)
        else:
            ch = chr(int(name[3:], 16))
            p = path_from_json(glyphs[ch]["contours"])
            if bold:
                p = dilate(p, 22)
            p.draw(qpen)
            metrics[name] = (glyphs[ch].get("advance", UNITS), 0)
        glyph_dict[name] = pen.glyph()

    # 占位字符：数字、标点、ASCII
    if fallback is not None:
        for ch in EXTRA:
            if ch in glyphs:
                continue
            got = path_from_font(fallback, ch, UNITS / fallback["head"].unitsPerEm)
            if not got:
                continue
            p, adv = got
            gname = f"uni{ord(ch):04X}"
            pen = TTGlyphPen(None)
            qpen = Cu2QuPen(pen, max_err=1.0, reverse_direction=False)
            if bold:
                p = dilate(p, 18)
            p.draw(qpen)
            glyph_dict[gname] = pen.glyph()
            metrics[gname] = (max(1, round(adv)), 0)
            order.append(gname)
            borrowed.append(ch)

    fb = FontBuilder(UNITS, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupGlyf(glyph_dict)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=DESCENT, lineGap=0)
    fb.setupCharacterMap({int(n[3:], 16): n for n in order if n != ".notdef"})
    fb.setupOS2(sTypoAscender=ASCENT, sTypoDescender=DESCENT, sTypoLineGap=0,
                usWinAscent=ASCENT, usWinDescent=-DESCENT,
                sxHeight=520, sCapHeight=700, achVendID="TEST",
                fsSelection=(1 << 5) if bold else (1 << 6),
                usWeightClass=700 if bold else 400)
    fb.setupNameTable({
        "familyName": family,
        "styleName": style,
        "uniqueFontIdentifier": f"{family}-{style};{date.today():%Y%m%d}",
        "fullName": f"{family} {style}",
        "psName": f"{family}-{style}",
        "version": f"Version {version}",
        "manufacturer": "Handwriting pipeline",
        "designer": "",
        "licenseDescription": "Personal use only",
    })
    fb.setupPost()
    if bold:                      # head.macStyle 的粗体位要和 OS/2 一致
        fb.font["head"].macStyle |= 1
    fb.save(out_path)
    return out_path, len(glyphs), len(borrowed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("indir")
    ap.add_argument("outdir")
    ap.add_argument("--family", default="TestHand")
    ap.add_argument("--version", default="0.1.0")
    ap.add_argument("--fallback", default=DEFAULT_FALLBACK)
    ap.add_argument("--fallback-index", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    glyphs = load_glyphs(a.indir)
    if not glyphs:
        raise SystemExit("没有矢量文件")
    fb = TTFont(a.fallback, fontNumber=a.fallback_index) if a.fallback else None
    for style, bold in (("Regular", False), ("Bold", True)):
        out = os.path.join(a.outdir, f"{a.family}-{style}.ttf")
        p, n, nb = build(glyphs, out, a.family, style, bold, a.version, fb)
        print(f"{style}: 手写 {n} 字 + 占位 {nb} 字符 → {p}")


if __name__ == "__main__":
    main()
