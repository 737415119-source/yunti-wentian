#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lua_field_check.py —— 找出「给一个从未初始化的表字段赋值」的 bug。

为什么需要这个：
    真实事故（2026-09-26）：
        hint.pipBg 这个字段【从来没被初始化过】，
        代码里直接写了  hint.pipBg[i] = newImage(...)
        → Lua 报 "attempt to index a nil value (field 'pipBg')"
        → buildScene 中断 → OnStart 中断 → EnableExtra 从没被调用
        → 整个游戏【完全动不了】，而且屏幕上还能看到一部分控件，很难判断死在哪。

    这一类 bug 的两个特征：
      ① 括号平衡、局部变量声明顺序检查都【查不出来】（不是那类问题）
      ② 一旦发生在启动流程里，症状是"整个游戏卡死"，不是局部报错

判定规则：
    对每个【文件级表】（local NAME = {...}）收集它的字段，然后检查：
      · 直接赋值  NAME.FIELD = ...          → 这个字段被初始化了 ✅
      · 下标赋值  NAME.FIELD[i] = ...       → 【不算】初始化！需要别处有直接赋值
      · 表构造里  NAME = { FIELD = <非 nil> } → 算初始化
      · 只读      x = NAME.FIELD            → 不影响判定
    最后报告：被下标赋值或读取、但【从来没有被直接赋值】的字段。

用法：
    python -X utf8 lua_field_check.py 第一关_可玩原型_v1.00.lua
"""

import re
import sys
import luasrc


def blank_comments_and_strings(src: str) -> str:
    """把注释与字符串内容替换成等长空格，保留行号（和 lua_scope_check 同一套）。"""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]

        m = re.match(r"--\[(=*)\[", src[i:])
        if m:
            close = "]" + m.group(1) + "]"
            j = src.find(close, i + len(m.group(0)))
            j = n if j == -1 else j + len(close)
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
            continue

        m = re.match(r"\[(=*)\[", src[i:])
        if m:
            close = "]" + m.group(1) + "]"
            j = src.find(close, i + len(m.group(0)))
            j = n if j == -1 else j + len(close)
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
            continue

        if src.startswith("--", i):
            j = src.find("\n", i)
            j = n if j == -1 else j
            out.append(" " * (j - i))
            i = j
            continue

        if c in "\"'":
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == c:
                    j += 1
                    break
                if src[j] == "\n":
                    break
                j += 1
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
            continue

        out.append(c)
        i += 1
    return "".join(out)


TOP_TABLE_RE = re.compile(r"^(?:local\s+)?([A-Za-z_]\w*)\s*=\s*\{")
IDENT = r"[A-Za-z_]\w*"
NAME_RE = re.compile(r"(?<![A-Za-z0-9_.:])([A-Za-z_]\w*)\." + r"([A-Za-z_]\w*)")


def collect_top_tables(lines):
    """文件级 local NAME = { ... } → 名字集合"""
    names = set()
    for line in lines:
        m = TOP_TABLE_RE.match(line)
        if m:
            names.add(m.group(1))
    return names


def collect_literal_keys(src, names):
    """从 NAME = { FIELD = 非nil, ... } 里收集【真的给了值】的字段。"""
    inited = set()
    for name in names:
        for m in re.finditer(r"\b" + name + r"\s*=\s*\{", src):
            # 用括号配对取到整个表体
            depth, j = 0, m.end() - 1
            while j < len(src):
                if src[j] == "{":
                    depth += 1
                elif src[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            body = src[m.end():j]
            for km in re.finditer(r"(?<![A-Za-z0-9_.:])(" + IDENT + r")\s*=\s*([^,}\n]+)", body):
                key, val = km.group(1), km.group(2).strip()
                if val not in ("nil", "false"):     # 给 nil 等于没给
                    inited.add((name, key))
    return inited


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    raw = luasrc.read_combined(path)
    masked = blank_comments_and_strings(raw)
    lines = masked.split("\n")

    names = collect_top_tables(lines)
    if not names:
        print("没找到文件级表，无法检查")
        return 0

    inited = collect_literal_keys(masked, names)

    # ---- 收集"直接赋值"： NAME.FIELD = ...  或  NAME.A, NAME.B = ... ----
    direct = set()
    for m in re.finditer(r"(?<![A-Za-z0-9_.:])([A-Za-z_]\w*)\.(" + IDENT + r")\s*(,|=[^=])", masked):
        name, field, tail = m.group(1), m.group(2), m.group(3)
        if name not in names:
            continue
        if tail != "=":                      # NAME.A, ... 这种多赋值，先记下来
            direct.add((name, field))
            continue
        direct.add((name, field))

    # 多赋值左边有多个： NAME.a, NAME.b = ...
    for m in re.finditer(r"((?:" + IDENT + r"\." + IDENT + r"\s*,\s*)+" + IDENT + r"\." + IDENT + r")\s*=", masked):
        for pm in re.finditer(r"(" + IDENT + r")\.(" + IDENT + r")", m.group(1)):
            if pm.group(1) in names:
                direct.add((pm.group(1), pm.group(2)))

    safe = inited | direct

    # ---- 找所有被使用的字段 ----
    usage = {}          # (name, field) -> [行号...]
    for idx, line in enumerate(lines, start=1):
        for m in NAME_RE.finditer(line):
            name, field = m.group(1), m.group(2)
            if name not in names:
                continue
            usage.setdefault((name, field), []).append(idx)

    # ---- 报告 ----
    bad = []
    for (name, field), lns in usage.items():
        if (name, field) in safe:
            continue
        bad.append((lns[0], name, field, len(lns)))

    print(f"文件        : {path}")
    print(f"文件级表    : {len(names)} 个")
    print(f"已初始化的字段: {len(safe)} 个")
    print()

    if not bad:
        print("✅ 没有发现「给未初始化的表字段赋值」的问题")
        return 0

    bad.sort()
    print(f"❌ 发现 {len(bad)} 个字段【被使用但从未直接赋值】—— 一旦执行到就是 nil 错误：")
    print()
    print(f"{'首次出现':>8}  {'表':<10} {'字段':<14} {'出现次数':>6}")
    print("-" * 60)
    for line, name, field, cnt in bad:
        print(f"{line:>8}  {name:<10} {field:<14} {cnt:>6}")
    print()
    print("注意：`NAME.FIELD[i] = ...` 这种【下标赋值不算初始化】——")
    print("      它要求 FIELD 本身已经是个表。必须先在别处写 `NAME.FIELD = {}`。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
