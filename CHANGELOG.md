# Changelog

## 0.1.7 - 2027-01-02

### 变更
- **图标重做**：`assets/icon.svg` 与 `icon.png` / `icon-512.png` / `icon-256.png` 换成对齐
  Mathematica 软件图标外观重做的原创矢量 Spikey——仍用本仓库自己的菱形六十面体（60 个黄金
  菱形面）几何，按公开产品标志的视角搜索到二重对称轴前倾 −28.25°、自转 157.25°（剪影缩到同一尺寸
  的 IoU 0.955，宽高比 0.966 对官方 0.968），按实测亮度分位重设红—粉—深酒红渐变与约 9% 紫色
  冷调小面点缀（3 块互不相邻的小面分散在三个不同尖角上，不是连成条的支架状）；不下载、不嵌入、不描摹官方图片或其像素。提交的是「对齐外观 + 右下角深色圆角方标
  `»_`」版（角标占宽 16.4%，不遮挡主体尖角），`scripts/make_icon.py --no-badge` 可生成不带
  角标的 A 版。README 顶部图标改用 512 px PNG（140 px 显示下 ≥2 倍像素），中英文 README 页脚
  加非官方声明（与 Wolfram Research 无隶属关系；Mathematica 与 Wolfram 是其商标）。
- **README 展示图**：新增 `assets/notebook-preview.svg`（中英文 README 共用），按
  `wolfram/BuildNotebook.wls` 为 `examples/01-sine.json` 生成的真实单元结构绘制 Mathematica
  笔记本界面示意（`In[1]:=` / `Out[2]=`、右侧单元括号、语法配色、原生 `Plot` 输出）；
  图注如实写明「界面示意图，由本仓库绘制，非 Mathematica 实际截图」。Mermaid 流程示意图
  的配色统一到同一视觉。
- **npm 包范围补全**：`package.json` 的 `files` 加入 `docs/MACOS.md`、`docs/INSTALL.md`
  与 README 引用的 `assets/icon-512.png`、`assets/icon-256.png`、`assets/notebook-preview.svg`；
  `pyproject.toml` 的共享 assets 列表同步。
- **安装提示修正**：`bin/mathematica-skill.js` 找不到 Python 3.10+ 时的提示从
  `… npx mathematica-skill doctor`（npm 上 404）改为
  `MATHEMATICA_SKILL_PYTHON=/path/to/python3 npx -y github:1837620622/mathematica-skill doctor`，
  与 README / `docs/INSTALL.md` 的 GitHub 分发方式一致；`tests/unit/test_packaging.py`
  加测试锁住提示文本、README 图片与打包清单。

### 清理
- 仓库内无垃圾文件：已跟踪与工作区均未发现 `*.diff`、`*.patch`、`*.orig`、`*.rej`、`*.bak`、
  `*.log`、`*.tmp`、`.DS_Store`、`tmp/`、`debug*` 或副本类文件，无需删除。
- 删除已完全合并进 `main` 的远端分支 `fix/review-followups`（领先提交 0，删除前已做完整
  `git bundle --all` 备份）。
- 删除 9 条 `headSha` 已不是任何现存分支或 tag 顶端的过时失败 CI 运行记录（2026-10-31 ×7、
  2027-01-01 ×2）；现存 `main` 顶端及保留运行的结论均为 success。run 53169200243 第 1 次
  attempt 被取消的记录无法单独删除，整个 run 以 attempt 2 成功保留。

### 已验证 / 未验证
- 已验证：本机 Linux（Python 3.12）`python3 -m pytest -q -m "not native"` 298 passed、
  3 deselected，`python3 scripts/check.py` 全过；临时 Node 20.18.1 下 `npm pack --dry-run --json`
  与实际 `npm pack` 核对成员（61 个文件，`docs/INSTALL.md`、`docs/MACOS.md` 与 README 引用的
  3 个图片均在包内，无 `__pycache__`）；新图标与示意图用 resvg-py 按 140 px、512 px、1024 px、
  1200 px 栅格化并目视检查；对齐后星形剪影与公开产品标志的归一化 IoU 0.955。
- 未验证：本机无 Wolfram 内核与前端，界面示意图是按官方笔记本样式与本仓库真实单元结构绘制的
  示意图，不是 Mathematica 实际截图；真实 Mathematica 前端里的字体与渲染细节未在本机核对。
  图标是按公开产品标志的视角/配色对齐的原创矢量图，不是官方图片或其像素拼接。

## 0.1.6 - 2027-01-02

### 修复
- **中文字体回退文档与代码对齐**：`skills/mathematica-native/references/macos.md` 的字体回退列表补上
  `Hiragino Sans GB` 及 `msCJKFonts` 其余候选（`Microsoft YaHei`、`SimHei`、`Noto Sans CJK SC`、
  `Source Han Sans SC`、`WenQuanYi Micro Hei`、`Arial Unicode MS`），与 `wolfram/PlotTheme.wl`
  的 `msCJKFonts` 一致；`docs/MACOS.md` 写明完整中文候选清单与有/无前端时的挑选方式。
  `README.md`、`README.en.md`、`plotting.md`、`notebook.md` 经核对一致，未改。

### 已验证 / 未验证
- 已验证：本机 Linux（Python 3.12）`pytest -q -m "not native"` 296 passed、3 deselected，
  `scripts/check.py` 全过；静态比对文档字体列表与 `msCJKFonts` 无缺项。
- 未验证：本机无 Wolfram 内核与前端，真机 `$FontFamilies` 过滤、实际字体选择与 Rasterize 4K
  字形未实跑。

## 0.1.5 - 2027-01-01

### 修复
- **`outputs[].dpi` 真的生效**：`ExportGraphics.wls` 以前只 `Export[target, image, "PNG"]`，
  任务里的 `dpi`（默认 300）被校验、写进 plan 却从不用到。现在矢量图用
  `Rasterize[..., RasterSize -> {width, height}]` 一次栅格化到精确像素（不再用 `ImageSize` 先按屏幕
  分辨率栅格化再由 `fitImage` 重采样），导出时用 `Image[image, ImageResolution -> dpi]` 和
  `Export[..., "PNG", ImageResolution -> dpi]` 把 dpi 写进 PNG 的 pHYs 元数据（依据官方
  `ImageResolution`/`PNG` 导出文档与 Wolfram 开发者说明）。
- **`ComputeCode.wls` 的写死分辨率改为参数**：图导出从 `ImageResolution -> 200` 写死值改为读第 6 个
  参数（`compute_code(..., dpi=200)`、CLI `compute --dpi`、MCP `mathematica_compute.dpi`，72–1200），
  缺省仍为 200，像素尺寸行为不变；导出 `PNG` 同时带 `ImageResolution -> dpi`。
- **`plotqa.py` 回读 PNG 的 pHYs**：`read_png` 新增 `pixels_per_meter`/`dpi`，`validate_png` 增
  `expected_dpi`（容差 0.05 dpi，pHYs 以整数像素/米存储，1 ppm = 0.0254 dpi），`validate_artifacts`
  按任务 `outputs[].dpi` 比对，缺 pHYs、不是每米单位或数值不符都报 `PNG_INVALID`（消息带原因）；
  `compute` 的图也按 `--dpi` 回读校验。
- **MCP 协议版本跟上 SDK**：支持到 `2025-11-25` 握手（协议集合加入 `2025-11-25`，默认/回落值从
  `2025-06-18` 改为 `2025-11-25`，与 mcp SDK 2.4.1 的 `HANDSHAKE_PROTOCOL_VERSIONS`/`LATEST_HANDSHAKE_VERSION` 一致）；
  `2026-07-28` 的无握手新模式（`server/discover` + 每请求 `_meta` 信封）**未实现**，也不在 initialize
  层声称支持它：SDK 客户端 `mode=auto` 探测 `server/discover` 得到 -32601 后回退 `initialize`，本服务回
  `2025-11-25`（本机 SDK 2.4.1 客户端实测）。
- **`docs/VALIDATION.md` 更新到 v0.1.5**（296 passed / 3 skipped），补上 pHYs 校验与 MCP 版本协商的
  证据，以及「Wolfram 侧写 dpi 未经真内核验证」的边界说明；`docs/CLI.md` 与中英 README 写明 `dpi` 的
  实际效果和 `compute --dpi`。

### 新增
- **`outputs[].preset` 尺寸预设**：`"preset": "4k"` 等价于 `"width": 3840, "height": 2160`，其余预设
  （`hd`/`fullhd`/`4k-portrait`/`a4-300`/`a4-landscape-300`）与 `wolfram/PlotTheme.wl` 的 `msFigurePresets`
  逐项一致（`models.FIGURE_PRESETS`，有单测逐项对照 WL 表）；显式 `width`/`height` 可覆盖预设；plan 与
  导出的 task.json 同时给出预设名与换算后的宽高，未知预设报 `INVALID_TASK`。

### 测试
- 新增 `tests/unit/test_mcp_protocol.py`（6 条：版本集合、initialize 协商与回落、stdio 探针、SDK 常量
  一致性、SDK 真客户端握手），`tests/unit/test_png_resolution.py`（7 条：pHYs 读回、容差、缺 pHYs、
  非每米单位、任务 dpi 校验），`test_compute.py` 增 dpi 参数与校验 4 条，`test_adapters.py` 增第 6 参数
  1 条，`test_models.py`/`test_workflow.py` 增 preset 5 条；`tests/conftest.py` 的固定 PNG 带上 200 dpi 的 pHYs。

### 已验证 / 未验证
- 已验证：本机 Linux（Python 3.12）`pytest` 296 passed、3 skipped，`scripts/check.py` 全过；
  mcp SDK 2.4.1 真客户端 `mode=auto`/`mode=legacy` 实测协议版本 2025-11-25、11 个工具。
- 未验证：Wolfram 内核侧实际导出的 PNG 是否带 pHYs（本环境无内核，本机无真机记录）；CI 未装 mcp SDK，
  SDK 客户端测试在 CI 上 skip；`preset` 在 Wolfram 侧只是换算后的宽高，WL 不读 `preset` 字段。

## 0.1.4 - 2027-01-01

### 修复
- **`mathematica_skill/cli.py` 去掉冗余导入**：模块级 `from .workflow import ...` 里的 `plan_task` 未使用
  （ruff F401），而 `_plan()` 里已有局部 `from .workflow import plan_task`（F811）；从模块级导入列表去掉
  `plan_task`，保留 `_plan()` 的局部导入，运行时行为不变。
- **包内 README 安装说明与实际分发一致**：npm 打包带入的根 `README.md` 已改为 GitHub Release / 源码两条
  安装路径，不再出现 `npx mathematica-skill` / `npm i -g mathematica-skill` 这类当前会 404 的命令；安装示例、
  Skill 与 `docs/INSTALL.md` 的版本引用同步到 0.1.4。

## 0.1.3 - 2027-01-01

### 修复
- **回滚顺序不再由目录名字典序决定**：之前 `rollback` 按快照目录名字典序取「最新」，同一秒内先 `install`
  再 `configure_mcp` 时 `…-skill` 排在 `…-mcp` 后面，只还原 skill；configure 晚一秒时又只还原 mcp，
  另一次覆盖留在原地。现在每个事务分配单调递增的序号，快照目录名为 `000001-<时间>-<标签>`，序号存在
  `~/.mathematica-skill/backups/.sequence.json`（临时文件 + `os.replace` 原子写入；损坏或缺失时从
  现有目录名恢复并修回）；分配时先用 `os.mkdir` 原子占住 `backups/.claims/<序号>` 再建快照目录，
  时钟只影响可读时间，同一秒内或并发分配都不会撞号。
- **一条用户命令是一个事务**：`install --mcp-client` 里的 Skill 安装与 MCP 配置写入共用一份快照；
  `rollback` 一次还原该事务备份的全部目标，不再只还原其中一份。快照里的 `meta.json` 记录目标与事务前的
  manifest，回滚先校验快照完整（meta、payload、无 `.partial` 残留）再动宿主文件，全部成功后才恢复
  manifest 并删除这份快照；再执行一次 `rollback` 继续往前退。
- **`uninstall` 删除前先备份**：以前 uninstall 直接删目录，rollback 撤不回来；现在被删目录与 manifest
  一起进入事务快照，可以回滚恢复。
- **备份写入防中断**：单个目标先复制到快照内的 `.partial-*` 临时目录，写完 sidecar 后原子改名；
  中途失败清理临时项，没有完成任何备份就不留空快照。
- **兼容旧快照**：v0.1.2 及之前产生的 `<时间>-<标签>` 快照仍能识别和回滚，排序时排在带序号的新快照之前。

### 测试
- 新增 17 条回归测试（`tests/unit/test_installer.py`）：同秒/跨秒事务顺序、CLI 单命令单事务、旧快照兼容
  排序、序号文件损坏回退、快照不完整拒绝回滚且不触碰宿主文件、备份中途失败清理、uninstall 回滚、
  CRLF 配置按字节还原、Windows 路径编码、并发序号唯一、`.claims` 占位残留顺延。

### 已验证 / 未验证
- 已验证：本机 Linux（Python 3.12）`pytest` 268 passed、3 skipped（native 用例无 Wolfram 内核而 skip），
  `scripts/check.py` 全过；npm 打包后在临时 HOME 实跑「安装 → 配 MCP → 回滚」并逐项核对。
- 未验证：Windows 实机端到端未跑，Windows 相关行为由 CI `windows-latest` 与 Windows 路径单元测试覆盖。

## 0.1.2 - 2027-01-01

### 修复
- **`scripts/check.py` 在 Windows 上读 pytest 输出时解码失败**：`run_tests` 以 `text=True` 读取子进程输出但没指定编码，
  Windows runner 默认按 cp1252 解码，pytest 输出里一旦出现 UTF-8 中文就抛 `UnicodeDecodeError`，
  真实的失败信息被盖住，只剩一行「pytest 失败」。现在给子进程设置 `PYTHONIOENCODING=utf-8`，
  并以 `encoding="utf-8", errors="replace"` 读取输出。
- **一次安装备份多个目标时跨秒会拆成两个快照**：`install` 给每个目标备份时各自按当时的秒数取快照目录名，
  两个目标恰好跨过整秒边界就分属两个快照，`rollback` 只还原后一个，前一个留在被覆盖后的状态
  （v0.1.1 首个 CI run 的 Windows `npm package` job 首次运行失败就是这个：
  `test_two_targets_share_one_snapshot` 偶发 `assert 1 == 2`，其失败文本里的中文又触发了上面的解码异常）。
  现在一次 `install` 只分配一个快照目录，批次内所有目标共用，不再依赖秒数。
  新增回归测试 `test_targets_backed_up_across_second_boundary_share_one_snapshot`（用步进时钟稳定复现跨秒）。

## 0.1.1 - 2027-01-01

### 安装与文档
- 安装器默认目标补 `~/.agents/skills`（Codex、Cursor 等宿主读取的通用位置，父目录存在时才装），旧 `~/.codex/skills` 保留给已有安装。
- `skills/mathematica-native/SKILL.md`：补齐 `license: MIT`；安装示例不再用只在克隆根目录成立的 `pip install -e .`，改为 `npx mathematica-skill …` / `npm i -g mathematica-skill`（也可以 `pip install mathematica-skill`），并注明 `--mcp-client` 的可选值。

### 修复
- **Claude 桌面版 MCP 配置**：`install --mcp-client claude-desktop` 写入的 `env` 现在包含 `PYTHONUTF8`，
  源码或 npm 安装时还包含 `PYTHONPATH`。此前 npx 安装后 GUI 宿主启动 MCP 会 `ModuleNotFoundError`。
  OpenCode 使用 `environment` 键，Codex TOML 同步写入。
- **Codex TOML 强制重装**：替换段时改用函数替换，Windows 路径里的反斜杠不再被正则吃掉。
- **没有 checks 不能 verified**：`run` 在进入内核之前以 `CHECKS_EMPTY` 拦下；`validate_checks` 对
  「没有检查记录」和「检查数为 0」都改为 error（此前只是 warning，零检查任务可以走到 verified）。
- **被门禁拦下的运行也写验收报告**：preflight 阶段拦下时同样写出 `_validation/validation.json` 与 `VALIDATION.md`。
- **MCP 工具名断言**：`tests/unit/test_mcp_server.py` 改为精确集合比较；README 里的工具数量从错误的 9 改为实际的 11（改动前代码里是 10 个）。
- **引擎探测超时统一为 60 秒**：此前 `detect` 默认 25 秒，CLI、MCP 和 workflow 里还有 45 秒上限，操作本身的超时（如 `run` 的 900 秒）也会缩短探测。现在所有入口共用 `ENGINE_PROBE_TIMEOUT`。
- **WL 显式 UTF-8**：所有加载文件的 `Get` 都指定 `CharacterEncoding -> "UTF-8"`，因为 `$CharacterEncoding` 的默认值随平台变化，而 Python 写出的代码和库都是 UTF-8。入口脚本里的中文字符串改为 `\:xxxx` 转义，代码部分只剩 ASCII（有静态测试）。

- **compute 不再覆盖用户符号**：包装器的变量改为放在 `Module` 里，用户代码里的 `value`、`messages`、`args` 等不再被赋成包装器的内部值（此前 `Simplify[value + 1]` 会算出错误结果，且仍然 `ok: true`）。
- **图形导出失败不再静默成功**：结果里带上 `figure_error`；调用方要了 PNG 却拿不到时返回 `PLOT_EXPORT_FAILED`，没要图时作为 `FIGURE_NOT_WRITTEN` 警告返回。

### 新增
- `compute` 子命令与 `mathematica_compute` MCP 工具：在真实内核里执行一段代码，返回最后一个表达式的值、
  消息和可选 PNG。结果永远 `verified=false`，不进入 checks、Notebook 与复算流程。
- `wolfram/ComputeCode.wls`：快速计算的 WL 侧，结果走 `result.json`，图形只导出到内部目录。
- `mathematica_skill/policy.py`：危险调用扫描从 `workflow.py` 移出，`run` 与 `compute` 共用。
- `mathematica_skill/paths.py::unique_path`：目标已存在时加 `-2`，不静默覆盖。
- `tests/native/`：真实内核验收，没有许可证时明确 `skipped: no Wolfram engine`。
- `tests/integration/test_mcp_launch.py`：用配置里的 command/env 在干净环境启动 MCP。

- **建模库随 compute 预加载**：`DomainMethods.wl` 与 `PlotTheme.wl` 在计算前加载，参考文档里的 `ms*` 函数可以直接调用。结果的 `libraries` 字段报告每个库是否加载成功。`run` 的计算脚本和 Notebook 目前不预加载，见 `references/examples.md`。

### 删除
- `WolframscriptAdapter.evaluate_code`：没有调用方、没有测试，由 `compute_code` 替代。

### 验证范围
- **已验证**（本环境，无 Mathematica）：静态检查、Python 单元与集成测试（246 通过，3 个 native 测试 skip）、
  干净环境下按配置启动 MCP 并列出 11 个工具、零检查门禁在无内核时的拦截、安装器配置合并与 TOML 替换。
- **已验证（非原生路径，本环境实际执行）**：`run --allow-draft` 得到 draft（退出码 4）；无检查的 `run` 得到 blocked（退出码 3，在预检阶段停止）；`compute` 的无内核、策略拦截、语法错误分别返回 `ENGINE_NOT_FOUND`、`POLICY_BLOCKED`、`INVALID_TASK`；Claude 桌面版配置写入后，MCP 服务能列出 11 个工具并返回结构化错误。
- **未验证**：所有真内核与前端路径，包括 `compute`、`run`、`tests/native` 和 `ComputeCode.wls` 本身；
  macOS 与 Windows 实机均未运行。

## 0.1.0 — 首个可用版本

### 新增

**Python 调度层**
- `mathematica_skill/models.py`：`task.json` schema（tasks / checks / outputs / delivery / sources），
  含路径安全、Unicode 文件名、Windows 保留名、check 类型与容差校验。
- `mathematica_skill/workflow.py`：14 阶段状态机，逐阶段记录 `state.json`。
- `mathematica_skill/adapter_wolframscript.py`：wolframscript 与裸内核双通道，
  优先读结果文件、回退解析 stdout，进程组超时 kill。
- `mathematica_skill/validation.py`：产物、Notebook 结构、checks、复算、交付白名单五组门禁。
- `mathematica_skill/plotqa.py`：纯标准库 PNG 解析（IHDR/IDAT/滤波还原），只读检查尺寸、空白、单色。
- `mathematica_skill/reporting.py`：`validation.json` + `VALIDATION.md`，含验证边界声明。
- `mathematica_skill/installer.py`：安装/更新/回滚/卸载 + 五种客户端 MCP 配置合并，支持 `--dry-run`。
- `mathematica_skill/mcp_server.py`：标准库实现的 MCP stdio 服务，9 个 `mathematica_*` 工具，
  兼容换行 JSON 与 `Content-Length` 帧。
- `mathematica_skill/cli.py`：`doctor/plan/lint/run/build/evaluate/export/verify/install/update/uninstall/rollback/example/mcp`。

**Wolfram 原生侧**
- `wolfram/BuildNotebook.wls`：用真实解析器验证语法，再用源码原文建 Input 单元（保留注释与排版）。
- `wolfram/EvaluateNotebook.wls`：`UsingFrontEnd` + `NotebookEvaluate[InsertResults -> True]` +
  `NotebookSave` + 重开，统计 Output 单元与 `$Failed` 输出。
- `wolfram/ExportGraphics.wls`：等比缩放 + 白边补齐到声明像素，PNG/PDF/SVG/CSV/XLSX/JSON/TXT 原生导出。
- `wolfram/VerifyResults.wls`：干净内核执行 checks，支持与上一轮逐项比较。
- `wolfram/DomainMethods.wl`：Logistic、Lorenz（含变分方程 + QR 的 Lyapunov）、延迟嵌入、
  RQA（RR/DET/ENTR）、Hurst、GBM、对数收益率、年化波动率、盒计数维数，附带自检。
- `wolfram/PlotTheme.wl`：学术主题、色盲友好配色、常用像素预设、面板组合。

**Agent Skill**
- `skills/mathematica-native/SKILL.md` 与 9 篇 references（workflow / notebook / plotting /
  mathematics / validation / examples / macos / compatibility / security）。

**工程**
- 114 个单元测试，覆盖模型、路径、词法、PNG、安装器、MCP 协议、状态机、验证门禁。
- `scripts/check.py`：编译检查 + 未使用导入 + 行宽 + WL 括号平衡 + pytest。
- GitHub Actions：三平台静态检查与测试，原生测试标记为 `native` 并跳过（不伪造通过）。

### 0.1.0 追加

- `language: "auto"`：按题目与 `sources` 里的 `.nb` 自动判定中英文，英文作业出英文、
  中文模版出中文；`PlotTheme` 增加中文图字体选择（PingFang SC / 微软雅黑 / Noto CJK 回退）。
- `mathematica-skill edit` + MCP `mathematica_edit_notebook` +
  `wolfram/EditNotebook.wls`：在既有 `.nb` 上按单元序号替换/插入/追加/删除、改标题、
  翻转固定标题语言。写后重新 Import 核对每个字符串，Python 侧再查 UTF-8 与 U+FFFD，
  任一不满足即 `ENCODING_MISMATCH`，不产出乱码文件。默认另存新文件，`--in-place` 先备份。
- 新增 `examples/06-edit-notebook.json`。

### 0.1.0 安装与 macOS

- 新增 npm 包与 `bin/mathematica-skill.js`：`npx mathematica-skill ...`、`npm i -g mathematica-skill`
  装完即用。包装脚本自动寻找 Python 3.10+（含 macOS GUI 环境里的
  `/opt/homebrew/bin`、`/Library/Frameworks/Python.framework/...`），并设置 `PYTHONPATH`
  指向包内源码，不需要二次 `pip install`。
- `pip install` 现在会把 `wolfram/`、`skills/`、`assets/` 装到 `<prefix>/share/mathematica-skill/`；
  `wolfram_dir()` / `skill_dir()` 覆盖源码树、npm 包、venv、`--user`、`--target` 五种布局。
- 新增 `--mcp-client claude-desktop`：macOS 写
  `~/Library/Application Support/Claude/claude_desktop_config.json`，Windows 写 `%APPDATA%\Claude\...`。
- macOS：补全 `/etc/paths` 与 `/etc/paths.d/*` 到子进程 `PATH`（Finder 启动的进程 PATH 很短）；
  版本排序改读 `.app` 的 `Info.plist`；同版本优先带前端的 `Mathematica.app`；
  `doctor` 新增 `product`、`frontend_capable`、`arch_match`，Wolfram Engine 直接标记无前端，
  前端探活超时抬到 60-180 秒；`scripts/check.py` 增加版本一致性与 npm 布局检查。

### 验证范围

- 已用真实执行验证：词法检查、schema 校验、PNG 解析、安装器、MCP 协议、无内核/无前端时的失败路径。
- **未验证**：真实 Wolfram 内核计算、真实前端 Notebook 执行、原生 PNG 图面、macOS/Windows 实机端到端。
  详见 `docs/VALIDATION.md`。开发环境没有 Mathematica 许可证，因此这些链路一律标为未验证。
