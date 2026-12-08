#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
harness.py —— 用 lupa(Lua 5.3) + 假宿主，把脚本的 OnStart/OnUpdate 真跑起来。

这是【本地冒烟测试】：不渲染像素，但能抓住
    · OnStart 里调了不存在的 API / nil 调用
    · OnUpdate 第一帧就炸
    · 控件一个都没建出来
    · 文本从没更新（= 游戏根本没在动）

用法：
    python -X utf8 工具/harness.py 青云直上_v0.1.lua            # 默认跑 300 帧
    python -X utf8 工具/harness.py 青云直上_v0.1.lua --frames 600
    python -X utf8 工具/harness.py 青云直上_v0.1.lua --right     # 顺便按一下右移
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lupa import LuaRuntime   # lua53 的 pyd 被系统策略拦，用默认版本代替
from lua_harness import STUB      # 复用已验证的假宿主


def snapshot_texts(H):
    try:
        return list(H.visibleTexts().values())
    except Exception:
        return []


def main():
    args = [a for a in sys.argv[1:]]
    if not args:
        print(__doc__)
        return 2

    frames = 300
    if "--frames" in args:
        i = args.index("--frames")
        frames = int(args[i + 1])
        del args[i:i + 2]
    press_right = "--right" in args
    if press_right:
        args.remove("--right")
    do_drop = "--drop" in args
    if do_drop:
        args.remove("--drop")
    do_lift = "--lift" in args
    if do_lift:
        args.remove("--lift")

    path = Path(args[0]).resolve()
    src = path.read_text(encoding="utf-8-sig")

    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute(STUB)

    # 数据模块可选（单文件项目没有它）
    for name in ("my_artdata.lua", "artdata.lua"):
        art = path.parent / name
        if art.exists():
            try:
                L.execute("__ARTDATA = (function()\n" + art.read_text(encoding="utf-8-sig")
                          + "\nend)()")
                print("✅ 已加载数据模块 %s" % art.name)
            except Exception as e:
                print("❌ 数据模块执行失败:", e)
                return 1
            break

    try:
        L.execute(src)
        print("✅ chunk 执行完成（顶层定义就绪）")
    except Exception as e:
        print("❌ chunk 执行出错:", e)
        return 1

    H = L.globals().H
    print("控件总数:", H.count())

    try:
        L.globals().OnStart()
        print("✅ OnStart 跑完")
    except Exception as e:
        print("❌ OnStart 出错:", e)
        for line in list(H.logs().values())[-20:]:
            print("   ", line)
        return 1

    for line in list(H.logs().values()):
        print("   ", line)

    print()
    print("注册按键:", ", ".join(sorted(set(str(n) for n in H.keyEventNames().values()))))

    t0 = snapshot_texts(H)

    # 进游戏现在是两步：空格（标题→选装扮），再空格（确认开始）
    for _ in range(2):
        try:
            H.dispatchKey("KeyboardJumpKeyDown")
        except Exception as e:
            print("（派发空格失败：%s）" % e)

    # 把玩家瞬间拉到很低，用来触发"掉下去 → 结算面板"这条分支
    drop_probe = L.eval("""
        function()
            for i = 1, 80 do
                local name, val = debug.getupvalue(OnUpdate, i)
                if name == nil then break end
                if name == "player" and type(val) == "table" then
                    val.y = -1000000
                    return true
                end
            end
            return false
        end
    """)

    # 反过来：把玩家瞬间抬高，用来触发"高处才出现"的鸟 / 气流
    lift_probe = L.eval("""
        function(h)
            for i = 1, 80 do
                local name, val = debug.getupvalue(OnUpdate, i)
                if name == nil then break end
                if name == "player" and type(val) == "table" then
                    val.y = h
                    return true
                end
            end
            return false
        end
    """)

    # 采样"玩家在屏幕上的高度"（player.y - cameraY），用来判断有没有"跳跃感"。
    # 值域越宽 = 玩家在屏幕上上下起伏越明显；接近 0 = 镜头贴着人，看起来像原地振动。
    cam_probe = L.eval("""
        function()
            local p, cam = nil, nil
            for i = 1, 100 do
                local name, val = debug.getupvalue(OnUpdate, i)
                if name == nil then break end
                if name == "player" and type(val) == "table" then p = val end
                if name == "updateCamera" and type(val) == "function" then
                    for j = 1, 100 do
                        local n2, v2 = debug.getupvalue(val, j)
                        if n2 == nil then break end
                        if n2 == "cameraY" then cam = v2 end
                    end
                end
            end
            if p == nil or cam == nil then return nil end
            return p.y - cam
        end
    """)

    # 逐帧推进；顺便在中途按一下方向键
    ok_frames = 0
    cam_samples = []
    try:
        for f in range(1, frames + 1):
            if press_right and f == 30:
                H.dispatchKey("KeyboardMoveRightKeyDown")
            if press_right and f == int(frames * 0.6):
                H.dispatchKey("KeyboardMoveRightKeyUp")
            if do_drop and f == int(frames * 0.5):
                drop_probe()
            if do_lift and (f == 3 or f % 10 == 0):
                lift_probe(6000)      # 直接抬到 600 米，触发鸟和气流
                print("   （已把玩家抬到 600 米，验证鸟/气流）")
            L.globals().OnUpdate(1.0 / 60.0)
            ok_frames = f
            if f % 5 == 0:
                v = cam_probe()
                if v is not None:
                    cam_samples.append(v)
    except Exception as e:
        print("❌ OnUpdate 在第 %d 帧出错: %s" % (ok_frames + 1, e))
        for line in list(H.logs().values())[-10:]:
            print("   ", line)
        return 1

    t1 = snapshot_texts(H)

    print()
    print("✅ OnUpdate 连续跑完 %d 帧（%.1f 秒）无报错" % (ok_frames, ok_frames / 60.0))

    print("--- 运行期日志（最后 15 条）---")
    for line in list(H.logs().values())[-15:]:
        print("   ", line)

    if len(cam_samples) > 4:
        lo, hi = min(cam_samples), max(cam_samples)
        print("玩家在屏幕上的高度：%.0f ~ %.0f（波动 %.0f 单位）" % (lo, hi, hi - lo))
        if hi - lo < 80:
            print("⚠️ 几乎不动 —— 镜头太粘，会看起来像'原地振动'")
        else:
            print("✅ 起伏明显 —— 能看到自己跳上去")
    print("起始可见文本:", t0)
    print("结束可见文本:", t1)
    if t0 == t1:
        print("⚠️ 文本从头到尾没变 —— 高度计没在更新？游戏可能根本没动。")
    else:
        print("✅ 文本有变化 —— 画面在动")

    # 试着从 OnUpdate 的 upvalue 里掏出 player，验证"真的在上升"
    probe = L.eval("""
        function()
            local f = OnUpdate
            for i = 1, 80 do
                local name, val = debug.getupvalue(f, i)
                if name == nil then break end
                if name == "player" and type(val) == "table" then
                    return val.y, val.vy, val.x
                end
            end
            return nil
        end
    """)
    try:
        y, vy, x = probe()
        if y is None:
            print("（读不到 player 内部状态，跳过运动断言）")
        else:

    
            print("玩家最终状态：x=%.1f  y=%.1f  vy=%.1f" % (x, y, vy))
            if y > 300:
                print("✅ 玩家确实在上升（y 从 200 涨到 %.0f）" % y)
            else:
                print("⚠️ 玩家 y=%.0f，几乎没上升 —— 自动弹跳可能没生效" % y)
    except Exception as e:
        print("（状态探针失败：%s）" % e)

    
    return 0


if __name__ == "__main__":
    sys.exit(main())
