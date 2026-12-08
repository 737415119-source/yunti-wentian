#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lua_syntax_lint.py —— 抓几种"括号配平检查抓不到"的语法错误。

为什么需要：
    lua_check.py 只查括号配平。下面这两类错误括号是配平的，它照样报 OK，
    但 Lua 根本编译不过 —— 进游戏就是「脚本编译报错」，一个字都跑不起来。

    ① 块注释的 `--` 被吃掉
          [[ ... ]]      ← 少了 --，Lua 当成一个孤立的长字符串
       真实事故：AI 用字符串手术往文件里插代码时，把 `--[[` 的 `--` 吃掉了。

    ② 两条语句被挤到一行
          e.x = 1    e.vx = 0     ← 换行被吃掉
       真实事故：同上，还是字符串手术。

    ③ 零宽字符 / 全角空格
       从网页或聊天窗口复制代码时容易混进来，肉眼完全看不见。

用法：
    python -X utf8 lua_syntax_lint.py 第一关_可玩原型_v1.00.lua
"""

import io
import re
import sys

# 反例：合法的、以 [[ 开头的情况（赋值长字符串）—— 我们不误报
OK_LONGSTRING = re.compile(r"=\s*\[=*\[")


def strip_line_comments_and_strings(line):
    """粗略去掉行注释和短字符串，用来判断"这一行有没有两条语句"。"""
    out, i, n = [], 0, len(line)
    while i < n:
        if line.startswith("--", i):
            break
        c = line[i]
        if c in "\"'":
            i += 1
            while i < n and line[i] != c:
                if line[i] == "\\":
                    i += 1
                i += 1
            i += 1
            out.append("S")
            continue
        out.append(c)
        i += 1
    return "".join(out)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    src = io.open(path, encoding="utf-8-sig").read()
    lines = src.split("\n")

    problems = []
    in_block = False     # 是否正处在 --[[ ... ]] 块注释里

    for i, raw in enumerate(lines, 1):
        line = raw.rstrip("\r")

        # 维护"当前是否在块注释里"。块注释内部的正文行不以 -- 开头，
        # 不做这个判断的话，中文注释里随便一句"xxx = yyy"都会被误报。
        was_in_block = in_block
        if in_block:
            if "]]" in line:
                in_block = False
            continue
        if "--[[" in line and "]]" not in line.split("--[[", 1)[1]:
            in_block = True
        if line.lstrip().startswith("--"):
            continue

        # ① 裸的长括号开头（缺少 --），且不是 "= [[...]]" 这种赋值
        m = re.match(r"^\s*(\[=*\[)", line)
        if m and not OK_LONGSTRING.search(line):
            problems.append((i, "块注释少了 `--`：这一行是 `%s`，Lua 会当成孤立的长字符串"
                             % m.group(1), line.strip()[:70]))

        # ② 同一行两条赋值语句
        #    ⚠️ 排除两类【合法】写法，否则误报：
        #       · 整行就是注释（以 -- 开头）
        #       · 用 ; 分隔的一行多语句（Lua 允许）
        stripped = line.lstrip()
        if not stripped.startswith("--") and ";" not in line:
            code = strip_line_comments_and_strings(line)
            if re.search(r"[\w\)\]]\s{2,}[A-Za-z_][\w\.\[\]]*\s*=\s*[^=]", code) \
                    and "==" not in code and "~=" not in code:
                problems.append((i, "两条语句挤在一行（换行被吃掉了？）", line.strip()[:70]))

        # ③ 关键字后面直接粘了东西（then_DEFAULT 这种）
        #    ★ 真实事故：做"部分字符串替换"时，把 `then\n boss.skin = ... or BOSS_SKIN`
        #      的前缀匹配掉了，剩下 `then_DEFAULT` —— Lua 报
        #      "'then' expected near 'then_DEFAULT'"，但括号是配平的，lua_check 看不出来。
        bad_kw = re.search(r"\b(then|else|end|do|repeat|return|and|or|not|in|local|"
                           r"function|if|while|for|until)_", line)
        if bad_kw:
            problems.append((i, "关键字 `%s` 后面粘了东西（字符串替换切坏了？）"
                             % bad_kw.group(1), line.strip()[:70]))

        # ④ 零宽字符 / 全角空格 / 不间断空格
        for ch, name in (("\u200b", "零宽空格"), ("\ufeff", "BOM"),
                         ("\u3000", "全角空格"), ("\u00a0", "不间断空格")):
            if ch in line:
                problems.append((i, "混入了%s（肉眼看不见，但 Lua 会报错）" % name,
                                 line.strip()[:70]))
                break

    print("文件        : %s" % path)
    print("检查行数    : %d" % len(lines))
    print()

    if not problems:
        print("✅ 没发现「括号配平查不出」的语法错误")
        return 0

    print("❌ 发现 %d 处会导致【脚本编译失败】的问题：" % len(problems))
    print()
    for ln, why, snippet in problems:
        print("   第 %d 行：%s" % (ln, why))
        print("            %s" % snippet)
    print()
    print("这些错误括号是配平的，lua_check.py 看不出来，但游戏里会直接")
    print("「脚本编译报错」，一个字都跑不起来。改完重跑。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
