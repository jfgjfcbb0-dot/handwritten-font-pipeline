#!/usr/bin/env python3
"""生成练字/字库字表：易错字优先 → 一级常用字 → 数字标点，按页拆分。

输入：
  _源_通用规范一级3500字.txt   通用规范一级字表（按笔画序）
输出：
  练字总表_全.txt             合并总表（注释不计入字形）
  B01_第1页_330字.txt ...     每页一份，回传照片按页对应
"""
import os

PAGE = 330
HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(HERE, "..", "40_字库工程", "映射")

# 高考常见易错单字（优先写）
CUO = list("拜暴博搏弛驰辍粹萃瘁赅概犷撼憾即既葺赡瞻纂篡砭躁燥赃脏竣峻筹"
            "拙绌磋蹉耽诋玷妨辐幅叠迭贬戮挛孪祟尝溯券鹜骛徙渲宣瑕暇宵暄喧"
            "裹果侯候蓝兰姆拇腊蜡溃匮赢炙灸歧岐糜靡馨罄缄戒诫戎戌戍戊冗"
            "膺赝羸嬴渝犹作坐")

DIGITS = list("0123456789")
PUNCT = list("，。、；：？！“”‘’（）【】《》〈〉—…·～￥「」『』〔〕")


def read_source():
    chars = []
    with open(os.path.join(MAP, "_源_通用规范一级3500字.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.split("#")[0].strip()
            chars.extend(c for c in line if not c.isspace())
    return chars


def main():
    level1 = read_source()
    seen = set()
    ordered = []
    for c in CUO + level1:
        if c not in seen:
            seen.add(c)
            ordered.append(c)
    symbols = DIGITS + PUNCT
    total = ordered + symbols

    os.makedirs(MAP, exist_ok=True)
    # 清掉旧分页表
    for f in os.listdir(MAP):
        if f.startswith("B0") or f.startswith("练字总表"):
            os.remove(os.path.join(MAP, f))

    with open(os.path.join(MAP, "练字总表_全.txt"), "w", encoding="utf-8") as f:
        f.write(f"# 练字/字库总表：易错字 {len(CUO)} + 常用字 {len(ordered) - len(CUO)} "
                 f"+ 数字 {len(DIGITS)} + 标点 {len(PUNCT)}，共 {len(total)} 个\n")
        for i in range(0, len(total), 30):
            f.write("".join(total[i:i + 30]) + "\n")

    pages = (len(total) + PAGE - 1) // PAGE
    for p in range(pages):
        chunk = total[p * PAGE:(p + 1) * PAGE]
        with open(os.path.join(MAP, f"B{p + 1:02d}_第{p + 1}页_{len(chunk)}字.txt"),
                  "w", encoding="utf-8") as f:
            f.write(f"# 第 {p + 1} 页，{len(chunk)} 字\n")
            for i in range(0, len(chunk), 30):
                f.write("".join(chunk[i:i + 30]) + "\n")
    print(f"总 {len(total)} 个，{pages} 页，每页 {PAGE}")


if __name__ == "__main__":
    main()
