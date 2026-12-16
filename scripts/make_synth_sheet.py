#!/usr/bin/env python3
"""流水线自检用：造一张"假照片"

把字表里的字用系统楷体写进模板网格，再加轻微旋转、模糊、暗角，
模拟朋友拍照回来的样子，用来验证 切字→矢量→组字库 全程是否跑得通。
真实母版到了就不用它了。

用法：python3 make_synth_sheet.py 模板.pdf 字表.txt 输出.jpg
"""
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PX = 300 / 25.4
CELL, COLS, ROWS = 12.0, 15, 22
MARGIN_X, MARGIN_TOP = 12.0, 12.0
FONT_PATH = "/usr/share/fonts/truetype/arphic/ukai.ttc"
# 字面高度约为格子的 0.8（真实手写通常写满九成）
FACE = 0.80


def read_chars(path):
    chars = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("#")[0].strip()
            chars.extend(ch for ch in line if not ch.isspace())
    return chars


def main():
    pdf, charlist, out = sys.argv[1:4]
    chars = read_chars(charlist)
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["pdftoppm", "-png", "-r", "300", "-f", "2", "-l", "2",
                        pdf, f"{td}/p"], check=True)
        import glob
        base = Image.open(glob.glob(f"{td}/p-*.png")[0]).convert("L")

    d = ImageDraw.Draw(base)
    size = int(CELL * PX * FACE)
    font = ImageFont.truetype(FONT_PATH, size)
    for idx, ch in enumerate(chars):
        row, col = divmod(idx % (COLS * ROWS), COLS)
        cx = (MARGIN_X + (col + 0.5) * CELL) * PX
        cy = (MARGIN_TOP + (row + 0.5) * CELL) * PX
        box = d.textbbox((0, 0), ch, font=font)
        w, h = box[2] - box[0], box[3] - box[1]
        d.text((cx - w / 2 - box[0], cy - h / 2 - box[1]), ch, font=font, fill=35)

    img = np.array(base)
    h, w = img.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), 1.2, 0.99)
    M[0, 2] += 18
    M[1, 2] -= 12
    img = cv2.warpAffine(img, M, (w, h), borderValue=235)
    yy, xx = np.mgrid[0:h, 0:w]
    vign = 1 - 0.28 * (((xx - w / 2) ** 2 / (w / 2) ** 2 + (yy - h / 2) ** 2 / (h / 2) ** 2) ** 1.2)
    img = np.clip(img.astype(float) * vign, 0, 255).astype(np.uint8)
    img = cv2.GaussianBlur(img, (3, 3), 0)
    img = np.clip(img + np.random.normal(0, 3, img.shape), 0, 255).astype(np.uint8)
    cv2.imwrite(out, img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print("合成假照片", out, img.shape)


if __name__ == "__main__":
    main()
