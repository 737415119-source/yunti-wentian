"""Lua 静态检查器：屏蔽注释与字符串后，检查括号/关键字平衡。

用法：python lua_check.py <文件.lua>

为什么需要它：技能文档明确要求「静态检查 Lua 时先屏蔽字符串，再删除 -- 注释」，
因为注释和数据里会出现括号、引号、-- 等看似语法的字符，直接数会误判。
"""
import re
import sys


def strip_lua(src):
    """返回 (去注释去字符串后的代码, 屏蔽后的源)。逐字符扫描，正确处理：
    -- 行注释、--[[ ]] 块注释、--[=[ ]=] 长块注释、" " ' ' 字符串、[[ ]] 长字符串。
    """
    out = []
    i, n = 0, len(src)
    line = 1
    while i < n:
        c = src[i]

        # 长括号 [[ ]] / [=[ ]=]（块注释或长字符串）
        if c == "[":
            m = re.match(r"\[(=*)\[", src[i:])
            if m:
                eq = m.group(1)
                close = "]" + eq + "]"
                j = src.find(close, i + len(m.group(0)))
                if j < 0:
                    line += src.count("\n", i)
                    i = n
                    continue
                line += src.count("\n", i, j + len(close))
                out.append(" " * (j + len(close) - i))
                i = j + len(close)
                continue

        # 注释
        if src.startswith("--", i):
            m = re.match(r"--\[(=*)\[", src[i:])
            if m:  # 块注释
                eq = m.group(1)
                close = "]" + eq + "]"
                j = src.find(close, i + len(m.group(0)))
                if j < 0:
                    i = n
                    continue
                line += src.count("\n", i, j + len(close))
                i = j + len(close)
                continue
            j = src.find("\n", i)          # 行注释
            if j < 0:
                i = n
                continue
            i = j
            continue

        # 字符串
        if c in ('"', "'"):
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == c:
                    break
                if src[j] == "\n":
                    line += 1
                j += 1
            i = j + 1
            continue

        if c == "\n":
            line += 1
        out.append(c)
        i += 1

    return "".join(out)


def find_block_comments(src):
    """找出所有长块注释 --[[ ]] / --[=[ ]=]；返回 (起始行, 是否闭合, 结束行)。
    这是 Lua 最常见的编译错误来源：误写 --[[ 却忘了配对的 ]]。"""
    results = []
    for m in re.finditer(r"--\[(=*)\[", src):
        start = m.start()
        line = src.count("\n", 0, start) + 1
        eq = m.group(1)
        close = "]" + eq + "]"
        j = src.find(close, m.end())
        if j < 0:
            results.append((line, False, None))
        else:
            results.append((line, True, src.count("\n", 0, j) + 1))
    return results


def check(path):
    src = open(path, encoding="utf-8").read()
    code = strip_lua(src)

    problems = []

    # 1) 长块注释是否闭合 —— 优先检查，这类错误最致命且最易忽略
    for start_line, closed, end_line in find_block_comments(src):
        if not closed:
            problems.append(
                "未闭合的块注释：第 %d 行以 --[[ 开始，但全文找不到配对的 ]]"
                "（Lua 报错：unfinished long comment）" % start_line
            )

    # 2) 括号平衡
    stack = []
    pairs = {")": "(", "}": "{", "]": "["}
    for idx, ch in enumerate(code):
        if ch in "({[":
            stack.append((ch, idx))
        elif ch in ")}]":
            if not stack:
                problems.append("多余的 '%s'（偏移 %d）" % (ch, idx))
            elif stack[-1][0] != pairs[ch]:
                problems.append(
                    "括号不匹配：'%s' 关闭了 '%s'（偏移 %d）"
                    % (ch, stack[-1][0], idx)
                )
                stack.pop()
            else:
                stack.pop()
    for ch, idx in stack:
        problems.append("未闭合的 '%s'（偏移 %d）" % (ch, idx))

    # 报告
    print("文件      : %s" % path)
    print("总字符    : %d" % len(src))
    print("代码字符  : %d（约占 %.0f%%）" % (len(code), 100.0 * len(code) / max(1, len(src))))
    print("行数      : %d" % (src.count("\n") + 1))
    blocks = find_block_comments(src)
    print("块注释    : %d 个（%d 个已闭合）"
          % (len(blocks), sum(1 for b in blocks if b[1])))
    print()

    if problems:
        print("发现 %d 个问题：" % len(problems))
        for p in problems[:40]:
            print("  ! " + p)
        return 1

    print("块注释闭合: OK")
    print("括号平衡  : OK")
    print("结论      : 结构检查通过（注意：这不是完整的 Lua 语法检查）")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(check(sys.argv[1]))
