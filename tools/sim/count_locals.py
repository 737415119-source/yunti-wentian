#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
count_locals.py —— 数【顶层 local 变量】的数量。

为什么需要（坑 #49，2026-10-17 实测）：
    Lua 5.3 每个函数最多 200 个局部变量。客户端脚本的【主块】也算一个函数，
    所以顶层 `local` 攒到 200 个就会编译失败：

        main.lua:4514: too many local variables (limit is 200) in main function

    ⚠️ 这个和「5000 行截断」是两回事，行数检查完全查不出来。
      也必须提前预警，因为进游戏才报错。

用法：
    python -X utf8 count_locals.py 第一关_可玩原型_v1.00.lua
"""
import re
import sys
from pathlib import Path

LIMIT = 200
WARN_AT = 185   # 留 15 个余量给日常改动


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = Path(sys.argv[1]).read_text(encoding="utf-8-sig").splitlines()

    names = []
    in_block = False
    for ln, line in enumerate(src, 1):
        stripped = line.strip()
        # 跳过块注释
        if in_block:
            if "]]" in stripped:
                in_block = False
            continue
        if stripped.startswith("--[["):
            if "]]" not in stripped[4:]:
                in_block = True
            continue
        # 只认【第 0 列】的 local —— 顶层声明都是顶格写的，
        # 函数体内的带缩进，不计入主块的作用域。
        if not re.match(r"^local\b", line):
            continue
        rest = line[5:].strip()
        if rest.startswith("function"):
            names.append((ln, rest[8:].split("(")[0].strip() or "?"))
            continue
        # local a, b, c = ...
        head = rest.split("=")[0]
        for part in head.split(","):
            nm = part.strip()
            if nm:
                names.append((ln, nm))

    n = len(names)
    print("顶层 local 变量：%d 个（上限 %d，余量 %d）" % (n, LIMIT, LIMIT - n))
    if n >= LIMIT:
        print("❌ 已经超了 —— 进游戏会报 too many local variables，编译不通过。")
        print("   最近的 10 个：")
        for ln, nm in names[-10:]:
            print("     第 %5d 行  %s" % (ln, nm))
        return 1
    if n >= WARN_AT:
        print("⚠️ 接近上限，再加顶层 local 之前先合并或改成全局表。")
        return 0
    print("✅ 还有余量")
    return 0


if __name__ == "__main__":
    sys.exit(main())
