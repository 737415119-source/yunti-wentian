# -*- coding: utf-8 -*-
"""生成关卡封面（16:9，1600x900）——用游戏自己的视觉语言：天空渐变 + 云 + 史莱姆 + 标题"""
from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 900
FONT = r"C:\Windows\Fonts\msyh.ttc"
f_title = ImageFont.truetype(FONT, 150)
f_sub = ImageFont.truetype(FONT, 46)
f_small = ImageFont.truetype(FONT, 30)

img = Image.new("RGB", (W, H), (120, 180, 220))
d = ImageDraw.Draw(img, "RGBA")


def vgrad(y0, y1, c0, c1):
    for y in range(y0, y1):
        t = (y - y0) / max(1, (y1 - y0))
        d.line([(0, y), (W, y)],
               fill=tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3)))


vgrad(0, H, (96, 160, 214), (250, 228, 190))


def cloud(cx, cy, cw, ch, alpha=255, col=(255, 255, 255)):
    parts = [(-0.28, 0.0, 0.56, 0.62), (0.0, -0.12, 0.64, 0.72),
             (0.28, 0.02, 0.5, 0.58), (-0.02, 0.16, 0.8, 0.46)]
    for dx, dy, pw, ph in parts:
        ew, eh = cw * pw, ch * ph
        ex, ey = cx + dx * cw - ew / 2, cy + dy * ch - eh / 2
        d.ellipse([ex, ey, ex + ew, ey + eh], fill=col + (alpha,))


# 远近三层云
cloud(300, 760, 420, 150, 120)
cloud(1280, 700, 380, 140, 110)
cloud(760, 800, 520, 190, 140)
cloud(430, 470, 240, 90, 230)
cloud(1150, 400, 270, 100, 240)
cloud(1400, 560, 200, 76, 200)

# 主角：绿色史莱姆（和游戏里同一套画法）
cx, cy = 800, 640
R = 96
d.ellipse([cx - R * 1.08, cy - R * 1.0, cx + R * 1.08, cy + R * 1.0],
          fill=(255, 255, 255))                      # 白描边
d.ellipse([cx - R * 0.96, cy - R * 0.92, cx + R * 0.96, cy + R * 0.92],
          fill=(112, 202, 112))                      # 身体
d.ellipse([cx - R * 0.62, cy + R * 0.42, cx + R * 0.62, cy + R * 0.70],
          fill=(142, 222, 142, 105))                 # 影子
d.ellipse([cx - R * 0.44, cy - R * 0.30, cx - R * 0.10, cy + R * 0.12],
          fill=(222, 255, 222, 165))                 # 高光
for sx in (-0.36, 0.36):                             # 眼睛（居中偏上，别做成"下垂眼"）
    ex = cx + R * sx
    d.ellipse([ex - R * 0.15, cy - R * 0.24, ex + R * 0.15, cy + R * 0.12],
              fill=(226, 186, 96))
    d.ellipse([ex - R * 0.09, cy - R * 0.16, ex + R * 0.09, cy + R * 0.04],
              fill=(255, 250, 226))

# 标题（带描边，保证在任何背景上都看得清）
title = "云 梯 问 天"
tw = d.textlength(title, font=f_title)
tx, ty = (W - tw) / 2, 70
for dx in range(-5, 6):
    for dy in range(-5, 6):
        if dx * dx + dy * dy <= 25:
            d.text((tx + dx, ty + dy), title, font=f_title, fill=(40, 80, 120))
d.text((tx, ty), title, font=f_title, fill=(255, 255, 255))

sub = "踩着云朵，一路向上"
sw = d.textlength(sub, font=f_sub)
d.text(((W - sw) / 2, 250), sub, font=f_sub, fill=(60, 100, 140))

tip = "手机 / 电脑 均可游玩"
tw2 = d.textlength(tip, font=f_small)
d.text(((W - tw2) / 2, H - 70), tip, font=f_small, fill=(90, 120, 150))

img.save(r"C:\Users\HuTao\Desktop\千星奇域_新项目\工程\封面_云梯问天.png", "PNG")
print("cover ok", img.size)
