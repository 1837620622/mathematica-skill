# 验证记录 / Validation log

本文件记录**真实执行过**的验证，以及尚未验证的部分。没有记录的环境一律视为未验证。

## 当前状态（v0.1.7）

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| Python 单元 + 集成测试 | 通过（298 passed, 3 skipped） | `python3 -m pytest -q`；3 个 native 测试因无 Wolfram 内核 skip |
| WL 词法/括号检查 | 通过 | `python3 scripts/check.py` |
| 项目自检（无 Mathematica） | 通过 | `doctor` 正确报告 `engine_usable: false` |
| README 图标与笔记本界面示意图 | 通过（目视检查） | `assets/icon.svg` 按公开产品标志对齐视角与配色（剪影 IoU 0.955，宽高比 0.966 对官方 0.968；官方参考图只在本地对照，未进仓库），与 `assets/notebook-preview.svg` 用 resvg-py 栅格化为 PNG 逐张查看（140 px、512 px、1024 px、1200 px）；示意图是仓库绘制，不是 Mathematica 实际截图 |
| 安装器 dry-run 与 MCP 配置合并 | 通过 | `install --target ... --dry-run`；`tests/unit/test_installer.py` |
| 干净环境按配置启动 MCP | 通过 | `tests/integration/test_mcp_launch.py`（cwd 在仓库外，只带配置里的 env） |
| MCP 协议（initialize/tools/list/tools/call/错误） | 通过 | `tests/unit/test_mcp_server.py`，工具名为精确集合 |
| MCP 协议版本协商 | 本机验证：2025-11-25（支持到 2025-11-25 握手；2026-07-28 的无握手新模式未实现） | `tests/unit/test_mcp_protocol.py`：stdio 探针 + 本机 mcp SDK 2.4.1 真客户端（`mode=auto` 与 `mode=legacy`）实测 `protocol_version = 2025-11-25`、11 个工具；CI 没有装 mcp SDK，SDK 那两条测试在 CI 上 skip，只跑 stdio 探针 |
| PNG pHYs 分辨率校验（Python 侧） | 通过 | `tests/unit/test_png_resolution.py`：带 pHYs 的固定 PNG 读回 dpi（容差 0.05 dpi）、缺 pHYs/不是每米/ dpi 不符均拦下；`validate_artifacts` 按 `outputs[].dpi` 比对 |
| Wolfram 侧写入 dpi（`ExportGraphics.wls` / `ComputeCode.wls`） | **未验证（需真内核）** | 本环境无 Wolfram 内核；改为 `Rasterize[..., RasterSize -> {w, h}]` + `Export[..., "PNG", ImageResolution -> dpi]`，依据官方文档与 Wolfram 开发者说明（见下），是否真的写出 pHYs 由真机上的 pHYs 校验判定 |
| PNG 尺寸预设（`outputs[].preset`，Python 侧） | 通过 | `tests/unit/test_models.py` / `test_workflow.py`：`"preset": "4k"` → 3840×2160，预设与 `wolfram/PlotTheme.wl` 的 `msFigurePresets` 逐项对照，未知预设报 `INVALID_TASK`，显式宽高可覆盖；WL 侧不读 `preset`（plan 与 task.json 已给出换算后的宽高） |
| 零检查任务被门禁拦下（无内核） | 通过 | `run` 在进入内核之前以 `CHECKS_EMPTY` 结束（退出码 3），`_validation/` 有报告 |
| CLI/MCP 非原生路径（本环境实际执行） | 通过 | `run --allow-draft` 得到 draft（退出码 4，`verified=false`）；`compute` 的无内核、策略拦截、语法错误分别返回 `ENGINE_NOT_FOUND`、`POLICY_BLOCKED`、`INVALID_TASK`；MCP `tools/call` 返回结构化错误 |
| 真内核计算（`compute`、`run`） | **未验证** | 开发环境无 Mathematica；`tests/native` 全部 skip：`skipped: no Wolfram engine` |
| `ComputeCode.wls` 实际执行 | **未验证** | 没有内核，WL 侧只做了括号平衡检查 |
| 真前端 Notebook 执行 | **未验证** | 同上 |
| 原生 PNG 尺寸与 dpi | **未验证** | 同上；Python 侧只校验文件，不重绘 |
| macOS 实机端到端 | **未验证** | 需要在装有 Mathematica 的机器上执行 |

> 说明：本仓库的开发环境没有 Wolfram 内核，因此所有 `ENGINE_NOT_FOUND` 分支都是**真实**跑过的，
> 而需要许可证的链路全部标为未验证。这一点不会被说成「已通过」。
>
> `dpi` 写进 PNG 的依据：官方 `ImageResolution` 文档（选项用于 Export/Rasterize，单位 dpi，对 PNG 等位图格式生效；
> `RasterSize` 决定像素数、覆盖像素尺寸）；官方 `PNG` 导出文档（导出选项同 Rasterize，含 `RasterSize`、`ImageResolution`）；
> Wolfram 社区里 Wolfram 开发者的说明（`RasterSize` 管像素数，`ImageResolution` 管每个像素的物理大小，
> `Export[..., ImageResolution -> dpi]` 写入 PNG 的 pHYs）。
> 以上为文档/社区依据，**本仓库没有在真内核上跑过**，真机验收以 `plotqa` 回读 pHYs 为准。
>
> MCP 协议版本依据 mcp SDK 2.4.1 的 `mcp_types.version`：`HANDSHAKE_PROTOCOL_VERSIONS` =
> `("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")`，`LATEST_HANDSHAKE_VERSION` = `"2025-11-25"`；
> `"2026-07-28"` 属于 `MODERN_PROTOCOL_VERSIONS`（每请求 `_meta` 信封，无 initialize 握手，经 `server/discover` 探测），
> 所以没有加进 initialize 的版本集合；SDK 客户端 `mode=auto` 对 `server/discover` 收到 -32601 后回退 initialize，
> 实测拿到 2025-11-25。**支持到 2025-11-25 握手；2026-07-28 的无握手新模式未实现。**

## 复现命令

```bash
python3 -m pip install -e .
python3 -m pytest -q
python3 scripts/check.py
mathematica-skill doctor --json
```

## 在装有 Mathematica 的机器上补齐验证

```bash
mathematica-skill doctor --frontend --json > doctor.json
python3 -m pytest tests/native -m native -ra        # 真内核 + 前端的端到端验收
mathematica-skill compute "Integrate[Sin[x], {x, 0, Pi}]"
mathematica-skill run examples/01-sine.json --out work --seed 20261031
# 期望：state.json 里 status=verified, verified=true
# 期望：_validation/validation.json 里 findings 无 error, reproduction.all_reproduced=true
```

`tests/native` 的输出里，`PASSED` 才是证据；`SKIPPED` 的原因会写明缺什么，不能当作通过。

把 `doctor.json` 关键字段、`state.json` 的 status、`validation.json` 的摘要贴回本文件，
并在 `COMPATIBILITY.md` 对应行标注「已验证」，才算完成该平台的验收。

## 已知限制

- 只有内核没有前端时，`.nb` 无法验证；`run` 会在 review 阶段 `blocked`。
- `--no-rerun` 会让 `all_reproduced` 缺失，review 会拦下，不会产出 verified。
- 混沌系统的 checks 需要按积分长度放宽容差；`1e-9` 对 Lyapunov 指数没有意义。
- 草稿 Notebook（`build --draft`）只是 token 化的预览，注释与格式不保证，永远不是 verified。
- README 的笔记本界面示意图（`assets/notebook-preview.svg`）由本仓库按 Mathematica 笔记本样式绘制，不是 Mathematica 实际截图。
