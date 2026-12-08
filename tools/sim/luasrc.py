#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
luasrc.py —— 工具公用：把「主脚本 + 数据模块」当成一份源码来读/写。

背景（2026-10-17）：
    项目的纯数据（贴图表 / 装饰布局 / 关卡工厂 / 配色 / 调参）已经拆到独立模块，
    主脚本只留逻辑。但所有工具的假设都是"打开主脚本找表"，直接跑会：

        · 找不到表 -> 画出一张空图 / 报 0 个部件 / 核对 0 条，
          而且【退出码是 0】—— 假绿，最坑的那种失败。

    所以统一走这里：读 = 两个文件拼起来；写 = 写到表【真正所在的那个文件】。

⚠️ 文件名有两个：玩家在沙箱里建的脚本叫 artdata.lua（require 名必须是它），
   桌面上我们维护的那份为了避免和他重名，叫 my_artdata.lua。两个都认。
"""
from pathlib import Path

# 数据模块的文件名。玩家在千星沙箱里新建的那个脚本叫 artdata.lua（映射名必须是这个，
# 因为主脚本写的是 require("artdata")）；而桌面上我们自己维护的那份为了不和它重名，
# 玩家改成了 my_artdata.lua。两个名字都要认，否则工具会静默找不到表。
SIDE_NAMES = ["my_artdata.lua", "artdata.lua"]
SIDE_NAME = SIDE_NAMES[0]


def side_path(path):
    """返回实际存在的数据模块路径；两个都没有就返回首选名（让 .exists() 为 False）。"""
    base = Path(path).parent
    for name in SIDE_NAMES:
        p = base / name
        if p.exists():
            return p
    return base / SIDE_NAMES[0]


def read_combined(path):
    """主脚本正文 + artdata.lua 正文（如果存在）。顺序不影响按名找表。"""
    p = Path(path)
    txt = p.read_text(encoding="utf-8-sig")
    sp = side_path(p)
    if sp.exists() and sp.resolve() != p.resolve():
        txt += "\n" + sp.read_text(encoding="utf-8-sig")
    return txt


def find_span(text, name):
    """返回 `NAME = {` 里那对 `{}` 的 (起, 止) 字符下标；找不到返回 None。"""
    import re
    m = re.search(r"^(?:local\s+)?" + re.escape(name) + r"\s*=\s*\{", text, re.M)
    if not m:
        return None
    i = text.index("{", m.start())
    d, j = 0, i
    while j < len(text):
        ch = text[j]
        if ch == "{":
            d += 1
        elif ch == "}":
            d -= 1
            if d == 0:
                return i, j
        j += 1
    return None


def target_for(path, name):
    """表在主脚本就返回主脚本，否则返回 artdata.lua。返回 (Path, 该文件正文)。

    ⚠️ 找不到也返回主脚本（调用方自己判断 span），但绝不静默当成"表是空的"。
    """
    p = Path(path)
    main_text = p.read_text(encoding="utf-8-sig")
    if find_span(main_text, name):
        return p, main_text
    sp = side_path(p)
    if sp.exists():
        side_text = sp.read_text(encoding="utf-8-sig")
        if find_span(side_text, name):
            return sp, side_text
    raise SystemExit(
        "❌ 在 %s 和 %s 里都找不到表 %s —— 表被改名/删了？不要当成空表继续跑。"
        % (p.name, " / ".join(SIDE_NAMES), name))


def replace_table(path, name, new_block):
    """把表替换到它真正所在的文件里，返回写下的是哪个文件。"""
    target, text = target_for(path, name)
    sp = find_span(text, name)
    text = text[:sp[0]] + new_block + text[sp[1] + 1:]
    target.write_text(text, encoding="utf-8")
    return target


def write_path(path):
    """供只需要读-改-写整个文件的工具用：返回"应该写回哪个文件"的策略对象。"""
    return Path(path)
