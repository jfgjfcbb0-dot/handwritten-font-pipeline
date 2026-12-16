#!/usr/bin/env python3
"""拍照母版 → 单字墨迹图

用法：
  python3 seg_cells.py 照片.jpg 字表.txt 输出目录 [--batch B01]

依赖模板四角定位标做透视校正，按 15mm 网格切分，
输出 输出目录/U+4F60_你.png（白墨黑底，单字裁切到格子内）。
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

A4_W, A4_H = 210.0, 297.0          # mm
MARK, MARK_SIZE = 8.0, 3.0         # 定位标中心距纸边、边长（mm）
CELL, COLS, ROWS = 12.0, 15, 22
MARGIN_X = (A4_W - COLS * CELL) / 2
MARGIN_TOP = 12.0
INSET = 1.0                        # 切字时每边内缩（mm）
DPI = 300
PX = DPI / 25.4


def read_chars(path):
    chars = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("#")[0].strip()
            chars.extend(ch for ch in line if not ch.isspace())
    return chars


def find_marks(gray):
    """找四角/顶部中间的实心方块，返回 mm 坐标系下的四点。"""
    h, w = gray.shape
    _, dark = cv2.threshold(gray, 90, 255, cv2.THRESH_BINARY_INV)
    n, labels, stats, cents = cv2.connectedComponentsWithStats(dark, 8)
    cand = []
    for i in range(1, n):
        x, y, ww, hh, area = stats[i]
        if ww < 12 or hh < 12:
            continue
        ar = ww / hh
        fill = area / (ww * hh)
        if 0.7 < ar < 1.4 and fill > 0.75 and area > 300:
            cand.append((cents[i][0], cents[i][1], area))
    if len(cand) < 4:
        raise SystemExit(f"定位标只找到 {len(cand)} 个，检查是否拍到四角、是否光线太暗")
    # 面积取最大的几个，靠近四角的优先
    cand.sort(key=lambda c: -c[2])
    cand = cand[:8]
    corners = {}
    for cx, cy, _ in cand:
        side_x = "L" if cx < w / 2 else "R"
        side_y = "T" if cy < h / 2 else "B"
        if cy < h * 0.12:
            side_y = "T"
        key = side_y + side_x
        if key in corners:
            # 保留更靠角、面积更大的
            if corners[key][2] < _:
                corners[key] = (cx, cy, _)
        else:
            corners[key] = (cx, cy, _)
    for k in ("TL", "TR", "BL", "BR"):
        if k not in corners:
            raise SystemExit(f"缺定位标 {k}，请重拍，四个角都要入画")
    return {k: (corners[k][0], corners[k][1]) for k in corners}


def warp(img, marks):
    """透视校正到 A4 300dpi 标准画布。"""
    tw, th = int(A4_W * PX), int(A4_H * PX)
    src = np.float32([marks["TL"], marks["TR"], marks["BL"], marks["BR"]])
    dst = np.float32([[MARK * PX, MARK * PX],
                      [(A4_W - MARK) * PX, MARK * PX],
                      [MARK * PX, (A4_H - MARK) * PX],
                      [(A4_W - MARK) * PX, (A4_H - MARK) * PX]])
    M = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(img, M, (tw, th), flags=cv2.INTER_CUBIC,
                               borderValue=(255, 255, 255))


def ink_mask(cell_gray):
    """单格内提取墨迹：光照归一化 → 阈值 → 连通域过滤。

    格线和浅灰的参考字都比墨迹淡，用归一化后的固定上限阈值就能滤掉，
    不能用形态学去长横——那样会把「一」「二」「三」这类笔画删掉。
    """
    bg = cv2.medianBlur(cell_gray, 31)
    norm = cv2.divide(cell_gray, bg, scale=255)
    otsu, _ = cv2.threshold(norm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    thr = int(min(otsu, 170))
    _, ink = cv2.threshold(norm, thr, 255, cv2.THRESH_BINARY_INV)
    # 连通域：丢掉墨点、格线残渣
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink, 8)
    if n <= 1:
        return ink
    areas = stats[1:, cv2.CC_STAT_AREA]
    big = areas.max()
    keep = np.zeros_like(ink)
    for i in range(1, n):
        area = stats[i, cv2.CC_STAT_AREA]
        if area < max(30, 0.10 * big):
            continue
        x, y, w, h = stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP], \
            stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT]
        # 贴着格子边缘的细长条是格线
        if (w > cell_gray.shape[1] * 0.9 and h <= 3) or (h > cell_gray.shape[0] * 0.9 and w <= 3):
            continue
        keep[labels == i] = 255
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("charlist")
    ap.add_argument("outdir")
    ap.add_argument("--batch", default="")
    a = ap.parse_args()

    chars = read_chars(a.charlist)
    img = cv2.imread(a.photo)
    if img is None:
        sys.exit("读不到照片")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    marks = find_marks(gray)
    rect = warp(img, marks)
    rgray = cv2.cvtColor(rect, cv2.COLOR_BGR2GRAY)

    os.makedirs(a.outdir, exist_ok=True)
    batch = a.batch or os.path.splitext(os.path.basename(a.photo))[0].split("_")[0]
    meta, empty = [], []
    per_page = COLS * ROWS
    for idx, ch in enumerate(chars):
        row, col = divmod(idx % per_page, COLS)
        x0 = int((MARGIN_X + col * CELL + INSET) * PX)
        y0 = int((MARGIN_TOP + row * CELL + INSET) * PX)
        x1 = int((MARGIN_X + (col + 1) * CELL - INSET) * PX)
        y1 = int((MARGIN_TOP + (row + 1) * CELL - INSET) * PX)
        cell = rgray[y0:y1, x0:x1]
        ink = ink_mask(cell)
        ratio = (ink > 0).mean()
        name = f"U+{ord(ch):04X}_{ch}.png"
        if ratio < 0.004:
            empty.append(ch)
            continue
        cv2.imwrite(os.path.join(a.outdir, name), ink)
        meta.append({"char": ch, "code": f"U+{ord(ch):04X}", "file": name,
                     "ink_ratio": round(float(ratio), 4),
                     "size": [int(cell.shape[1]), int(cell.shape[0])]})

    with open(os.path.join(a.outdir, "_manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"batch": batch, "count": len(meta), "glyphs": meta,
                   "empty": empty}, f, ensure_ascii=False, indent=1)
    print(f"{batch}: 切出 {len(meta)} 字，空格 {len(empty)} 个 {''.join(empty)}")


if __name__ == "__main__":
    main()
