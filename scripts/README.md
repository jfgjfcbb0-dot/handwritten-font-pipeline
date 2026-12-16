# 流水线脚本

全部是 Python，跑在我这边的工作环境（Linux）。六个脚本，按顺序用。

## 1. `make_template.py` — 出母版模板
```bash
python3 make_template.py 40_字库工程/映射/练字总表_全.txt 00_母版书写/练字模板_3556字_11页.pdf
```
按 12mm 米字格排 A4（15 列 × 22 行，每页 330 格），每格左上角印序号，格内浅灰印目标字，四角有定位标（供拍照后透视校正）。参考字用 UMing CN TrueType（Noto CJK 是 CFF 轮廓，reportlab 不支持）。

## 1b. `make_charlists.py` — 生成字表与分页
```bash
python3 make_charlists.py
```
把易错字 + 通用规范一级常用字 + 0–9 + 标点合成 `练字总表_全.txt`，并按 330 字/页切成 `B01..B11_第N页_*.txt`。改字表先改这个脚本里的常量，再重跑它和上面的模板。

## 2. `seg_cells.py` — 拍照件 → 单字墨迹
```bash
python3 seg_cells.py 已回收/B01_第1页.jpg B01_第1页_330字.txt 10_切字/B01
```
找四角定位标做校正 → 按网格切格 → 光照归一化 → 二值 → 滤格线残渣和墨点 → 输出 `U+4F60_你.png` + `_manifest.json`（含空格清单）。

## 3. `vectorize.py` — 墨迹 → 轮廓
```bash
python3 vectorize.py 10_切字/B01 20_矢量/B01
```
4 倍放大后描迹，Chaikin 平滑 + Catmull-Rom 转 Bezier，按格子几何换算到 em=1000（格顶 800、格底 -100、中线 500），保留书写者自己的大小和位置。

## 4. `build_font.py` — 轮廓 → TTF
```bash
python3 build_font.py 20_矢量/B01 60_输出 --family TestHand --version 0.1.0
```
出 Regular 和 Bold 两版；Bold 用 16 方向平移求并集做膨胀，不会自交；缺的 ASCII / 标点从 `--fallback` 字体临时借形（占位，之后用真手写替掉）。

## 5. `preview.py` — 样张
```bash
python3 preview.py 60_输出 B01_第1页_330字.txt 70_预览
```
12/14/16/20/28pt × 两版字重，只用字库里已有的字拼样句，避免方框。

## 6. `make_synth_sheet.py` — 自检用假照片
```bash
python3 make_synth_sheet.py 00_母版书写/练字模板_3556字_11页.pdf B01_第1页_330字.txt /tmp/synth.jpg
```
用系统楷体按模板网格造一张带旋转、暗角、噪点的"假拍照件"，专门用来在没有真实母版时验证 2→5 步是否跑通。

## 换一批字怎么办

1. 把新字表丢进 `40_字库工程/映射/`，例如 `B02_常用300字.txt`。
2. 出模板 → 打印 → 朋友写完拍回来。
3. 切字目录换成 `10_切字/B02`，矢量、组库照跑。
4. 想合并多批：把各批 `20_矢量/B0x` 复制进同一个目录再跑 `build_font.py`（同名会覆盖，后放的生效）。
