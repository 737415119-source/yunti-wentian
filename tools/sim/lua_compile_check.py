#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lua_compile_check.py —— 用【真正的 Lua 5.3】编译一遍脚本，抓语法错误。

为什么必须要这一项（坑 #51，2026-10-17 实测）：
    那天为了压行数，把表的布局行两两合并，吃掉了元素之间的逗号：
        { shape="cloud", ... } { shape="cloud2", ... }
    进游戏报：main.lua:610: '}' expected (to close '{' at line 592) near '{'
    而当时 11 项检查【全绿】—— 因为：
        - 括号检查只数括号数量，这里括号是配平的
        - 语法检查是启发式，抓不住"元素之间少了分隔符"
    所以补一个真的编译器。

原理：
    用 Python 的 lupa 包里的 Lua 5.3 运行时（和游戏同版本），
    调 load(src, name) 只编译不执行。编译不过就把错误原文和行号打出来。

依赖：
    python -m pip install lupa

用法：
    python -X utf8 lua_compile_check.py 第一关_可玩原型_v1.00.lua
退出码 0 = 能编译；1 = 语法错误（会打出 lua 的原始报错）。
"""
import sys
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print("❌ 找不到文件：%s" % path)
        return 1

    try:
        from lupa.lua53 import LuaRuntime
    except ImportError:
        print("⚠️  没装 lupa，跳过真编译检查（不会误报，但这道检查等于没跑）")
        print("   装：python -m pip install lupa")
        return 0

    # ★ 现在工程是两个文件：主脚本 + artdata.lua。两个都要编译，缺一个都可能漏错。
    targets = [path]
    side = path.parent / "artdata.lua"
    if side.exists() and side.resolve() != path.resolve():
        targets.append(side)
    L = LuaRuntime(unpack_returned_tuples=True)

    # 只编译不执行 —— 绝不能真的 load 后 call，那会把游戏跑起来
    loader = L.eval("""
        function(src, name)
            local f, err = load(src, name)
            if f ~= nil then return nil end
            return err
        end
    """)

    bad = 0
    for tgt in targets:
        one = tgt.read_text(encoding="utf-8-sig")
        err = loader(one, tgt.name)
        if err is None:
            print("✅ Lua 5.3 编译通过：%s（%d 字符）" % (tgt.name, len(one)))
        else:
            bad += 1
            print("❌ Lua 5.3 编译失败：%s" % tgt.name)
            print("   " + str(err))
            print("   ↑ 这是【真编译器】的原话，行号可以直接去看。")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
