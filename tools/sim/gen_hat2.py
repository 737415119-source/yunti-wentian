# -*- coding: utf-8 -*-
"""把三顶「手工简化拟合」帽子转成游戏数据。
   胡桃在 gpt_answer.txt 的 lua 代码块里；温迪/芙芙各是一个 lua 文件。
"""
import io
import re

SRC = [
    ("HAT_HUTAO", r"C:\Users\HuTao\Desktop\千星奇域_新项目\gpt_answer.txt", True),
    ("HAT_VENTI", r"C:\Users\HuTao\Desktop\绿色花帽_简化拟合.lua", False),
    ("HAT_FURINA", r"C:\Users\HuTao\Desktop\蓝色礼帽_简化拟合.lua", False),
]

TARGET_W = 105.0   # 目标宽度（设计单位），和之前一致


def load_text(path, is_txt):
    s = io.open(path, encoding="utf-8").read()
    if is_txt:
        m = re.search(r"```lua(.*?)```", s, re.S)
        assert m, "gpt_answer.txt 里没找到 lua 代码块"
        s = m.group(1)
    return s


out = []
out.append("-- ============================================================================")
out.append("--  帽子数据（手工简化拟合版：胡桃 50 / 温迪 64 / 芙芙 94 图元）")
out.append("--  字段: 形状(0矩形/1圆/2三角), dx, dy, w, h, rot, r, g, b, a")
out.append("--  dx/dy 已相对帽子中心、按 TARGET_W 预缩放到设计单位；y 向上为正")
out.append("-- ============================================================================")

for name, path, is_txt in SRC:
    s = load_text(path, is_txt)

    pal = {}
    for m in re.finditer(r"\[(\d+)\]\s*=\s*\{(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\}", s):
        pal[int(m.group(1))] = (int(m.group(2)), int(m.group(3)), int(m.group(4)))

    body = s.split("ELEMENTS = {", 1)[1]
    rows = []
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        nums = re.findall(r"-?\d+\.?\d*", line)
        if len(nums) < 8:
            continue
        rows.append([float(x) for x in nums[:8]])

    xs = [r[1] for r in rows]
    ys = [r[2] for r in rows]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w0, h0 = max(xs) - min(xs), max(ys) - min(ys)
    k = TARGET_W / max(1.0, w0)

    out.append("")
    out.append("%s = {" % name)
    for r in rows:
        kind, x, y, w, h, rot, ci, alpha = r
        col = pal.get(int(ci), (255, 0, 255))
        out.append("{%.0f,%.2f,%.2f,%.2f,%.2f,%.1f,%d,%d,%d,%d},"
                   % (kind, (x - cx) * k, (y - cy) * k, w * k, h * k,
                      rot, col[0], col[1], col[2], alpha))
    out.append("}")
    print("%s: %d 图元  原尺寸 %.0fx%.0f  缩放 %.4f  调色板 %d 色"
          % (name, len(rows), w0, h0, k, len(pal)))

io.open(r"C:\Users\HuTao\Desktop\千星奇域_新项目\工程\hat_data.lua",
        "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print("已写 hat_data.lua")
