# 安装与接入 / Installation

**截至 v0.1.3，本包还没有发布到 npm 和 PyPI**：`npx mathematica-skill`、`npm i -g mathematica-skill`、`pip install mathematica-skill` 目前都会 404。下面三种入口都从 GitHub 取同一版本，行为完全一致（同一套 Python 调度层 + 同一批 Wolfram 脚本 + 同一个 Skill）：

| 方式 | 命令 | 适合 |
| --- | --- | --- |
| npx（不装，直接从 GitHub） | `npx -y github:1837620622/mathematica-skill doctor` | 试一下、临时用 |
| Release 资产全局安装 | 下载 [mathematica-skill-0.1.3.tgz](https://github.com/1837620622/mathematica-skill/releases/download/v0.1.3/mathematica-skill-0.1.3.tgz)，再 `npm i -g ./mathematica-skill-0.1.3.tgz` | 长期用，`mathematica-skill` 直接可用 |
| 源码安装（pip） | `git clone https://github.com/1837620622/mathematica-skill.git && cd mathematica-skill && pip install .` | Python 项目里用，或改代码 |

发布到 npm / PyPI 之后，`npx mathematica-skill` 与 `pip install mathematica-skill` 即可使用；当前版本按上表操作。

## 前置条件

| 需要 | 说明 |
| --- | --- |
| Python 3.10+ | 仅用于调度；npx/npm 方式会自动寻找本机 Python |
| Mathematica 或 Wolfram Engine | 真正算数学、生成 `.nb`；没有它只能出 `draft` |
| Node 16+ | 只有 npx / npm 方式需要 |

macOS 上 `python3` 来自 Xcode 命令行工具时是 3.9，不够用：

```bash
brew install python@3.12
# 或从 python.org 下载安装包
```

## npx（GitHub）

```bash
npx -y github:1837620622/mathematica-skill doctor --frontend
npx -y github:1837620622/mathematica-skill example --write task.json
npx -y github:1837620622/mathematica-skill run task.json --out work
npx -y github:1837620622/mathematica-skill install --mcp-client claude
```

想固定版本写 `github:1837620622/mathematica-skill#v0.1.3`。

## npm 全局（Release 资产）

```bash
curl -LO https://github.com/1837620622/mathematica-skill/releases/download/v0.1.3/mathematica-skill-0.1.3.tgz
npm i -g ./mathematica-skill-0.1.3.tgz
mathematica-skill doctor --frontend
```

Apple Silicon 上全局 bin 在 `/opt/homebrew/bin`，Intel Mac 在 `/usr/local/bin`。
终端能找到但 GUI 里的 Agent 找不到时，直接用 `npx`，或在 MCP 配置里写绝对路径。

## pip（源码）

```bash
git clone https://github.com/1837620622/mathematica-skill.git
cd mathematica-skill
pip install .
mathematica-skill doctor --frontend
```

安装时会把 `wolfram/`、`skills/`、`assets/` 一起装到 `<prefix>/share/mathematica-skill/`，
所以 `install` 和 `run` 都能找到它们。要改代码用 `pip install -e ".[dev]"`。
PyPI 上还没有这个包，`pip install mathematica-skill` 目前会 404。

## 装完立刻能用

```bash
mathematica-skill doctor --frontend        # 内核 / 许可证 / 前端
mathematica-skill example --write task.json
mathematica-skill run task.json --out work
ls work/*/deliver/*                        # 交付目录
```

没有 Mathematica 时 `engine_usable=false`，`run --allow-draft` 只出草稿，
`verified` 永远是 `false`。

## 接入 Agent

```bash
mathematica-skill install --mcp-client claude          # Claude Code
mathematica-skill install --mcp-client claude-desktop  # Claude 桌面版
mathematica-skill install --mcp-client codex
mathematica-skill install --mcp-client opencode
mathematica-skill install --mcp-client cursor
mathematica-skill install --target ~/.claude/skills      # 只装 Skill，不配 MCP
mathematica-skill install --dry-run                      # 先看会写哪些文件
```

`install` 做两件事：

1. 把 `mathematica-native` 这一个 Skill 复制到宿主的技能目录；目录里带
   `.mathematica-skill.json` 标记，卸载时只删带标记的目录。
2. 往宿主 MCP 配置里合并一个 `mathematica-skill` 键，不覆盖其他 MCP。

Claude 桌面版的配置文件：macOS 在 `~/Library/Application Support/Claude/claude_desktop_config.json`，
Windows 在 `%APPDATA%\Claude\claude_desktop_config.json`。写入后要完全退出并重新打开 Claude 桌面版，
配置只在启动时读取。配置里的 `env` 会带上 `PYTHONPATH`（源码或 npm 安装时）和 `PYTHONUTF8`，
因为桌面版不经过 npm 包装脚本。`npx` 的包目录在临时缓存里，缓存被清理后要重新执行一次 `install`，
或者改用 `npm i -g` / `pip install` 后再安装。

已有同名目录且不是本工具装的 → `INSTALL_CONFLICT`，要 `--force`；`--force` 前会先备份。

## 升级与卸载

```bash
mathematica-skill update            # 已安装目标原地更新
mathematica-skill rollback          # 撤销最近一次操作（install / update / uninstall / 配 MCP）
mathematica-skill uninstall         # 只删本工具装的目录（删前先备份）
mathematica-skill uninstall --dry-run
```

每次会改动宿主文件的操作（`install`、`install --mcp-client`、`update`、`uninstall`）把被覆盖或被删的内容
存进 `~/.mathematica-skill/backups/` 下的同一份快照（目录名 `000001-<时间>-<标签>`，序号递增），
所以 `install --mcp-client` 这种一条命令同时写 Skill 和 MCP 配置的操作，`rollback` 一次全部还原。
回滚前先校验快照完整，还原成功后才删除这份快照；再执行一次 `rollback` 继续往前退。
v0.1.2 及之前留下的旧备份仍可回滚，排在新的带序号快照之前。

## macOS 特别注意

1. **前端需要登录的桌面会话。** `UsingFrontEnd` 在 SSH、launchd 后台任务、无头 CI 里通常失败。
   先在 Finder 里手动打开一次 Mathematica，再在同一个用户会话里跑 `doctor --frontend`。
2. **Wolfram Engine 没有 Notebook 前端。** 免费引擎只能算 `.wl` 和出图，`.nb` 无法标记 verified；
   `doctor` 会直接给出 `frontend_capable: false`，不会让你白等一轮探活。
3. **架构要匹配。** Apple Silicon 上跑 x86 内核会走 Rosetta，慢好几倍；`doctor` 的 `arch_match`
   会提示不一致。
4. **首次检查给足时间。** 冷启动加许可证校验可能要 30-60 秒，`doctor --timeout 90` 更稳。

详细说明见 `docs/MACOS.md`。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| `找不到 Python 3.10 或更高版本` | 装新版 Python，或 `MATHEMATICA_SKILL_PYTHON=/path/to/python3 npx -y github:1837620622/mathematica-skill ...` |
| `ENGINE_NOT_FOUND` | 装 Mathematica/Wolfram Engine；或设 `MATHEMATICA_KERNEL` 指向 `WolframKernel` |
| `FRONTEND_UNAVAILABLE` | 见上面 macOS 第 1、2 条 |
| `LICENSE_UNAVAILABLE` | 在 Mathematica 里激活后再试；本工具不碰激活信息 |
| MCP 客户端看不到工具 | 重启客户端；确认配置里 command 用绝对路径 |
