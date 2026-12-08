# 推送到 GitHub

仓库已经整理好并完成本地提交（2 个 commit），只差推到 GitHub。

## 前提

在 GitHub 上新建一个**空仓库**（不要勾选 README / .gitignore / License）：

- Repository name: `yunti-wentian`
- Owner: `737415119-source`
- Public / Private 随意

## 方式一：我给 token，你睡觉（推荐）

1. 打开 https://github.com/settings/tokens
2. **Generate new token (classic)**
3. 勾选 **`repo`** 权限，有效期选 7 天即可
4. 把生成的 `ghp_...` 发给我

我会执行推送，之后建议你**立刻删除这个 token**。

## 方式二：你自己跑三条命令

在 `C:\Users\HuTao\Desktop\千星奇域_新项目\github\yunti-wentian` 目录下：

```bash
git remote add origin https://github.com/737415119-source/yunti-wentian.git
git branch -M main
git push -u origin main
```

执行 `git push` 时会弹窗要求登录，用浏览器授权 GitHub 账号即可（Git for Windows 自带凭据管理器，通常不需要手动输 token）。

## 验证推送成功

打开 `https://github.com/737415119-source/yunti-wentian`，应该能看到：

```
README.md
.gitignore
lua/yunti-wentian.lua
docs/         （8 个文档）
assets/       （6 张图）
tools/        （检查与测试工具）
```

## 当前仓库内容

| 目录 | 文件数 | 说明 |
|---|---|---|
| `lua/` | 1 | 主脚本 4335 行 |
| `docs/` | 8 | 企划书、玩法、发布文案、版本更新、排查清单、部署、节点图、需求 |
| `assets/` | 6 | 封面、加载图、4 张预览截图 |
| `tools/` | 17 | 8 项静态检查 + 本地假宿主测试 + 数据生成脚本 |

总计约 **873 KB**，2 个 commit。
