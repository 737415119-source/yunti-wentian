#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lua_harness.py —— 用 lupa(Lua 5.3) + 假宿主，把主脚本的 OnStart/OnUpdate 真跑起来。

为什么需要（2026-10-17）：
    光"读代码"判断不出 UI 到底显不显示。比如技能冷却倒计时：
    代码看着对，但控件有没有建、visible 有没有真打开、text 有没有写进去，
    只有跑一遍才知道。这个假宿主就是为了在不进游戏的前提下回答这些问题。

它不做的事：不模拟命中仲裁、不渲染像素、不验证布局数学。
它只保证：脚本能跑起来、生命周期被调用、控件调用的【顺序和参数】能被检查。

用法：
    python -X utf8 lua_harness.py 第一关_可玩原型_v1.00.lua
"""
import sys
from pathlib import Path

from lupa import LuaRuntime

STUB = r"""
-- ===== 假宿主：把脚本用到的东西都造出来，并记录调用 =====
local created = {}      -- 所有控件
local logs = {}

local function newCtrl(kind, parent)
    local c = {
        _id = #created + 1, _kind = kind or "image", _parent = parent,
        _visible = true, _active = true, _text = nil, _size = {0, 0},
        _pos = {0, 0}, _rot = {0, 0, 0}, _events = {},
        _setVisibleCalls = 0, _textWrites = 0,
    }
    -- 任何 Set*/Add*/Get*/Remove* 方法都自动兜底
    setmetatable(c, {
        __index = function(t, k)
            local v = rawget(t, k)
            if v ~= nil then return v end
            if type(k) == "string" then
                if k == "GetChildren" then return function() return {} end end
                if k == "GetSizeDelta" then
                    return function(self) return self._size[1], self._size[2] end
                end
                if k == "GetLocalRotation" then
                    return function(self) return 0, 0, 0 end
                end
                if k == "GetGlobalCustomVariableValue" then return function() return nil end end
                return function(self, ...)
                    if k == "SetVisible" then
                        local v = ...
                        self._visible = v
                        self._setVisibleCalls = (self._setVisibleCalls or 0) + 1
                    elseif k == "SetActive" then
                        self._active = ...
                    elseif k == "SetSizeDelta" then
                        self._size = {..., select(2, ...)}
                    elseif k == "SetAnchoredPosition" then
                        self._pos = {..., select(2, ...)}
                    elseif k == "SetLocalRotation" then
                        self._rot = {...}
                    elseif k == "AddKeyEventListener" then
                        local et, cb = ...
                        self._events[#self._events + 1] = {ev = et, cb = cb, on = true}
                    elseif k == "AddCursorEventListener" then
                        local et, cb = ...
                        self._events[#self._events + 1] = {ev = et, cb = cb, on = true}
                    end
                    return nil
                end
            end
        end,
        __newindex = function(t, k, v)
            if k == "text" then
                rawset(t, "_text", v)
                rawset(t, "_textWrites", (rawget(t, "_textWrites") or 0) + 1)
            else
                rawset(t, k, v)
            end
        end,
    })
    created[#created + 1] = c
    return c
end

-- Enum：脚本里用到的都给它
local function E(...)
    local t = {}
    for _, n in ipairs({...}) do t[n] = n end
    return t
end
Enum = {
    ImageSource = E("StaticReference","Item","Equipment","Skill","UnitStatus","Faction","Currency","Prefab"),
    ImageType = E("Basic","Stretch"),
    CursorEventType = E("CursorDown","CursorUp","CursorEnter","CursorExit","CursorDrag","CursorBeginDrag","CursorEndDrag","CursorClick"),
    TextHorizontalAlignment = E("Left","Middle","Right"),
    TextVerticalAlignment = E("Top","Middle","Bottom"),
    KeyboardKeyCode = setmetatable({}, {__index = function(t,k) return k end}),
    ControllerKeyCode = setmetatable({}, {__index = function(t,k) return k end}),
    KeyEventType = setmetatable({}, {__index = function(t,k) return k end}),
    ControllerNavigationEventType = setmetatable({}, {__index = function(t,k) return k end}),
    CustomVariableEntityType = E("Level","PlayerSelf","AvatarSelf"),
    ParamType = E("Int","Float","String","Bool"),
    Device = E("KeyboardAndMouse","Mobile","Controller","MobileController"),
    StageMode = E("Beyond","Classic"),
    LanguageType = E("LanguageChs","LanguageEng"),
    ImageFillType = E("Unused","Horizontal","Vertical","Radial90","Radial180","Radial360"),
    ImageFillHorizontalType = E("Left","Right"),
    ImageFillVerticalType = E("Bottom","Top"),
    ImageFillRadial90Type = E("BottomLeft","TopLeft","TopRight","BottomRight"),
    ImageFillRadialType = E("Bottom","Left","Top","Right"),
    ImageMaskSoftEdgeMode = E("Percentage","Pixel"),
    UIAnimationLayer = E("AboveAllControls","BelowAllControls"),
    EaseType = setmetatable({}, {__index = function(t,k) return k end }),
}

Color = {
    FromRGBA = function(r,g,b,a) return {r,g,b,a or 255} end,
    FromRGB = function(r,g,b) return {r,g,b,255} end,
    ToRGBA = function(c) return c[1],c[2],c[3],c[4] end,
}

local signal = {}
function signal:AddInt() end
function signal:AddFloat() end
function signal:AddString() end
function signal:AddBool() end
function signal:SendSignal() end
function signal:AddParam() end
signal.__index = signal

local rootCtrl = newCtrl("server-container", nil)

game = {
    InstantiateClientUIControl = function(idx, parent)
        return newCtrl("inst-" .. tostring(idx), parent)
    end,
    GetUICanvasSize = function() return 1600, 900 end,
    GetGlobalCustomVariableValue = function() return nil end,
    ServerSignal = function(name) return setmetatable({name = name}, signal) end,
    PlayAudio2D = function(id) return 1 end,
    StopAudio = function() end,
    IsAudioAlive = function() return false end,
    GetDevice = function() return "KeyboardAndMouse" end,
    GetLanguageType = function() return "LanguageChs" end,
    GetStageMode = function() return "Beyond" end,
    IsTestPlay = function() return true end,
    GetText = function(s) return s end,
    FindClientUIRoot = function() return rootCtrl end,
    GetClientUIRoots = function() return {rootCtrl} end,
    GetClientUIControl = function() return rootCtrl end,
    DestroyClientUIControl = function() end,
    PrintClientUITree = function() end,
    SetControllerFocus = function() end,
    GetControllerFocus = function() return nil end,
    GetControllerLeftStickAxis = function() return 0, 0 end,
    GetControllerRightStickAxis = function() return 0, 0 end,
    PauseLevelTime = function() end,
    IsLevelTimePaused = function() return false end,
    Tween = function() return {SetEase=function(s) return s end,SetRelative=function(s) return s end,
        Play=function(s) return s end,Pause=function() end,Resume=function() end,
        Restart=function(s) return s end,Complete=function() end,Kill=function() end,
        SetOnComplete=function(s) return s end,SetOnStepComplete=function(s) return s end,
        SetLoops=function(s) return s end} end,
    TweenSequence = function() return {Append=function(s) return s end,
        AppendInterval=function(s) return s end,AppendCallback=function(s) return s end,
        Join=function(s) return s end,Insert=function(s) return s end,
        InsertCallback=function(s) return s end,Play=function(s) return s end,
        Pause=function() end,Resume=function() end,Restart=function(s) return s end,
        Complete=function() end,Kill=function() end,SetOnComplete=function(s) return s end,
        SetOnStepComplete=function(s) return s end,SetLoops=function(s) return s end} end,
}

script = setmetatable({ object = rootCtrl, alive = true, path = "main.lua",
    scriptMappingId = 1073742105, enabled = true }, {
    __index = function(t, k)
        if k == "EnableUpdate" or k == "RegisterServerSignalHandler" or
           k == "UnregisterServerSignalHandler" or k == "RegisterCustomVariableChangedHandler" or
           k == "UnregisterCustomVariableChangedHandler" or k == "Invoke" then
            return function() return nil end
        end
        if k == "GetParam" then return function() return nil end end
        return nil
    end,
})

function print(...)
    local parts = {}
    for i = 1, select("#", ...) do parts[#parts + 1] = tostring((select(i, ...))) end
    logs[#logs + 1] = table.concat(parts, " ")
end
printerr = print
typeof = function(v) return type(v) end

-- 包加载器：把真实的 artdata 模块交出去（由 Python 侧先执行好放在 __ARTDATA）
function require(name)
    if __ARTDATA then return __ARTDATA end
    error("artdata 没有预加载")
end

-- ===== 暴露给 Python 的接口 =====
H = {
    created = function() return created end,
    logs = function() return logs end,
    count = function() return #created end,
    -- 找出所有"写过 text 且当前 visible"的控件
    visibleTexts = function()
        local out = {}
        for _, c in ipairs(created) do
            local t = rawget(c, "_text")
            if type(t) == "string" and t ~= "" and rawget(c, "_visible") then
                out[#out + 1] = t
            end
        end
        return out
    end,
    dispatchKey = function(evName)
        local n = 0
        for _, c in ipairs(created) do
            for _, e in ipairs(c._events or {}) do
                if tostring(e.ev) == evName and e.on then
                    e.cb(true)
                    n = n + 1
                end
            end
        end
        return n
    end,
    keyEventNames = function()
        local out = {}
        for _, c in ipairs(created) do
            for _, e in ipairs(c._events or {}) do out[#out + 1] = tostring(e.ev) end
        end
        return out
    end,
}
"""


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = Path(sys.argv[1])
    src = path.read_text(encoding="utf-8-sig")

    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute(STUB)

    # ---- 先把真实的 artdata 模块执行出来，放进 __ARTDATA ----
    art = path.parent / "my_artdata.lua"
    if not art.exists():
        art = path.parent / "artdata.lua"
    if art.exists():
        art_src = art.read_text(encoding="utf-8-sig")
        try:
            L.execute("__ARTDATA = (function()\n" + art_src + "\nend)()")
            got = L.eval("type(__ARTDATA)")
            print("✅ 已加载数据模块 %s（返回 %s）" % (art.name, got))
        except Exception as e:
            print("❌ 数据模块执行失败:", e)
            return 1
    else:
        print("❌ 找不到数据模块（my_artdata.lua / artdata.lua）")
        return 1

    # 加载脚本（只编译，不执行）
    loader = L.eval("function(src, name) local f, err = load(src, name); return f, err end")
    f, err = loader(src, path.name)
    if f is None:
        print("❌ 编译失败:", err)
        return 1

    # 注入全局环境后执行（脚本是 chunk，直接跑）
    try:
        L.execute(src)
        print("✅ 脚本 chunk 执行完成（顶层定义就绪）")
    except Exception as e:
        print("❌ chunk 执行出错:", e)
        return 1

    H = L.globals().H
    print("控件总数:", H.count())

    # 调 OnStart
    try:
        L.globals().OnStart()
        print("✅ OnStart 跑完")
    except Exception as e:
        print("❌ OnStart 出错:", e)
        print("--- 最后 20 条日志 ---")
        logs = list(H.logs().values())
        for line in logs[-20:]:
            print("   ", line)
        return 1

    logs = list(H.logs().values())
    # 关键词过滤（排查时用），没有关键词就全打（太长的话自己加）
    import os
    kw = os.environ.get("HARNESS_GREP", "")
    show = [l for l in logs if (kw in l)] if kw else logs
    print("--- 启动日志（%d / %d 条%s）---"
          % (len(show), len(logs), ("，过滤：%s" % kw) if kw else ""))
    for line in show:
        print("   ", line)

    print()
    print("注册的按键事件名:")
    names = list(H.keyEventNames().values())
    print("   ", ", ".join(sorted(set(str(n) for n in names))))

    # 模拟按一次大招（L）
    n = H.dispatchKey("KeyboardCraftspersonKey21Down")
    print()
    print("派发 L(大招) 按键事件，命中监听数:", n)
    if n == 0:
        print("⚠️ 没找到 L 的监听 —— 可能是按键名不同，先看上面的清单")

    # 推进几帧
    for _ in range(3):
        L.globals().OnUpdate(0.016)

    texts = list(H.visibleTexts().values())
    print()
    print("可见文本控件内容:", texts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
