# mathematica-skill

<p align="center"><img src="assets/icon-512.png" width="140" alt="mathematica-skill"></p>

[![ci](https://github.com/1837620622/mathematica-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/1837620622/mathematica-skill/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/1837620622/mathematica-skill)](https://github.com/1837620622/mathematica-skill/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Node 16+](https://img.shields.io/badge/node-16%2B-339933)
![MCP](https://img.shields.io/badge/MCP-11%20tools-34495E)

**简体中文** · [English](README.en.md)

**让 Agent 真正控制 Mathematica 干活，而不是生成看起来像结果的图片。**

CLI + MCP + Agent Skill 三个入口共用一条固定链路：自然语言或作业材料 → 可运行、可复算的 `.nb` → Wolfram 原生导出的 PNG/PDF 与数据文件 → 独立复算验收 → 白名单交付。

<p align="center"><img src="assets/notebook-preview.svg" alt="Mathematica 笔记本界面示意图"></p>

*界面示意图，由本仓库绘制，非 Mathematica 实际截图。图中笔记本对应 `examples/01-sine.json` 生成的 `sine-and-its-integral.nb`。*

## 解决什么问题

多数所谓「Mathematica AI 工具」止步于生成代码片段或一张相似的图：

- 生成的 `.nb` 打开只有文字，没有可执行单元；
- 用 Python 画一张图塞进 Notebook，冒充 Wolfram 输出；
- 声称「已验证」，实际一次都没运行过；
- 换台机器打开就报路径不存在；
- 交付目录里塞满 `.py`、`.json`、日志和截图。

这个项目就是把这些做法逐条堵死。做法只有三条：

1. **数学只来自有许可证的 Wolfram 内核。** 符号推导、数值积分、方程求解、优化、统计、动力学、随机过程走 `Integrate` / `DSolve` / `NDSolve` / `NMinimize` / `LinearModelFit` / `RandomVariate`；图形走 `Plot` / `ListLinePlot` / `ParametricPlot3D` / `Graphics` / `Graphics3D` / `ArrayPlot`，由 `Rasterize` + `Export` 原生导出。Python 只做四件事：调度进程、复制文件、检查产物、比较数值。它不碰最终数学，也不重绘最终图。
2. **Notebook 必须是真的。** `.nb` 由 Mathematica 自己的解析器和导出器生成，执行由真实前端完成：`NotebookOpen → NotebookEvaluate[InsertResults → True] → NotebookSave → NotebookClose → 重新打开`。代码单元保存的是源码原文，注释、缩进、空行都在，不是把文字塞进 Text 单元冒充代码。
3. **没有证据就不说通过。** `verified` 只有一条路径能拿到：内核真的算出 checks；前端真的打开、执行、保存、重新打开；新进程独立复算逐项一致；PNG 尺寸正确、非空白、文件完整；交付目录只有白名单文件。缺一项就是 `draft` 或 `blocked`，报告里写清缺什么。

## 工作流程

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#fdf0ee", "primaryTextColor": "#1a1c1f", "primaryBorderColor": "#c0392b", "lineColor": "#8e1c14", "secondaryColor": "#fff6f2", "tertiaryColor": "#ffffff", "edgeLabelBackground": "#fdf0ee", "fontFamily": "Helvetica, Arial, sans-serif"}}}%%
flowchart TB
    U["题目 / 旧 .nb / CSV / 图片"] --> T["task.json<br/>Wolfram 代码 · checks · outputs · delivery"]
    T --> L["lint<br/>词法检查 + 危险调用策略，默认阻断"]
    L --> K["Wolfram 内核计算<br/>捕获 $Failed、消息、Abort、超时"]
    K --> N["Mathematica 前端<br/>NotebookOpen → NotebookEvaluate → NotebookSave → 重新打开"]
    N --> X["原生导出<br/>PNG / PDF / CSV / XLSX，导出后回读校验"]
    X --> V["独立复算<br/>新进程重跑 checks，逐项数值或符号比较"]
    V --> C{"全部一致？"}
    C -->|是| D["verified：deliver 白名单目录<br/>.nb + 必要 .wl + 图和数据 + manifest"]
    C -->|否| F["draft / blocked<br/>validation.json 写明缺哪一项"]
```

`run` 的阶段固定为 `intake → inspect → plan → lint → preflight → native_build → native_evaluate → export → close → reopen → rerun → compare → review → deliver`，哪一步没过就停在哪一步。

## 安装

**先说明：截至 v0.1.7，这个包还没有发布到 npm 和 PyPI**，`npx mathematica-skill`、`npm i -g mathematica-skill`、`pip install mathematica-skill` 现在都会 404。能用的三条路都从 GitHub 取 0.1.7：

| 方式 | 命令 | 适合 |
| --- | --- | --- |
| 不安装，直接用 | `npx -y github:1837620622/mathematica-skill doctor --frontend` | 先试一下 |
| Release 资产全局安装 | 下载 [mathematica-skill-0.1.7.tgz](https://github.com/1837620622/mathematica-skill/releases/download/v0.1.7/mathematica-skill-0.1.7.tgz)，再 `npm i -g ./mathematica-skill-0.1.7.tgz` | 长期用，`mathematica-skill` 直接可用 |
| 源码（Python） | `git clone https://github.com/1837620622/mathematica-skill.git && cd mathematica-skill && pip install .` | Python 项目里用，或要改代码 |

三条路行为一致：同一套 Python 调度层、同一批 `wolfram/` 脚本、同一个 Skill。npm 包已带 Python 源码与 `wolfram/`，不需要再 `pip install` 一次。

前置条件：

| 需要 | 说明 |
| --- | --- |
| Python 3.10+ | 只用于调度；npx / npm 方式会自动寻找本机 Python |
| Mathematica 或 Wolfram Engine | 真正算数学、生成 `.nb`；没有它只能出 `draft`，`verified` 永远是 `false` |
| Node 16+ | 只有 npx / npm 方式需要 |

macOS 上 `python3` 如果来自 Xcode 命令行工具会是 3.9，不够用：`brew install python@3.12`，或从 python.org 安装。

### 接入 Agent：Skill + MCP

```bash
mathematica-skill install --mcp-client claude          # Claude Code
mathematica-skill install --mcp-client claude-desktop  # Claude 桌面版
mathematica-skill install --mcp-client codex
mathematica-skill install --mcp-client opencode
mathematica-skill install --mcp-client cursor --config ~/.cursor/mcp.json
mathematica-skill install --target ~/.claude/skills      # 只装 Skill，不配 MCP
mathematica-skill install --dry-run                      # 先看会写哪些文件
```

`install` 做两件事：把 `mathematica-native` 复制到宿主技能目录（带 `.mathematica-skill.json` 标记，卸载时只删带标记的目录）；往宿主 MCP 配置里合并一个 `mathematica-skill` 键，不覆盖其他 MCP，已存在同名键时提醒用 `--force`。

Claude 桌面版：macOS 写 `~/Library/Application Support/Claude/claude_desktop_config.json`，Windows 写 `%APPDATA%\Claude\claude_desktop_config.json`。写完要完全退出并重新打开，配置只在启动时读取。配置里的 `env` 会带 `PYTHONPATH`（源码或 npm 安装时）和 `PYTHONUTF8`，因为桌面版不经过 npm 包装脚本。用 `npx` 临时运行时包目录在 npm 缓存里，缓存清掉配置就失效，建议先全局安装。

`update` / `rollback` / `uninstall` 只动自己创建的文件：每次覆盖或删除前，把被改内容存进 `~/.mathematica-skill/backups/` 的同一份快照（`000001-<时间>-<标签>`，序号递增）。`rollback` 先校验快照完整，整组还原成功后才删快照，再执行一次继续往前退；v0.1.2 及之前留下的旧备份仍可回滚。详见 [docs/INSTALL.md](docs/INSTALL.md)。

## 跑一遍示例

```bash
mathematica-skill doctor --frontend    # 有没有内核、许可证能不能用、有没有 Notebook 前端
mathematica-skill example --write task.json
mathematica-skill plan task.json
mathematica-skill run  task.json --out work --seed 20261031
```

产物：

```text
work/<run>/deliver/<name>/
├── sine-and-its-integral.nb     # 真实 Notebook，带 Output
└── sine.png                     # Wolfram 原生导出的 1600×900
```

没有 Mathematica 的机器只能出 draft，`verified` 永远 `false`：

```bash
mathematica-skill run task.json --allow-draft
mathematica-skill build task.json --draft --out build/
```

## 命令与 MCP 工具

| 命令 | 作用 |
| --- | --- |
| `doctor` | 内核 / 许可证 / 前端 / AgentTools 探测，支持 `--json` |
| `plan` | 只解析任务，输出计划，不启动内核 |
| `lint` | 词法 + 危险调用静态检查 |
| `run` | 完整流水线，产出 verified 交付或明确的失败状态 |
| `build` | 只生成 `.nb` + `.wl`（`--draft` 无需 Mathematica） |
| `evaluate` | 用前端执行一个已有 `.nb` |
| `compute` | 快速执行一段 Wolfram 代码，返回结果与消息；不做交付，永远 `verified=false` |
| `edit` | 修改既有 `.nb`（替换/插入/追加/删除单元、改标题、翻转标题语言） |
| `export` | 从真实表达式导出 PNG/PDF/CSV/XLSX |
| `verify` | 干净内核执行 checks，可与上一轮比较 |
| `install` / `update` / `uninstall` / `rollback` | Skill 安装与 MCP 配置，支持 `--dry-run` |
| `example` | 输出可运行的任务 JSON |
| `mcp serve` | 启动 MCP stdio 服务 |

MCP 侧共 11 个工具：

```text
mathematica_doctor             mathematica_plan              mathematica_lint
mathematica_build              mathematica_run               mathematica_compute
mathematica_evaluate_notebook  mathematica_edit_notebook     mathematica_export
mathematica_verify             mathematica_example
```

`mathematica_compute` 接受 `code` 或 `code_path`，可选 `working_dir`（`Import` 相对路径的基准）和 `figure_path`（结果是图形时复制出 PNG）。它只回答「内核算出了什么」，不做 checks 与复算，返回里 `verified` 永远 `false`；要交付请用 `mathematica_run`。

所有工具返回结构化 JSON 文本，内部错误也是 JSON（`isError: true`），不把异常栈抛给客户端。工具名前缀 `mathematica_`，不会和官方 Wolfram MCP 冲突。

## task.json：Agent 与内核之间唯一的契约

```json
{
  "schema_version": "1.0",
  "title": "Logistic map and Lyapunov exponent",
  "language": "zh",
  "seed": 20261031,
  "assumptions": ["r = 4 处于完全混沌区", "跳过前 1000 步瞬态"],
  "sources": ["data/series.csv"],
  "tasks": [
    {
      "id": "logistic",
      "prompt": "计算 r = 4 时 Logistic 映射的 Lyapunov 指数并画出轨道。",
      "code": "orbit = NestList[4. # (1 - #) &, 0.123456, 5000];\nlyap = Mean[Log[Abs[4. (1 - 2 Most[orbit])]]];\nfig = ListLinePlot[orbit[[1 ;; 300]], Frame -> True];",
      "checks": [
        {"id": "lyap_value", "kind": "numeric", "expression": "lyap", "expected": 0.6931,
         "abs_tol": 0.01, "description": "r=4 时理论值 ln2"},
        {"id": "orbit_length", "kind": "numeric", "expression": "Length[orbit]", "expected": 5001}
      ]
    }
  ],
  "outputs": [
    {"id": "orbit_fig", "task": "logistic", "kind": "figure", "filename": "orbit.png",
     "expression": "fig", "width": 3840, "height": 2160, "dpi": 300, "title": "Logistic 轨道"}
  ],
  "delivery": {"name": "logistic-delivery", "include": ["orbit_fig"]},
  "metadata": {"deliver_code": false}
}
```

规则：

- `code` 必须是能跑的 Wolfram Language，不写伪代码。
- `checks` 必须给可比较的 `expected` 和容差；至少要有一条，否则 `run` 在进入内核之前就以 `CHECKS_EMPTY` 拦下。
- `outputs[].expression` 必须在前面的代码里算过。
- `outputs[].dpi`（默认 300）只决定 PNG 的打印分辨率：导出时按 `width`×`height` 精确像素栅格化，再把 dpi 写进 PNG 的 pHYs；流水线回读 pHYs 并与任务值比对（容差 0.05 dpi）。
- `outputs[].preset` 可省写宽高：如 `"preset": "4k"` 等价于 `"width": 3840, "height": 2160`（其余预设与 `wolfram/PlotTheme.wl` 的 `msFigurePresets` 一致，见 [docs/CLI.md](docs/CLI.md)）；显式 `width`/`height` 优先。
- `sources` 只能是相对路径，运行时会复制进隔离目录。
- `delivery.include` 决定哪些 output 进客户目录。

完整字段见 [docs/CLI.md](docs/CLI.md) 与 `mathematica_skill/models.py`；可运行示例在 [examples/](examples)。

## 语言跟随与改既有 Notebook

`language` 写 `auto` 时按材料判断：

- 题目（`prompt` / `notes` / `subject` / 标题 / 假设）里汉字 ≥ 8 且占比 ≥ 15% → 中文，否则英文。
- 题目判不出来时看 `sources` 里的 `.nb`：先解码 `\:xxxx` 形式的 7-bit 转义，再比较「中文片段 vs 英文句子」的占比（≥ 25%），所以英文作业里引用一句中文不会翻转语言。
- 代码字符串（含 `[]{};=<>|&_$`）不算英文正文，代码很多的中文作业仍判中文。
- 图内文字同步换字体：macOS 用 PingFang SC，Windows 用微软雅黑，Linux 用 Noto Sans CJK；无前端时按平台约定顺序挑，不会在 Linux 上写死 macOS 字体。

修改既有 Notebook：

```bash
mathematica-skill edit 旧作业.nb --edits edits.json --out 新作业.nb
mathematica-skill edit 旧作业.nb --op "replace_cell:4=sol = DSolveValue[...];" --in-place
mathematica-skill edit 旧作业.nb --language zh --out 中文版.nb
```

写入由 Mathematica 完成（`Export[..., "NB"]`），随后脚本重新导入核对每个字符串，Python 再校验 UTF-8 与 U+FFFD，任何字符丢失都判失败，不会交付乱码文件。

- 不给 `--out` 时写同目录 `<名字>-edited.nb`；已存在则自动加 `-2`、`-3`，不静默覆盖。
- 只有 `--in-place` 才覆盖源文件，且先写 `<名字>.nb.<时间戳>.bak`（同秒重名自动加序号）。
- 内部工作目录用系统临时目录，成功后自动清理，不在用户目录留 `_edit/`。
- `--edits` 不能和 `--op` / `--title` / `--language` 混用，混用直接报错而不是静默忽略。

## 验证边界（必读）

| 环境 | 能证明什么 |
| --- | --- |
| 无 Mathematica | 只能生成 draft；`verified` 永远 false |
| 有内核无前端 | 能算 `.wl`、能出 PNG、能对账；`.nb` **不能**标 verified |
| 内核 + 前端 | 完整链路；仍需独立复算通过 |
| 只在 Linux 跑过 | 不能声称 macOS/Windows 已验证 |

`compute` 不在上表的交付路径里：它只回答「内核算出了什么」，`verified` 永远为 `false`。`tests/native` 里的测试是「有内核 + 前端」那一行的实际证据，没跑过就不算。各平台跑到了哪一步，以 [COMPATIBILITY.md](COMPATIBILITY.md) 为准。

审查者只需看两样东西：`_validation/validation.json` 的 `findings`，以及 `native` 段里的 `frontend_used / output_cells / failed_outputs`。

## 安全

- 任务代码视为不可信：`Run`、`RunProcess`、`URL*`、本机绝对路径、`LibraryLoad` 默认阻断。
- `--allow-external` 只把阻断降级为 warning，并写进报告。
- 不上传题目、数据、Notebook；所有计算本地完成。
- 不内置、不分享激活信息；许可证不可用就停。

细节见 [skills/mathematica-native/references/security.md](skills/mathematica-native/references/security.md) 与 [docs/SECURITY.md](docs/SECURITY.md)。

## 目录结构

```text
mathematica-skill/
├── mathematica_skill/        # Python 调度层（只做 I/O、进程、校验）
├── wolfram/                  # 原生侧：Notebook 构建/执行/导出/验证 + 方法库 + 绘图主题
├── skills/mathematica-native/  # Agent Skill：SKILL.md + references
├── examples/                 # 可运行任务示例
├── tests/                    # unit / integration / native
├── bin/                      # npx / npm 入口（薄包装，调用同一套 Python）
├── docs/                     # 安装、架构、CLI、验证、安全、macOS
└── .github/workflows/        # 静态检查与测试
```

## 开发与测试

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest -q                     # 单元测试（不需要 Mathematica）
python3 scripts/check.py                 # 词法检查 + WL 括号平衡 + 测试
python3 -m pytest tests/native -m native -ra   # 装有 Mathematica 的机器上跑真实验收（无许可证会 skip）
```

需要真实内核的测试标记为 `@pytest.mark.native`，普通 CI 上直接跳过，**不会**假装通过。

## 许可

MIT，见 [LICENSE](LICENSE)。Wolfram Mathematica 本身是商业软件，本项目不包含、不修改、不绕过其授权。

本仓库是非官方的第三方工具，与 Wolfram Research 无隶属关系；Mathematica 与 Wolfram 是 Wolfram Research, Inc. 的商标。
