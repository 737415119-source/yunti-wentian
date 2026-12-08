#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check.py —— 一条命令跑完所有通用 Lua 检查。改完脚本【必跑】。

    python -X utf8 check.py 青云直上_v0.1.lua

存在的理由（上一项目用血换的）：改完只跑"记得的那几项"，
漏掉表字段检查 → OnStart 中途抛错 → 整个游戏完全不动，且看起来像"卡住"。
所以固定成一条命令，别靠记性。
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE / "sim"   # 仓库版：工具脚本都在 tools/sim 下

CHECKS = [
    ("行数上限（>4900 会被沙箱静默截断）",            ["lua_line_limit.py", "{lua}"]),
    ("真 Lua 5.3 编译（唯一权威的语法判据）",          ["lua_compile_check.py", "{lua}"]),
    ("结构（括号 / 块注释）",                          ["lua_check.py", "{lua}"]),
    ("作用域（声明前引用 → 静默 nil）",                ["lua_scope_check.py", "{lua}"]),
    ("表字段（未初始化就赋值 → 启动即死）",            ["lua_field_check.py", "{lua}"]),
    ("语法（括号配平查不出的那几类）",                 ["lua_syntax_lint.py", "{lua}"]),
    ("顶层 local 数量（Lua 上限 200）",                ["count_locals.py", "{lua}"]),
    ("表元素分隔符（漏逗号 → 进游戏才报错）",          ["lua_table_sep_check.py", "{lua}"]),
]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    lua = str(Path(sys.argv[1]).resolve())

    results = []
    for title, cmd in CHECKS:
        argv = [sys.executable, "-X", "utf8"] + [c.replace("{lua}", lua) for c in cmd]
        proc = subprocess.run(argv, capture_output=True, text=True,
                              encoding="utf-8", cwd=str(TOOLS))
        results.append((title, proc.returncode == 0, proc.stdout or "", proc.stderr or ""))

    print("=" * 68)
    for title, ok, _out, _err in results:
        print(("✅  " if ok else "❌  ") + title)
    print("=" * 68)
    print()

    all_ok = True
    for title, ok, out, err in results:
        if ok:
            continue
        all_ok = False
        print("--- ❌ %s ---" % title)
        print(out.strip())
        if err.strip():
            print(err.strip())
        print()

    if all_ok:
        print("🎉 全部通过。可以复制进游戏了。")
        print("   ⚠️ 别忘了【双保存】：保存脚本文件 → 回千星沙箱再保存一次。")
        return 0

    print("🚫 有检查没通过，先修完再复制。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
