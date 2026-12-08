#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lua_table_sep_check.py —— 查「表元素之间漏了逗号」。

为什么必须单开一项（坑 #50，2026-10-17 实测）：
    为了压行数，数据表被塞成一行多个元素。有次合并整行时把元素间的逗号吃掉了：

        { shape="cloud", ... } { shape="cloud2", ... }

    这在 Lua 里是非法语法，进游戏报：
        main.lua:610: '}' expected (to close '{' at line 592) near '{'

    而当时的检查【一个都没抓住】：
        - 括号检查只数括号数量，这类错误括号是【配平】的
        - 语法检查是启发式，只管括号/关键字配对
    → 所以补这一项：在【去掉注释和字符串】之后，`}` 后面紧跟 `{` 一定非法
      （Lua 里没有以 `{` 开头的语句，两条语句之间不可能出现裸 `{`）。

用法：
    python -X utf8 lua_table_sep_check.py 第一关_可玩原型_v1.00.lua
"""
import re
import sys
from pathlib import Path


def strip_comments_strings(src):
    """把注释和字符串内容替换成空格（保留换行，行号不变）。"""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        # 行注释
        if src.startswith("--", i) and not src.startswith("--[[", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
            continue
        # 块注释（支持 == 级别）
        m = re.match(r"--\[(=*)\[", src[i:])
        if m:
            eq = m.group(1)
            close = "]" + eq + "]"
            j = src.find(close, i + len(m.group(0)))
            j = n if j < 0 else j + len(close)
            seg = src[i:j]
            out.append(re.sub(r"[^\n]", " ", seg))
            i = j
            continue
        # 字符串
        if c in "\"'":
            q = c
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == q:
                    j += 1
                    break
                j += 1
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    p = Path(sys.argv[1])
    targets = [p]
    side = p.parent / "artdata.lua"
    if side.exists() and side.resolve() != p.resolve():
        targets.append(side)

    total_bad = 0
    for tgt in targets:
        src = tgt.read_text(encoding="utf-8-sig")
        clean = strip_comments_strings(src)
        bad = []
        for m in re.finditer(r"\}\s*\{", clean):
            line = clean[:m.start()].count("\n") + 1
            bad.append((line, m.group(0)))
        if bad:
            total_bad += len(bad)
            print("❌ %s 有 %d 处表元素之间【漏了逗号】：" % (tgt.name, len(bad)))
            for line, frag in bad[:10]:
                print("   第 %5d 行  %s" % (line, frag.replace("\n", "\\n")))
            print("   修法：两者之间补一个逗号。")
        else:
            print("✅ %s：没有漏逗号的表元素" % tgt.name)

    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
