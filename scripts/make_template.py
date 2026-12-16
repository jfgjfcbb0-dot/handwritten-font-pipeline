#!/usr/bin/env python3
"""生成母版书写模板 PDF（A4，12mm 米字格，15 列 × 22 行，每页 330 格）。

用法：python3 make_template.py 字符表.txt 输出.pdf
每格左上角印序号，格内浅灰印目标字做参考，格子为米字格。
"""
import sys, os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

CELL = 12 * mm
COLS = 15
ROWS = 22
MARGIN_X = (A4[0] - COLS * CELL) / 2
MARGIN_TOP = 12 * mm
# 用 TrueType 宋体（覆盖省略号、引号等标点；STSong-Light 缺部分字形，Noto 是 CFF 不支持）
FONT_PATH = "/usr/share/fonts/truetype/arphic/uming.ttc"
FONT = "UMingCN"
pdfmetrics.registerFont(TTFont(FONT, FONT_PATH, subfontIndex=0))

GUIDE = (0.82, 0.82, 0.82)
LABEL = (0.55, 0.55, 0.55)
TRACE = (0.86, 0.86, 0.86)

# 四角定位标：实心方块，中心距纸边 8mm，用于拍摄后透视校正
MARK = 8 * mm
MARK_SIZE = 3 * mm


def corner_marks(c):
    c.setFillColorRGB(0, 0, 0)
    for x in (MARK, A4[0] - MARK):
        for y in (MARK, A4[1] - MARK):
            c.rect(x - MARK_SIZE / 2, y - MARK_SIZE / 2, MARK_SIZE, MARK_SIZE,
                   stroke=0, fill=1)
    # 顶部中间再加一个，防止上下翻转
    c.rect(A4[0] / 2 - MARK_SIZE / 2, A4[1] - MARK - MARK_SIZE / 2,
           MARK_SIZE, MARK_SIZE, stroke=0, fill=1)


def mi_grid(c, x, y, s):
    c.setStrokeColorRGB(*GUIDE)
    c.setLineWidth(0.3)
    c.rect(x, y, s, s)
    c.setDash(2, 2)
    c.line(x + s / 2, y, x + s / 2, y + s)
    c.line(x, y + s / 2, x + s, y + s / 2)
    c.line(x, y, x + s, y + s)
    c.line(x, y + s, x + s, y)
    c.setDash()


def read_chars(path):
    chars = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("#")[0].strip()
            chars.extend(ch for ch in line if not ch.isspace())
    return chars


def cover(c, chars, batch):
    w, h = A4
    c.setFont(FONT, 20)
    c.setFillColorRGB(0, 0, 0)
    c.drawCentredString(w / 2, h - 28 * mm, "手写母版书写说明")
    c.setFont(FONT, 10)
    lines = [
        f"批次：{batch}    本批字数：{len(chars)}    总页数：{1 + (len(chars) + COLS * ROWS - 1) // (COLS * ROWS)}",
        "",
        "一、用纸与笔",
        "  按 A4 实际尺寸 100% 打印（不要选“适合页面”），纸张 80g 以上普通打印纸即可。",
        "  中性笔 0.5–0.7mm，黑色或深蓝，同一批请用同一支笔。",
        "",
        "二、怎么写",
        "  1. 每个字写在格子正中央，写满约九成格宽，不要顶格、不要出格。",
        "  2. 一笔写完一个字，不要描、不要修、不要连笔。",
        "  3. 屏幕上看到的倾角、粗细会被保留，请保持和参考图一致的略斜、细笔、工整。",
        "  4. 每格左上角的浅灰小字只是提示“这格写哪个字”，不要照着描，按自己习惯写。",
        "  5. 字体大小要统一：所有字的最高点和最低点尽量落在相近高度。",
        "  6. 写错了就在旁边重写一个更大的字，并在格子角上标“×”，不要涂改原格。",
        "",
        "三、怎么交回",
        "  1. 拍平：纸张放桌面，手机与纸面平行，四个角都在画面内，不要有阴影和反光。",
        "  2. 光线均匀，白天靠窗或顶灯，别开闪光灯。",
        "  3. 分辨率尽量高，拍完先自己看清楚每个笔画是否发虚。",
        "  4. 文件名格式：B01_第1页.jpg … B01_第11页.jpg（页号对应模板上的第 N 页）。",
        "  5. 多页按顺序拍，一页一张，不要拼图、不要裁切、不要美颜滤镜。",
        "",
        "四、备注",
        "  · 这批共 11 页（一级常用字 + 易错字 + 数字 + 标点），按页写、按页回传，不用一次写完。",
        "  · 写完回传后，我先出一版 TTF 装到手机上验效果；二级以后的字和缺字，用部件拼合补，不再逐字手写。",
        "  · 部件（偏旁）之后会单独给：氵 亻 扌 讠 忄 宀 艹 辶 女 口 日 月 木 火 土 王 钅 阝 等，",
        "    这些是拼合其他字用的，写法要和其他字完全一致。",
    ]
    y = h - 45 * mm
    for line in lines:
        c.drawString(MARGIN_X, y, line)
        y -= 6.2 * mm


def grid_pages(c, chars, batch):
    per_page = COLS * ROWS
    pages = (len(chars) + per_page - 1) // per_page
    for p in range(pages):
        c.showPage()
        corner_marks(c)
        c.setFont(FONT, 9)
        c.setFillColorRGB(*LABEL)
        c.drawString(MARGIN_X, A4[1] - 12 * mm,
                     f"{batch}  第 {p + 1} 页 / 共 {pages} 页   每格 12mm 米字格   请按 100% 比例打印")
        c.drawRightString(A4[0] - MARGIN_X, A4[1] - 12 * mm, f"共 {len(chars)} 字")
        for i in range(per_page):
            idx = p * per_page + i
            row, col = divmod(i, COLS)
            x = MARGIN_X + col * CELL
            y = A4[1] - MARGIN_TOP - (row + 1) * CELL
            mi_grid(c, x, y, CELL)
            if idx < len(chars):
                c.setFont(FONT, 4)
                c.setFillColorRGB(*LABEL)
                c.drawString(x + 0.8 * mm, y + CELL - 2.8 * mm, str(idx + 1))
                c.setFont(FONT, 8.5)
                c.setFillColorRGB(*TRACE)
                c.drawCentredString(x + CELL / 2, y + CELL / 2 - 3.2, chars[idx])


def main():
    src, out = sys.argv[1], sys.argv[2]
    batch = os.path.splitext(os.path.basename(src))[0]
    chars = read_chars(src)
    c = canvas.Canvas(out, pagesize=A4)
    c.setTitle(f"{batch} 手写母版模板")
    corner_marks(c)
    cover(c, chars, batch)
    grid_pages(c, chars, batch)
    c.save()
    print(f"OK {out}  {len(chars)} 字")


if __name__ == "__main__":
    main()
