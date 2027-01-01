# mathematica-skill

<p align="center"><img src="assets/icon-512.png" width="140" alt="mathematica-skill"></p>

[![ci](https://github.com/1837620622/mathematica-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/1837620622/mathematica-skill/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/1837620622/mathematica-skill)](https://github.com/1837620622/mathematica-skill/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Node 16+](https://img.shields.io/badge/node-16%2B-339933)
![MCP](https://img.shields.io/badge/MCP-11%20tools-34495E)

[简体中文](README.md) · **English**

**Let an agent actually drive Mathematica — not draw a picture that looks like the answer.**

A CLI, an MCP server and an Agent Skill over one fixed pipeline: a task description or course material → a runnable, recomputable `.nb` → native Wolfram PNG/PDF and data files → independent re-computation → whitelisted delivery.

<p align="center"><img src="assets/notebook-preview.svg" alt="Mathematica notebook interface schematic"></p>

*Interface schematic, drawn by this repository — not an actual Mathematica screenshot. The notebook shows what `examples/01-sine.json` produces as `sine-and-its-integral.nb`.*

## Why this exists

Most "AI for Mathematica" tools stop at code snippets or a look-alike image:

- the `.nb` opens as plain text with no executable cells;
- a Python-drawn PNG is pasted in and presented as Wolfram output;
- the tool says "verified" without ever running the kernel;
- the notebook breaks on another machine because paths were absolute;
- the delivery folder is full of `.py`, `.json`, logs and screenshots.

This project closes each of those holes with three rules:

1. **Mathematics comes only from a licensed Wolfram kernel.** Symbolic derivation, numerical integration, equation solving, optimization, statistics, dynamics and random processes go through `Integrate` / `DSolve` / `NDSolve` / `NMinimize` / `LinearModelFit` / `RandomVariate`; figures go through `Plot` / `ListLinePlot` / `ParametricPlot3D` / `Graphics` / `Graphics3D` / `ArrayPlot`, exported natively with `Rasterize` + `Export`. Python does exactly four things: launch processes, copy files, inspect artifacts, compare numbers. It never performs the mathematics and never redraws the final figure.
2. **The notebook must be real.** The `.nb` is produced by Mathematica's own parser and exporter and executed by a real front end: `NotebookOpen → NotebookEvaluate[InsertResults → True] → NotebookSave → NotebookClose → reopen`. Code cells keep the original source text, so comments, indentation and blank lines survive; they are not text cells pretending to be code.
3. **No evidence, no "verified".** `verified` has exactly one path: the kernel really evaluates every check; the front end really opens, evaluates, saves and reopens; a fresh process recomputes and matches item by item; PNG dimensions are exact, the image is not blank and the file is intact; the delivery folder contains only whitelisted files. Miss one and the run is `draft` or `blocked`, and the report says which gate failed.

## Workflow

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#fdf0ee", "primaryTextColor": "#1a1c1f", "primaryBorderColor": "#c0392b", "lineColor": "#8e1c14", "secondaryColor": "#fff6f2", "tertiaryColor": "#ffffff", "edgeLabelBackground": "#fdf0ee", "fontFamily": "Helvetica, Arial, sans-serif"}}}%%
flowchart TB
    U["Problem / old .nb / CSV / image"] --> T["task.json<br/>Wolfram code · checks · outputs · delivery"]
    T --> L["lint<br/>lexical checks + risky-call policy, blocked by default"]
    L --> K["Wolfram kernel<br/>captures $Failed, messages, Abort, timeouts"]
    K --> N["Mathematica front end<br/>NotebookOpen → NotebookEvaluate → NotebookSave → reopen"]
    N --> X["Native export<br/>PNG / PDF / CSV / XLSX, read back after export"]
    X --> V["Independent re-run<br/>fresh process re-evaluates checks, numeric or symbolic, item by item"]
    V --> C{"All matching?"}
    C -->|Yes| D["verified: deliver whitelist folder<br/>.nb + optional .wl + figures and data + manifest"]
    C -->|No| F["draft / blocked<br/>validation.json says which gate failed"]
```

The stages of `run` are fixed: `intake → inspect → plan → lint → preflight → native_build → native_evaluate → export → close → reopen → rerun → compare → review → deliver`. Whichever gate fails, the run stops there.

## Install

**Read this first: as of v0.1.7 the package is not published to npm or PyPI.** `npx mathematica-skill`, `npm i -g mathematica-skill` and `pip install mathematica-skill` all return 404 today. These three routes work and all fetch 0.1.7 from GitHub:

| Route | Command | Use it when |
| --- | --- | --- |
| No install | `npx -y github:1837620622/mathematica-skill doctor --frontend` | Trying it out |
| Global install from the release asset | Download [mathematica-skill-0.1.7.tgz](https://github.com/1837620622/mathematica-skill/releases/download/v0.1.7/mathematica-skill-0.1.7.tgz), then `npm i -g ./mathematica-skill-0.1.7.tgz` | Everyday use, `mathematica-skill` on PATH |
| From source (Python) | `git clone https://github.com/1837620622/mathematica-skill.git && cd mathematica-skill && pip install .` | Python projects or modifying the code |

All three run the same orchestration layer, the same `wolfram/` scripts and the same skill. The npm tarball already ships the Python source and `wolfram/`, so no second `pip install` is needed.

Requirements:

| Need | Notes |
| --- | --- |
| Python 3.10+ | Orchestration only; npx / npm routes locate a local Python |
| Mathematica or Wolfram Engine | Does the actual math and builds `.nb`; without it only drafts are possible and `verified` stays `false` |
| Node 16+ | Only for the npx / npm routes |

On macOS the `python3` from Xcode command line tools is 3.9 and too old: `brew install python@3.12`, or install from python.org.

### Hook it into an agent: Skill + MCP

```bash
mathematica-skill install --mcp-client claude          # Claude Code
mathematica-skill install --mcp-client claude-desktop  # Claude Desktop
mathematica-skill install --mcp-client codex
mathematica-skill install --mcp-client opencode
mathematica-skill install --mcp-client cursor --config ~/.cursor/mcp.json
mathematica-skill install --target ~/.claude/skills      # skill only, no MCP config
mathematica-skill install --dry-run                      # show which files would be written
```

`install` does two things: copies `mathematica-native` into the host skill directory (marked with `.mathematica-skill.json`, so uninstall only removes marked directories), and merges one `mathematica-skill` key into the host MCP config without touching other servers; an existing key needs `--force`.

Claude Desktop: macOS writes `~/Library/Application Support/Claude/claude_desktop_config.json`; Windows writes `%APPDATA%\Claude\claude_desktop_config.json`. Fully quit and reopen Claude Desktop afterwards; the config is read only at launch. The config carries `PYTHONPATH` (source or npm installs) and `PYTHONUTF8`, because GUI hosts do not go through the npm wrapper. A `npx` run lives in the npm cache and the config breaks once that cache is cleared, so prefer a global install.

`update` / `rollback` / `uninstall` only touch files this tool created: before overwriting or deleting anything, the previous content is saved into one snapshot under `~/.mathematica-skill/backups/` (`000001-<time>-<label>`, increasing sequence). `rollback` validates the snapshot first and restores the whole group, then removes the snapshot; run it again to go further back. Backups left by v0.1.2 and earlier still roll back. See [docs/INSTALL.md](docs/INSTALL.md).

## First run

```bash
mathematica-skill doctor --frontend    # kernel, licence, notebook front end
mathematica-skill example --write task.json
mathematica-skill plan task.json
mathematica-skill run  task.json --out work --seed 20261031
```

Output:

```text
work/<run>/deliver/<name>/
├── sine-and-its-integral.nb     # real notebook with evaluated Output
└── sine.png                     # native Wolfram export, 1600×900
```

On a machine without Mathematica, draft only, `verified` stays `false`:

```bash
mathematica-skill run task.json --allow-draft
mathematica-skill build task.json --draft --out build/
```

## Commands and MCP tools

| Command | Purpose |
| --- | --- |
| `doctor` | Kernel / licence / front end / AgentTools probe, `--json` supported |
| `plan` | Parse a task and print the plan without starting a kernel |
| `lint` | Lexical and risky-call checks |
| `run` | Full pipeline; either a verified delivery or an explicit failure state |
| `build` | Only produce `.nb` and `.wl` (`--draft` needs no Mathematica) |
| `evaluate` | Run an existing `.nb` in the front end |
| `compute` | Run one block of Wolfram code and return the result and messages; never a delivery (`verified=false`) |
| `edit` | Edit an existing `.nb`: replace/insert/append/delete cells, retitle, flip heading language |
| `export` | Export figures and data from real expressions |
| `verify` | Evaluate checks in a clean kernel, optionally compare with a previous run |
| `install` / `update` / `uninstall` / `rollback` | Skill and MCP configuration, `--dry-run` supported |
| `example` | Print a runnable task JSON |
| `mcp serve` | Start the MCP stdio server |

Eleven MCP tools:

```text
mathematica_doctor            mathematica_plan             mathematica_lint
mathematica_build             mathematica_run              mathematica_compute
mathematica_evaluate_notebook mathematica_edit_notebook    mathematica_export
mathematica_verify            mathematica_example
```

`mathematica_compute` takes `code` or `code_path`, plus optional `working_dir` (the base for relative `Import` paths) and `figure_path` (copies out the PNG when the result is a graphic). It only answers "what did the kernel compute": it runs no checks and no re-run, and `verified` is always `false`. Use `mathematica_run` for a delivery.

Every tool returns structured JSON text; internal errors are JSON too (`isError: true`), never a stack trace to the client. The `mathematica_` prefix avoids collisions with the official Wolfram MCP server.

## task.json: the one contract between agent and kernel

```json
{
  "schema_version": "1.0",
  "title": "Logistic map and Lyapunov exponent",
  "language": "en",
  "seed": 20261031,
  "assumptions": ["r = 4 is fully chaotic", "first 1000 iterates discarded"],
  "sources": ["data/series.csv"],
  "tasks": [
    {
      "id": "logistic",
      "prompt": "Compute the Lyapunov exponent for r = 4 and plot the orbit.",
      "code": "orbit = NestList[4. # (1 - #) &, 0.123456, 5000];\nlyap = Mean[Log[Abs[4. (1 - 2 Most[orbit])]]];\nfig = ListLinePlot[orbit[[1 ;; 300]], Frame -> True];",
      "checks": [
        {"id": "lyap_value", "kind": "numeric", "expression": "lyap", "expected": 0.6931, "abs_tol": 0.01},
        {"id": "orbit_length", "kind": "numeric", "expression": "Length[orbit]", "expected": 5001}
      ]
    }
  ],
  "outputs": [
    {"id": "orbit_fig", "task": "logistic", "kind": "figure", "filename": "orbit.png",
     "expression": "fig", "width": 3840, "height": 2160, "dpi": 300, "title": "Logistic orbit"}
  ],
  "delivery": {"name": "logistic-delivery", "include": ["orbit_fig"]},
  "metadata": {"deliver_code": false}
}
```

Rules:

- `code` must be runnable Wolfram Language, never pseudocode.
- `checks` must carry a comparable `expected` and a tolerance; at least one check is required, otherwise `run` stops before the kernel with `CHECKS_EMPTY`.
- `outputs[].expression` must have been computed by the code above.
- `outputs[].dpi` (default 300) only sets the print resolution of the PNG: figures are rasterized at exactly `width`×`height` pixels and the dpi is written to the PNG pHYs chunk, which the pipeline reads back and compares with the task value (0.05 dpi tolerance).
- `outputs[].preset` is shorthand for width/height: `"preset": "4k"` equals `"width": 3840, "height": 2160` (the other presets mirror `msFigurePresets` in `wolfram/PlotTheme.wl`, see [docs/CLI.md](docs/CLI.md)); explicit `width`/`height` take precedence.
- `sources` are relative paths, copied into an isolated run directory.
- `delivery.include` selects which outputs reach the client folder.

Full field reference in [docs/CLI.md](docs/CLI.md) and `mathematica_skill/models.py`; runnable examples in [examples/](examples).

## Language following and editing existing notebooks

With `language: "auto"`:

- The prompt (`prompt` / `notes` / `subject` / title / assumptions) is Chinese when it has ≥ 8 CJK characters at ≥ 15% share, English otherwise.
- If the prompt is inconclusive, a `.nb` under `sources` decides: `\:xxxx` 7-bit escapes are decoded first, then Chinese fragments are compared against English sentences (≥ 25%), so one Chinese quote in an English assignment does not flip the language.
- Code strings (containing `[]{};=<>|&_$`) do not count as English prose, so a code-heavy Chinese assignment still stays Chinese.
- Plot fonts follow: PingFang SC on macOS, Microsoft YaHei on Windows, Noto Sans CJK on Linux; without a front end the platform order is used, never hard-coding a macOS font on Linux.

Editing an existing notebook:

```bash
mathematica-skill edit old.nb --edits edits.json --out new.nb
mathematica-skill edit old.nb --op "replace_cell:4=sol = DSolveValue[...];" --in-place
mathematica-skill edit old.nb --language zh --out chinese.nb
```

The write is done by Mathematica (`Export[..., "NB"]`); the script re-imports and checks every string, then Python verifies UTF-8 and U+FFFD — any lost character fails the edit instead of delivering a garbled file.

- Without `--out` the result is `<name>-edited.nb` next to the source; if it exists, `-2`, `-3` are appended rather than overwriting.
- Only `--in-place` overwrites the source, after writing `<name>.nb.<timestamp>.bak` (a counter is added on same-second collisions).
- Scratch work uses the system temp directory and is removed on success; no `_edit/` is left in the user's folder.
- `--edits` cannot be combined with `--op` / `--title` / `--language`; mixing them is an error, not a silent ignore.

## Verification boundary (read this)

| Environment | What it can prove |
| --- | --- |
| No Mathematica | Draft only; `verified` stays false |
| Kernel, no front end | `.wl` runs, figures export, checks compare; the `.nb` **cannot** be verified |
| Kernel and front end | Full pipeline, still subject to the independent re-run |
| Only tested on Linux | Cannot claim macOS or Windows verification |

`compute` is not on the delivery path: it only answers "what did the kernel compute", and `verified` is always `false`. Tests under `tests/native` are the actual evidence for the "kernel and front end" row; if they have not been run, that row is unproven. How far each platform has been run is recorded in [COMPATIBILITY.md](COMPATIBILITY.md).

A reviewer only needs two things: `findings` in `_validation/validation.json`, and `frontend_used / output_cells / failed_outputs` in the `native` section.

## Security

- Task code is untrusted: `Run`, `RunProcess`, `URL*`, host-absolute paths and `LibraryLoad` are blocked by default.
- `--allow-external` downgrades a block to a warning and records it in the report.
- Nothing is uploaded: tasks, data and notebooks stay local.
- Activation data is never bundled, shared or bypassed; an unusable licence is a stop condition.

Details: [skills/mathematica-native/references/security.md](skills/mathematica-native/references/security.md) and [docs/SECURITY.md](docs/SECURITY.md).

## Layout

```text
mathematica-skill/
├── mathematica_skill/        # Python orchestration (I/O, processes, gates only)
├── wolfram/                  # native side: build/evaluate/export/verify, methods, plot theme
├── skills/mathematica-native/  # Agent Skill: SKILL.md + references
├── examples/                 # runnable tasks
├── tests/                    # unit / integration / native
├── bin/                      # npx / npm entry (thin wrapper over the same Python)
├── docs/                     # install, architecture, CLI, validation, security, macOS
└── .github/workflows/        # static checks and tests
```

## Development and tests

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest -q                     # unit tests, no Mathematica required
python3 scripts/check.py                 # lexical checks + WL bracket balance + tests
python3 -m pytest tests/native -m native -ra   # real acceptance on a machine with Mathematica (skips without a licence)
```

Tests that need a real kernel are marked `@pytest.mark.native`; public CI skips them and never fakes a pass.

## Licence

MIT, see [LICENSE](LICENSE). Mathematica itself is commercial software; this project does not contain, modify or circumvent its licensing.

This repository is an unofficial third-party tool and is not affiliated with Wolfram Research; Mathematica and Wolfram are trademarks of Wolfram Research, Inc.
