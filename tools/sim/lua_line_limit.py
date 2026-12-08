#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lua_line_limit.py —— 检查脚本行数有没有超过千星沙箱的【5000 行】上限。

★★ 为什么必须单独查这个（2026-10-17 踩的坑）：

    千星沙箱的客户端脚本超过 5000 行会被【静默截断】，不报"文件太大"，
    而是进游戏时报：

        main.lua:5001: 'end' expected (to close 'function' at line 4939) near <eof>

    看起来像"少写了一个 end"，于是你会去代码里找一个根本不存在的括号错误 ——
    但桌面上的文件本身是【完全正确】的，坏的是"复制进游戏之后"的那一份。

    实测数据：
        4519 行   -> 能跑
        5094 行   -> 被截到正好 5000 行，游戏里报上错

    ★ 这类问题【括号检查 / 作用域检查 / 语法检查全都查不出来】，
      因为它们的输入是桌面文件，而桌面文件是好的。
      唯一能提前预警的就是行数。

阈值：>4900 直接失败（留 100 行余量）；>4700 只提醒。
"""
import sys

LIMIT = 5000      # 实测上限（截断发生在这里）
FAIL_AT = 4900    # 超过这个就判失败，给后续改动留余量
WARN_AT = 4700


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    with open(path, encoding="utf-8-sig") as f:
        n = sum(1 for _ in f)

    if n >= FAIL_AT:
        print("❌ %s 有 %d 行，接近/超过千星沙箱的 %d 行上限。" % (path, n, LIMIT))
        print("   超过上限会被【静默截断】，游戏里报 'end' expected ... near <eof>。")
        print("   请把长数据表压缩（例：精灵表每行放多个图元）或精简注释。")
        return 1
    if n >= WARN_AT:
        print("⚠️ %s 有 %d 行，离 %d 行上限只剩 %d 行，注意别再长了。"
              % (path, n, LIMIT, LIMIT - n))
        return 0
    print("✅ %d 行（上限 %d，余量 %d）" % (n, LIMIT, LIMIT - n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
