#!/usr/bin/env python3
"""基于一个现成、校验通过的参考字体，改家族名导出可安装 TTF。

思路：主题商店 DIY 的校验对字体结构很挑。我们自己用 FontBuilder 拼出来的
表（hmtx/post/OS-2 等）即使 fontTools 能打开，也可能被 stricter 的引擎拒掉。
这里直接复用系统参考字体已经验证过的全套表结构，只改名和字重字段，
最大限度降低格式被拒的概率。

用法：
  python3 make_installable.py 输出.ttf \
      [--source /usr/share/fonts/truetype/arphic/ukai.ttc] [--index 0]
"""
import argparse
from datetime import date

from fontTools.ttLib import TTFont


def set_name(font, nid, value, languages=((3, 1, 1033), (3, 1, 2052), (1, 0, 0))):
    for plat, enc, lang in languages:
        font["name"].setName(value, nid, plat, enc, lang)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--source", default="/usr/share/fonts/truetype/arphic/ukai.ttc")
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--family", default="TestHand")
    ap.add_argument("--family-cn", default="测试手写体")
    ap.add_argument("--version", default="0.3.0")
    a = ap.parse_args()

    f = TTFont(a.source, fontNumber=a.index)

    # 家族 / 样式改名（英中两套记录都写）
    set_name(f, 1, a.family)
    set_name(f, 16, a.family)
    set_name(f, 2, "Regular")
    set_name(f, 17, "Regular")
    set_name(f, 4, f"{a.family} Regular")
    set_name(f, 6, f"{a.family}-Regular")
    set_name(f, 3, f"{a.family}-Regular;{date.today():%Y%m%d}")
    set_name(f, 5, f"Version {a.version}")
    set_name(f, 13, "Personal use only")
    set_name(f, 14, "Personal use only")
    # 简体中文家族名
    f["name"].setName(a.family_cn, 1, 3, 1, 2052)
    f["name"].setName("常规体", 2, 3, 1, 2052)
    f["name"].setName(f"{a.family_cn} 常规体", 4, 3, 1, 2052)
    f["name"].setName(a.family_cn, 16, 3, 1, 2052)
    f["name"].setName("常规体", 17, 3, 1, 2052)

    o = f["OS/2"]
    o.fsType = 0                       # 可安装嵌入
    o.usWeightClass = 400
    o.fsSelection = 1 << 6             # REGULAR，不置粗体位
    f["head"].macStyle = 0

    f.save(a.out)
    print(f"OK {a.out}  字形 {f['maxp'].numGlyphs}  家族 {a.family} / {a.family_cn}")


if __name__ == "__main__":
    main()
