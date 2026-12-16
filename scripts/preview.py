#!/usr/bin/env python3
"""预览样张：不同字号、长段落、两版字重对比

用法：
  python3 preview.py 字体目录 字表.txt 输出目录
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

CJK_FALLBACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
SIZES = [12, 14, 16, 20, 28]


def main():
    fdir, charlist, outdir = sys.argv[1:4]
    os.makedirs(outdir, exist_ok=True)
    chars = set()
    with open(charlist, encoding="utf-8") as f:
        for line in f:
            chars.update(c for c in line.split("#")[0].strip() if not c.isspace())

    # 只用字库里已有的字拼样句，避免方框
    pool = ("我们都会说这个人们到时会来，地大物博。中国人和他们做事情，"
            "不能只想着从小到大的好处。")
    sample = "".join(c for c in pool if c in chars)
    if len(sample) < 8:
        sample = "".join(sorted(chars))[:40]
    print("样句:", sample, f"({len(sample)} 字)")

    W = 1000
    rows = []
    for style in ("Regular", "Bold"):
        path = os.path.join(fdir, f"TestHand-{style}.ttf")
        if not os.path.exists(path):
            continue
        for size in SIZES:
            f = ImageFont.truetype(path, size)
            lines, cur = [], ""
            for ch in sample:
                if f.getlength(cur + ch) > W - 80:
                    lines.append(cur)
                    cur = ch
                else:
                    cur += ch
            lines.append(cur)
            rows.append((style, size, lines, f))

    metrics = [(0, 0)]
    h = 30
    blocks = []
    for style, size, lines, f in rows:
        bh = int(size * 1.9 * len(lines)) + 26
        blocks.append((style, size, lines, f, h, bh))
        h += bh
    img = Image.new("RGB", (W + 100, h + 40), (255, 255, 255))
    d = ImageDraw.Draw(img)
    label_font = ImageFont.truetype(CJK_FALLBACK, 13)
    for style, size, lines, f, y, bh in blocks:
        d.rectangle([20, y, W + 80, y + bh], outline=(232, 232, 232))
        d.text((28, y + 4), f"{style} {size}pt", font=label_font, fill=(150, 150, 150))
        ty = y + 22
        for ln in lines:
            d.text((60, ty), ln, font=f, fill=(25, 25, 25))
            ty += int(size * 1.9)
    out = os.path.join(outdir, "样张_字号与字重.png")
    img.save(out)
    print("→", out, img.size)


if __name__ == "__main__":
    main()
