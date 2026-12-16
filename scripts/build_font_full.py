#!/usr/bin/env python3
"""组一套"完整可校验"的 TTF：字表里每个字都有字形，缺的用参考字体借形。

用途：手机端（ColorOS 主题商店 DIY）会校验字体完整性，只有几百个字形的小样
会被拒。本脚本按字表补满，同时把 fsType/name/OS-2 这些校验项按规范写好。

用法：
  python3 build_font_full.py 字表.txt 输出.ttf [--vec 20_矢量/B01] \
      [--fallback ukai.ttc --fallback2 uming.ttc] [--family TestHand --version 0.2.0]
"""
import argparse
import glob
import json
import os
from datetime import date

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

UNITS = 1000
ASCENT, DESCENT = 880, -120
ASCII = [chr(i) for i in range(0x20, 0x7F)]


def read_chars(path):
    out = []
    seen = set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            for ch in line.split("#")[0]:
                if ch.isspace() or ch in seen:
                    continue
                seen.add(ch)
                out.append(ch)
    return out


def gb2312_chars():
    """GB2312 全部汉字（6763），保证任何系统校验字符串都有字形。"""
    out = []
    for hi in range(0xB0, 0xF8):
        for lo in range(0xA1, 0xFF):
            try:
                out.append(bytes([hi, lo]).decode("gb2312"))
            except UnicodeDecodeError:
                pass
    return out


def load_vec(indir):
    g = {}
    if not indir:
        return g
    for f in sorted(glob.glob(os.path.join(indir, "U+*.json"))):
        with open(f, encoding="utf-8") as fp:
            d = json.load(fp)
        g[d["char"]] = d
    return g


def cubic_to_glyph(contours):
    pen = TTGlyphPen(None)
    q = Cu2QuPen(pen, max_err=1.0, reverse_direction=False)
    for c in contours:
        segs = c["cubics"]
        if not segs:
            continue
        q.moveTo((segs[0][0], segs[0][1]))
        for s in segs:
            q.curveTo((s[2], s[3]), (s[4], s[5]), (s[6], s[7]))
        q.closePath()
    return pen.glyph()


def borrowed_glyph(font, ch):
    """从参考字体取字形，缩放到 upem=1000，返回 (glyph, advance)。"""
    cmap = font.getBestCmap()
    code = ord(ch)
    if code not in cmap:
        return None
    name = cmap[code]
    gs = font.getGlyphSet()
    pen = TTGlyphPen(None)
    scale = UNITS / font["head"].unitsPerEm
    rec = DecomposingRecordingPen(gs)
    gs[name].draw(TransformPen(rec, (scale, 0, 0, scale, 0, 0)))
    rec.replay(pen)
    adv = font["hmtx"][name][0] * scale
    return pen.glyph(), adv


def unicode_ranges(codes):
    """按 OS/2 规范置位 ulUnicodeRange1..4（cmap 覆盖的区块）。"""
    r = [0, 0, 0, 0]
    def setbit(b):
        r[b // 32] |= 1 << (b % 32)
    for c in codes:
        if c < 0x80: setbit(0)              # Basic Latin
        if 0x2000 <= c <= 0x206F: setbit(31)  # General Punctuation
        if 0x3000 <= c <= 0x303F: setbit(48)  # CJK Symbols and Punctuation
        if 0x4E00 <= c <= 0x9FFF: setbit(59)  # CJK Unified Ideographs
        if 0xFF00 <= c <= 0xFFEF: setbit(59)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chartable")
    ap.add_argument("out")
    ap.add_argument("--vec", default="")
    ap.add_argument("--fallback", default="/usr/share/fonts/truetype/arphic/ukai.ttc")
    ap.add_argument("--fallback2", default="/usr/share/fonts/truetype/arphic/uming.ttc")
    ap.add_argument("--family", default="TestHand")
    ap.add_argument("--family-cn", default="测试手写体")
    ap.add_argument("--version", default="0.2.0")
    ap.add_argument("--gb2312", action="store_true", help="补满 GB2312 6763 汉字，过完整性校验")
    a = ap.parse_args()

    chars = read_chars(a.chartable)
    if a.gb2312:
        seen = set(chars)
        for ch in gb2312_chars():
            if ch not in seen:
                seen.add(ch)
                chars.append(ch)
    for ch in ASCII:
        if ch not in chars:
            chars.append(ch)
    vec = load_vec(a.vec)
    fps = [TTFont(p, fontNumber=0) for p in (a.fallback, a.fallback2) if p and os.path.exists(p)]

    order = [".notdef"]
    glyphs, metrics = {}, {}
    n_vec = n_fb = 0

    # .notdef 用个空心方框
    pen = TTGlyphPen(None)
    pen.moveTo((90, -20)); pen.lineTo((90, 700)); pen.lineTo((910, 700))
    pen.lineTo((910, -20)); pen.closePath()
    pen.moveTo((160, 40)); pen.lineTo((160, 640)); pen.lineTo((840, 640))
    pen.lineTo((840, 40)); pen.closePath()
    glyphs[".notdef"] = pen.glyph()
    metrics[".notdef"] = (UNITS, 0)

    for ch in chars:
        gname = f"uni{ord(ch):04X}"
        if ch in vec:
            glyphs[gname] = cubic_to_glyph(vec[ch]["contours"])
            metrics[gname] = (UNITS if '\u4e00' <= ch <= '\u9fff' else
                              vec[ch].get("advance", UNITS), 0)
            n_vec += 1
        else:
            got = None
            for f in fps:
                got = borrowed_glyph(f, ch)
                if got:
                    break
            if not got:
                print("缺字形，跳过:", ch, hex(ord(ch)))
                continue
            g, adv = got
            glyphs[gname] = g
            metrics[gname] = (UNITS if '\u4e00' <= ch <= '\u9fff' else max(1, round(adv)), 0)
            n_fb += 1
        order.append(gname)

    fb = FontBuilder(UNITS, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=DESCENT, lineGap=0)
    cmap = {int(n[3:], 16): n for n in order if n != ".notdef"}
    fb.setupCharacterMap(cmap)
    fb.setupOS2(sTypoAscender=ASCENT, sTypoDescender=DESCENT, sTypoLineGap=0,
                usWinAscent=ASCENT, usWinDescent=-DESCENT,
                sxHeight=520, sCapHeight=700, achVendID="TEST",
                fsSelection=(1 << 6), usWeightClass=400, usWidthClass=5,
                fsType=0)
    fb.setupNameTable({
        "familyName": a.family,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{a.family}-Regular;{date.today():%Y%m%d}",
        "fullName": f"{a.family} Regular",
        "psName": f"{a.family}-Regular",
        "version": f"Version {a.version}",
        "manufacturer": "Handwriting pipeline",
        "designer": "Personal handwriting",
        "licenseDescription": "Personal use only",
        "copyright": "Personal handwriting project",
    })
    fb.setupPost()

    font = fb.font
    font["OS/2"].version = 4
    r1, r2, r3, r4 = unicode_ranges(cmap.keys())
    font["OS/2"].ulUnicodeRange1, font["OS/2"].ulUnicodeRange2 = r1, r2
    font["OS/2"].ulUnicodeRange3, font["OS/2"].ulUnicodeRange4 = r3, r4
    font["OS/2"].ulCodePageRange1 = 1 | (1 << 18)   # Latin-1 + GB2312
    font["OS/2"].ulCodePageRange2 = 0
    font["OS/2"].usDefaultChar = 0
    font["OS/2"].usBreakChar = 32
    font["OS/2"].usMaxContext = 1
    font["head"].lowestRecPPEM = 8
    font["head"].macStyle = 0
    # 中文名（简体，平台 3/1/2052 + 1/0/0）
    for lang, fam, sub, full in ((2052, a.family_cn, "常规体", a.family_cn + " 常规体"),
                                 (1033, a.family, "Regular", a.family + " Regular")):
        font["name"].setName(fam, 1, 3, 1, lang)
        font["name"].setName(sub, 2, 3, 1, lang)
        font["name"].setName(full, 4, 3, 1, lang)
        font["name"].setName(f"Version {a.version}", 5, 3, 1, lang)
        font["name"].setName(f"{a.family}-Regular", 6, 3, 1, lang)
        font["name"].setName(fam, 16, 3, 1, lang)
        font["name"].setName(sub, 17, 3, 1, lang)
    font.save(a.out)
    print(f"OK {a.out}  共 {len(order) - 1} 字形（手写 {n_vec}，借形 {n_fb}）")


if __name__ == "__main__":
    main()
