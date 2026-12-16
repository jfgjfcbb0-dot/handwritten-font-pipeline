#!/usr/bin/env python3
"""单字墨迹图 → 字形轮廓（JSON）

用法：
  python3 vectorize.py 切字目录 输出目录

坐标按「格子几何」换算，不做逐字缩放：
  15mm 格子 → 900 单位，格顶 y=800，格底 y=-100，格子中线 x=500。
这样书写者自己的大小、位置、重心都被保留，是手写体味道的来源。

输出 输出目录/U+4F60_你.json：
  {"char":"你","advance":1000,"contours":[{"outer":true,"cubics":[[x0,y0,x1,y1,x2,y2,x3,y3],...]}]}
"""
import argparse
import glob
import json
import os

import cv2
import numpy as np

EM = 1000
CELL_MM = 12.0
INSET_MM = 1.0
EM_PER_MM = 900 / CELL_MM      # 45 单位 / mm
TOP_EM = 800.0
UP = 4                          # 描迹前放大倍数
MIN_AREA_PX2 = 12               # 原图像素面积下限，滤掉墨点


def chaikin(pts, it=3):
    pts = np.asarray(pts, dtype=float)
    for _ in range(it):
        out = []
        n = len(pts)
        for i in range(n):
            p, q = pts[i], pts[(i + 1) % n]
            out.append(0.75 * p + 0.25 * q)
            out.append(0.25 * p + 0.75 * q)
        pts = np.array(out)
    return pts


def catmull_to_cubic(pts):
    """闭合折线 → 三次贝塞尔段（Catmull-Rom 转 Bezier）。"""
    n = len(pts)
    segs = []
    for i in range(n):
        p0, p1 = pts[(i - 1) % n], pts[i]
        p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = p1 + (p2 - p0) / 6.0
        c2 = p2 - (p3 - p1) / 6.0
        segs.append([p1[0], p1[1], c1[0], c1[1], c2[0], c2[1], p2[0], p2[1]])
    return segs


def signed_area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def to_em(px, py, mw, mh):
    mm_x = INSET_MM + px * ((CELL_MM - 2 * INSET_MM) / mw)
    mm_y = INSET_MM + py * ((CELL_MM - 2 * INSET_MM) / mh)
    return (EM / 2 + (mm_x - CELL_MM / 2) * EM_PER_MM,
            TOP_EM - mm_y * EM_PER_MM)


def vectorize(mask):
    up = cv2.resize(mask, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    up = cv2.GaussianBlur(up, (5, 5), 0)
    _, bw = cv2.threshold(up, 110, 255, cv2.THRESH_BINARY)
    contours, hier = cv2.findContours(bw, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if hier is None:
        return None
    hier = hier[0]

    polys = []
    for i, c in enumerate(contours):
        if abs(cv2.contourArea(c)) / (UP * UP) < MIN_AREA_PX2:
            continue
        approx = cv2.approxPolyDP(c, 0.9 * UP, True).reshape(-1, 2).astype(float)
        if len(approx) < 4:
            continue
        approx = approx / UP      # 回到原图像素坐标
        polys.append((hier[i][3] == -1, approx))
    if not polys:
        return None

    mh, mw = mask.shape[0], mask.shape[1]
    out = []
    for outer, approx in polys:
        pts = chaikin(approx)
        ex, ey = to_em(pts[:, 0], pts[:, 1], mw, mh)
        pts = np.stack([ex, ey], axis=1)
        a = signed_area(pts)
        # TrueType：外轮廓顺时针（y 向上时面积为负），内孔方向相反
        if (outer and a > 0) or ((not outer) and a < 0):
            pts = pts[::-1]
        out.append({"outer": bool(outer),
                    "cubics": [[round(v, 1) for v in seg]
                               for seg in catmull_to_cubic(pts)]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("indir")
    ap.add_argument("outdir")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    files = sorted(glob.glob(os.path.join(a.indir, "U+*.png")))
    ok, bad = 0, []
    for f in files:
        base = os.path.basename(f)[:-4]
        ch = base.split("_", 1)[1]
        mask = cv2.imread(f, 0)
        contours = vectorize(mask)
        if not contours:
            bad.append(ch)
            continue
        with open(os.path.join(a.outdir, base + ".json"), "w", encoding="utf-8") as fp:
            json.dump({"char": ch, "code": base.split("_")[0],
                       "advance": EM, "contours": contours},
                      fp, ensure_ascii=False)
        ok += 1
    print(f"矢量化 {ok} 字，失败 {len(bad)} {''.join(bad)}")


if __name__ == "__main__":
    main()
