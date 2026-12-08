# -*- coding: utf-8 -*-
"""
把桌面上的 image.lua（1200 图元的大画布）转成本项目用的背景层：
  1. 裁掉会被竖井遮住的部分（竖井在 1920 宽里占中心 1080px）
  2. 坐标换算成"相对画布中心、y 向上"的原始像素，运行时再乘缩放
  3. 顺便渲染一张预览图，用来肉眼确认坐标没搞反

输出：canvas_data.lua + 预览_背景画布.png
"""
import io
import re
from PIL import Image, ImageDraw

SRC = r"C:\Users\HuTao\Desktop\image.lua"
OUT_LUA = r"C:\Users\HuTao\Desktop\千星奇域_新项目\工程\canvas_data.lua"
OUT_PNG = r"C:\Users\HuTao\Desktop\千星奇域_新项目\工程\预览_背景画布.png"

IMG_W, IMG_H = 1920, 1080
WELL_HALF = IMG_W * 0.28125      # 竖井半宽（900/1600 的一半 × 1920）

src = io.open(SRC, encoding="utf-8").read()

# 调色板
pm = re.search(r"local PALETTE = \{(.*?)\n\}", src, re.S)
pal = {}
for m in re.finditer(r"\[(\d+)\]\s*=\s*\{(\d+),\s*(\d+),\s*(\d+)\}", pm.group(1)):
    pal[int(m.group(1))] = (int(m.group(2)), int(m.group(3)), int(m.group(4)))

# 图元
em = src.find("local ELEMENTS")
block = src[em:src.find("\n}", em)]
els = []
for r in re.findall(r"\{([^{}]+)\}", block):
    v = [x.strip() for x in r.split(",")]
    if len(v) < 8:
        continue
    els.append((int(v[0]), float(v[1]), float(v[2]), float(v[3]), float(v[4]),
                float(v[5]), int(v[6]), int(v[7])))

# 裁掉竖井覆盖的区域（按图元中心判断）
keep = [e for e in els if abs(e[1] - IMG_W / 2) > WELL_HALF + 10]

# 坐标换算：x 从左上角算 → 相对中心；y 数据是"距顶距离取负" → 转成 y 向上
rows = []
for (shape, x, y, w, h, rot, ci, a) in keep:
    dx = x - IMG_W / 2
    # 实测：数据里的 y 是"距顶距离取负"，所以距顶 = -y，转成 y 向上 = 540 - (-y)
    dy = IMG_H / 2 + y
    r, g, b = pal.get(ci, (255, 0, 255))
    rows.append("{%d,%.0f,%.0f,%.0f,%.0f,%.1f,%d,%d,%d,%d}," %
                (shape, dx, dy, w, h, rot, r, g, b, a))

lines = ["-- 自动生成，不要手改：由 gen_canvas_data.py 从 image.lua 转换",
         "-- 字段：形状(1矩形/3三角)、dx、dy、w、h、rot、r、g、b、a",
         "-- 坐标系：相对 1920x1080 画布中心，y 向上；运行时按 canvasH/1080 缩放",
         "local CANVAS_SPRITE = {"]
lines.extend(rows)
lines.append("}")
io.open(OUT_LUA, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")

# 预览（1600x900，模拟器尺寸）
scale = 900 / IMG_H
img = Image.new("RGB", (1600, 900), (20, 24, 32))
d = ImageDraw.Draw(img, "RGBA")
for (shape, x, y, w, h, rot, ci, a) in keep:
    dx = x - IMG_W / 2
    dy = IMG_H / 2 + y
    cx = 800 + dx * scale
    cy = 450 - dy * scale
    ww, hh = w * scale, h * scale
    col = pal.get(ci, (255, 0, 255)) + (a,)
    box = [cx - ww / 2, cy - hh / 2, cx + ww / 2, cy + hh / 2]
    if shape == 2:
        d.ellipse(box, fill=col)
    else:
        d.rectangle(box, fill=col)
# 竖井遮罩（示意：这块会被游戏画面盖住）
d.rectangle([350, 0, 1250, 900], fill=(0, 0, 0, 150))
img.save(OUT_PNG, "PNG")

print("原图元 %d → 保留 %d" % (len(els), len(keep)))
print("已写 %s（%d 行）" % (OUT_LUA, len(lines)))
print("预览 %s" % OUT_PNG)
