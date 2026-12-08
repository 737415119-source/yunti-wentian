#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lua_userconfig_check.py —— 防止 AI 覆盖掉【用户手填】的配置。

为什么需要这个：
    脚本里有一些数字是【玩家在编辑器里一个个查出来、亲手填进去的】，
    AI 拿不到（比如音效 id 只在编辑器界面里显示）。

    真实事故预防记录：AI 交出去的模板里这一块是 `= 0`。
    如果玩家直接覆盖 main.lua —— 【所有音效静默失效】。
    而且游戏照常能玩，很难判断是"音效被清零"还是"别的地方坏了"。

    所以：把玩家填的值记在这份【台账】里，
    check_all.py 每次都会拿台账核对 Lua —— 对不上就报错。

怎么加新的手填项：
    1. 在下面的 LEDGER 里加一条
    2. 在 音效接入说明.md 的表格里也记一条（两处一起改）
"""

import os
import re
import sys
import luasrc

# ============================================================================
#  台账：玩家亲手填进 Lua 的值
#  格式：("Lua 里的表名", "字段名"): 期望值
# ============================================================================
LEDGER = {
    ("SFX", "jump"):  30026,   # 起跳
    ("SFX", "dash"):  30001,   # 白虹突进
    ("SFX", "slash"): 40305,   # 挥剑出招
    ("SFX", "hit"):   40181,   # 命中敌人
    ("SFX", "sword"): 40292,   # 御剑出鞘
    ("SFX", "hurt"):  40110,   # 自己受伤
    ("SFX", "musou"): 40259,   # 无双发动
    # win / lose 玩家还没找到合适的音效，故意留 0 —— 不登记，随便改
}

# 这些字段【允许】是 0（玩家还没配）
ALLOW_ZERO = {("SFX", "win"), ("SFX", "lose")}


def parse_table(src, table_name):
    """把 `local NAME = { k = v, ... }` 解析成 {k: v}（只认整数）。"""
    m = re.search(r"^(?:local\s+)?" + re.escape(table_name) + r"\s*=\s*\{", src, re.M)
    if not m:
        return None
    depth, i = 0, m.end() - 1
    while i < len(src):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    body = src[m.end():i]
    body = re.sub(r"--\[\[.*?\]\]", "", body, flags=re.S)   # 去掉块注释
    body = re.sub(r"--[^\n]*", "", body)                    # 去掉行注释
    out = {}
    for km in re.finditer(r"([A-Za-z_]\w*)\s*=\s*(-?\d+)", body):
        out[km.group(1)] = int(km.group(2))
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    if not os.path.exists(path):
        print("找不到文件：%s" % path)
        return 1

    src = luasrc.read_combined(path)

    cache = {}
    problems = []
    checked = 0

    for (table, field), want in sorted(LEDGER.items()):
        if table not in cache:
            cache[table] = parse_table(src, table)
        got_all = cache[table]
        if got_all is None:
            problems.append("找不到 `local %s = {` 这张表" % table)
            continue
        if field not in got_all:
            problems.append("%s.%s 不见了（整行被删掉？）" % (table, field))
            continue
        got = got_all[field]
        checked += 1
        if got != want:
            problems.append("%s.%-6s 现在是 %s，台账里是 %s%s"
                            % (table, field, got, want,
                               "  ← 被清零了！" if got == 0 else ""))

    # 反向检查：台账里没有、但被清零的（比如 win/lose 被误填）
    for table, fields in cache.items():
        if fields is None:
            continue
        for field, got in fields.items():
            if (table, field) in LEDGER:
                continue
            if got == 0 and (table, field) not in ALLOW_ZERO:
                problems.append("%s.%s 是 0（既不在台账里、也不在允许为 0 的名单里）"
                                % (table, field))

    print("文件            : %s" % path)
    print("核对的手填项    : %d 条" % checked)
    print()

    if not problems:
        print("✅ 用户手填的配置全部完好（和台账一致）")
        return 0

    print("❌ 用户手填的配置【对不上台账】—— 这几乎一定是 AI 覆盖掉了玩家填的值：")
    print()
    for p in problems:
        print("   · " + p)
    print()
    print("怎么办：把 音效接入说明.md 的表格里那份 id 抄回 Lua 的 SFX 表。")
    print("        如果确实是要改，就【两处一起改】：Lua 和这份台账。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
