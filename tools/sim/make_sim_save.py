#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_sim_save.py —— 把 Lua 脚本灌进一份【可被模拟器直接加载】的存档。

2026-10-20 更新：模板索引不再写死，而是【从脚本里读】。
    原因：真机重建工程后索引变了（图片 1073741849 / 文本 1073741850 / 光标 1073741848），
    而模拟器骨架里的模板 guid 还是上一个工程的旧值（1073741886 ...），
    不改就会"创建控件失败"，然后你会以为是代码问题。

用法：
    python -X utf8 工具/make_sim_save.py 青云直上_v0.1.lua
"""
import io
import json
import re
import sys
from pathlib import Path

SKELETON = Path(r"C:\Users\HuTao\Desktop\Tools\模拟器_v7跑通.save.json")


def read_indices(src):
    """从脚本里读出三个模板索引"""
    def grab(name):
        m = re.search(r"\b" + name + r"\s*=\s*(\d+)", src)
        return int(m.group(1)) if m else None
    return {
        "image":   grab("IMAGE_TEMPLATE_INDEX"),
        "textbox": grab("TEXT_TEMPLATE_INDEX"),
        "cursor":  grab("CURSOR_TEMPLATE_INDEX"),
    }


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    lua = Path(sys.argv[1]).resolve()
    out_path = lua.parent / ("模拟器_%s.save.json" % lua.stem)

    src = lua.read_text(encoding="utf-8")
    idx = read_indices(src)
    missing = [k for k, v in idx.items() if not v]
    if missing:
        print("❌ 脚本里找不到这些索引常量：", missing)
        return 1

    with io.open(SKELETON, encoding="utf-8") as f:
        d = json.load(f)

    # ---- 服务端：只留全屏容器节点，清掉示例控件 ----
    sroot = d["assets"]["server"]["root"]
    if not sroot.get("children"):
        print("❌ 骨架里服务端没有子节点")
        return 1
    cont = sroot["children"][0]
    cont["children"] = []
    cont["active"] = True
    cont["visible"] = True
    d["assets"]["server"]["selectedId"] = cont["id"]

    # ---- 客户端：把顶层模板的 guid 换成脚本里的索引 ----
    changed = []
    for ch in d["assets"]["client"]["root"].get("children") or []:
        k = ch.get("kind")
        if k in idx:
            old = ch.get("guid")
            ch["guid"] = idx[k]
            changed.append("%s: %s → %s" % (k, old, idx[k]))

    if len(changed) < 3:
        print("❌ 骨架里顶层模板不全（只改了 %d 个）" % len(changed))
        print("   实际改到：", changed)
        return 1

    # ---- 脚本 ----
    scripts = d["assets"]["scripts"]
    if not scripts:
        print("❌ 骨架里没有脚本条目")
        return 1
    s = scripts[0]
    s["path"] = lua.name
    s["source"] = src
    s["controlId"] = cont["id"]
    s["controlAsset"] = "server-control-template"
    d["assets"]["scripts"] = [s]

    d["controlGuidChanges"] = []
    d["meta"]["name"] = lua.stem
    d["assets"]["server"]["meta"]["name"] = lua.stem
    d["activeAssetType"] = "server-control-template"

    with io.open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))

    print("✅ 已生成：%s（%.0f KB）" % (out_path.name, out_path.stat().st_size / 1024))
    print("   容器节点 : %s" % cont["id"])
    print("   脚本     : %s（%d 行）" % (lua.name, src.count("\n") + 1))
    print("   模板索引同步：")
    for c in changed:
        print("     -", c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
