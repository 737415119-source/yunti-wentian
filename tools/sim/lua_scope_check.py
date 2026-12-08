#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lua_scope_check.py —— 找出「局部变量在声明之前被使用」的静默 bug。

为什么需要这个：
    Lua 里如果某处引用的名字【还没有】被 local 声明过，
    它会被当成一个【全局变量】。读它是 nil，调用它就是
    "attempt to call a nil value"。而如果这行恰好是回调的最后一句，
    表面上完全看不出问题 —— 我们就在 hideBanner 上栽过一次。

本脚本做的事：
    1. 把注释和字符串字面量挖空（保留行号），避免误报
    2. 收集所有【顶层】local 声明（local X / local function X）
    3. 找出每个名字在它自己的声明行【之前】出现的所有位置
       —— 这些位置引用的其实是全局变量，几乎必然是 bug

用法：
    python -X utf8 lua_scope_check.py 第一关_可玩原型_v1.00.lua
"""

import re
import sys


def blank_comments_and_strings(src: str) -> str:
    """把注释与字符串内容替换成等长的空格，保留换行与偏移。"""
    out = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]

        # ---- 长括号（块注释 / 长字符串）----
        m = re.match(r"--\[(=*)\[", src[i:])
        if m:
            eq = m.group(1)
            close = "]" + eq + "]"
            j = src.find(close, i + len(m.group(0)))
            j = n if j == -1 else j + len(close)
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
            continue

        m = re.match(r"\[(=*)\[", src[i:])
        if m:
            eq = m.group(1)
            close = "]" + eq + "]"
            j = src.find(close, i + len(m.group(0)))
            j = n if j == -1 else j + len(close)
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
            continue

        # ---- 行注释 ----
        if src.startswith("--", i):
            j = src.find("\n", i)
            j = n if j == -1 else j
            out.append(" " * (j - i))
            i = j
            continue

        # ---- 普通字符串 ----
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


DECL_RE = re.compile(r"^local\s+(.*)$")
IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def parse_local_names(line: str):
    """从一行顶层 `local ...` 里解析出它声明的【全部】名字。

    需要处理三种写法：
        local a, b, c = ...
        local function foo(...)      -- 名字是 foo
        local a                      -- 单个
    `local a, b = f()` 里等号右边不算声明，要先切掉。
    """
    body = DECL_RE.match(line).group(1).strip()
    if body.startswith("function "):
        name = body[len("function "):].split("(")[0].strip()
        return [name] if IDENT_RE.match(name) else []

    lhs = body.split("=", 1)[0]          # 只取等号左边
    names = []
    for part in lhs.split(","):
        part = part.strip().split(":", 1)[0].strip()
        if IDENT_RE.match(part):
            names.append(part)
    return names

# 只关心这些"提前声明"很关键的名字（可按需扩充）。
# 留空 = 检查所有顶层 local。
FOCUS = []

LUA_KEYWORDS = {
    "and", "break", "do", "else", "elseif", "end", "false", "for", "function",
    "goto", "if", "in", "local", "nil", "not", "or", "repeat", "return",
    "then", "true", "until", "while",
}

# 这些是 Lua 标准库 / 平台全局，本来就不是 local
KNOWN_GLOBALS = {
    "print", "pcall", "xpcall", "error", "assert", "type", "tostring",
    "tonumber", "pairs", "ipairs", "next", "select", "setmetatable",
    "getmetatable", "rawget", "rawset", "rawequal", "rawlen", "unpack",
    "table", "string", "math", "os", "io", "coroutine", "debug", "utf8",
    "game", "script", "Color", "Enum", "Vector3", "Vector2", "Quaternion",
    "OnInit", "OnStart", "OnEnable", "OnDisable", "OnUpdate",
    "OnLevelUpdate", "OnDestroy",
    "countAliveEnemies", "sx", "sy",
}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    # utf-8-sig：顺手吃掉 BOM。PowerShell 的 Set-Content -Encoding UTF8 会写 BOM，
    # 带 BOM 时第一行开头的 `local ...` 会匹配不上，整行声明被漏掉。
    with open(path, encoding="utf-8-sig") as f:
        raw = f.read()

    masked = blank_comments_and_strings(raw)
    lines = masked.split("\n")

    # ---- 1. 收集顶层 local 声明 ----
    #   "顶层" = 行首没有缩进。缩进的 local 多是函数内的临时变量，
    #   它们的作用域分析太复杂，这里只做最有价值的那一类检查。
    decls = {}          # name -> 首次声明行号(1-based)
    for idx, line in enumerate(lines, start=1):
        if line[:1] in (" ", "\t"):
            continue
        if not DECL_RE.match(line):
            continue
        for name in parse_local_names(line):
            if name not in decls:
                decls[name] = idx

    if FOCUS:
        decls = {k: v for k, v in decls.items() if k in FOCUS}

    # ---- 2. 逐行找引用 ----
    problems = []
    for name, decl_line in decls.items():
        if name in LUA_KEYWORDS or name in KNOWN_GLOBALS:
            continue
        pat = re.compile(r"(?<![A-Za-z0-9_.:])" + re.escape(name) + r"(?![A-Za-z0-9_])")
        for idx, line in enumerate(lines, start=1):
            if idx >= decl_line:
                break
            for m in pat.finditer(line):
                # 跳过 `boss = {` 这种"表字段 / 赋值目标"，它们不是变量引用
                rest = line[m.end():]
                if re.match(r"\s*=(?!=)", rest):
                    continue
                problems.append((idx, name, decl_line, line.strip()[:90]))

    # ---- 3. 报告 ----
    total = len(decls)
    print(f"文件        : {path}")
    print(f"顶层 local  : {total} 个")
    print()

    if not problems:
        print("✅ 没发现「局部变量在声明前被使用」的问题")
        print("   （检查的是行首无缩进的顶层 local；缩进的临时变量不在此列）")
        return 0

    problems.sort()
    print(f"❌ 发现 {len(problems)} 处【声明前引用】—— 这些名字会被当成全局变量（nil）：")
    print()
    print(f"{'行号':>6}  {'名字':<22} {'声明于':>6}  代码")
    print("-" * 100)
    for idx, name, decl_line, snippet in problems:
        print(f"{idx:>6}  {name:<22} {decl_line:>6}  {snippet}")
    print()
    print("修法：把该名字加进文件顶部的提前声明，例如")
    print("      local abortAttack, onPlayerDown")
    print("      然后把 `local function foo()` 改成 `foo = function()`")
    return 1


if __name__ == "__main__":
    sys.exit(main())
