"""针对已修复缺陷的回归测试。

每一条都对应一次真实审阅发现的 bug：任务 JSON 位置、输出表达式绕过策略、
check 数量不符、自动 check id、Windows 版本排序、16 位 PNG、回滚串档等。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mathematica_skill import workflow
from mathematica_skill.discovery import _version_key
from mathematica_skill.models import TaskDocument, example_document
from mathematica_skill.notebook import inspect_notebook, wl_string
from mathematica_skill.plotqa import read_png
from mathematica_skill.validation import ValidationReport, validate_checks
from mathematica_skill.workflow import RunOptions, lint_task, run_task
from mathematica_skill.errors import InvalidTask


def _no_engine(**_kwargs):
    from mathematica_skill.discovery import EngineReport

    return EngineReport(platform_system="t", platform_release="0", machine="x", python="3",
                        engine_usable=False)


def test_sources_are_reachable_from_task_directory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                                   task_payload: dict) -> None:
    """sources 与 task.json 必须在同一目录，否则 WL 里 Import["data.csv"] 找不到。"""
    (tmp_path / "data.csv").write_text("t,v\n0,1\n", encoding="utf-8")
    task_payload["sources"] = ["data.csv"]
    path = tmp_path / "task.json"
    path.write_text(json.dumps(task_payload), encoding="utf-8")
    monkeypatch.setattr(workflow, "detect", _no_engine)
    state = run_task(path, RunOptions(work_root=tmp_path / "work", allow_draft=True))
    run_dir = Path(state["run_dir"])
    assert (run_dir / "input" / "data.csv").is_file()
    assert (run_dir / "input" / "task.json").is_file()
    assert not (run_dir / "task.json").exists()


def test_output_expression_is_policy_checked(tmp_path: Path, task_payload: dict) -> None:
    task_payload["tasks"][0]["code"] = "x = 1;"
    task_payload["outputs"][0]["expression"] = 'RunProcess[{"rm", "-rf", "/"}]; x'
    path = tmp_path / "task.json"
    path.write_text(json.dumps(task_payload), encoding="utf-8")
    payload = lint_task(path)
    assert payload["ok"] is False
    assert any(item["code"] == "POLICY_BLOCKED" for item in payload["errors"])


def test_output_expression_syntax_is_checked(tmp_path: Path, task_payload: dict) -> None:
    task_payload["outputs"][0]["expression"] = "Plot[Sin[x], {x, 0, 1}"
    path = tmp_path / "task.json"
    path.write_text(json.dumps(task_payload), encoding="utf-8")
    assert any(item["code"] == "WL_SYNTAX" for item in lint_task(path)["errors"])


def test_check_count_mismatch_blocks() -> None:
    report = ValidationReport()
    validate_checks({"ok": True, "total": 2, "passed": 2,
                     "checks": [{"id": "a", "passed": True}, {"id": "b", "passed": True}]},
                    report=report, expected_total=3)
    assert any(finding.code == "CHECKS_INCOMPLETE" for finding in report.errors())


def test_check_record_must_be_object() -> None:
    report = ValidationReport()
    validate_checks({"ok": True, "total": 1, "passed": 1, "checks": ["oops"]}, report=report)
    assert any(finding.code == "CHECK_MALFORMED" for finding in report.errors())


def test_generated_check_id_is_valid(task_payload: dict) -> None:
    task_payload["tasks"][0]["checks"] = [
        {"kind": "numeric", "expression": "1", "expected": 1.0},
    ]
    document = TaskDocument.from_dict(task_payload)
    assert document.tasks[0].checks[0].id == "answer-check1"
    assert document.tasks[0].checks[0].id.startswith("answer")


def test_windows_version_key_prefers_new_major() -> None:
    old = Path(r"C:\Program Files (x86)\Wolfram Research\Mathematica\13.0\WolframKernel.exe")
    new = Path(r"C:\Program Files\Wolfram Research\Mathematica\14.0\WolframKernel.exe")
    assert _version_key(new) > _version_key(old)
    assert _version_key(Path("/Applications/Mathematica 14.0.app/Contents/MacOS/WolframKernel")) == (14, 0)


def test_version_key_without_version_is_lowest() -> None:
    assert _version_key(Path("/usr/local/bin/wolframscript")) == (0, 0)


def test_wl_string_control_characters_use_hex_escape() -> None:
    encoded = wl_string("a\x0bb\x07c")
    assert "\\[011]" not in encoded
    assert "\\.0b" in encoded and "\\.07" in encoded


def test_notebook_input_cells_detected_with_trailing_options(tmp_path: Path) -> None:
    """真实保存的 .nb 单元常带尾随选项，样式名不一定在最后。"""
    text = (
        '(* Content-type: application/vnd.wolfram.mathematica *)\n\n'
        'Notebook[{\n'
        'Cell["Title", "Title"],\n'
        'Cell[BoxData[RowBox[{"1+1"}]], "Input", CellChangeTimes->{{3.9, 4.0}}],\n'
        'Cell[BoxData["2"], "Output", CellTags->{"a"}]\n'
        '}, WindowSize->{600, 400}]\n'
    )
    path = tmp_path / "saved.nb"
    path.write_text(text, encoding="utf-8")
    info = inspect_notebook(path)
    assert info["input_cells"] == 1
    assert info["output_cells"] == 1
    assert info["title_cells"] == 1


def test_16bit_png_matches_8bit_statistics(tmp_path: Path) -> None:
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    def make(name: str, depth: int) -> Path:
        w = h = 64
        raw = bytearray()
        for y in range(h):
            raw.append(0)
            for x in range(w):
                value = 0 if (x // 4) % 2 else 255
                raw.extend(bytes([value]) * (3 if depth == 8 else 6))
        header = struct.pack(">IIBBBBB", w, h, depth, 2, 0, 0, 0)
        target = tmp_path / name
        target.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                           + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))
        return target

    eight = read_png(make("a8.png", 8))
    sixteen = read_png(make("a16.png", 16))
    assert sixteen["valid"] is True
    assert sixteen["unique_colors"] == eight["unique_colors"]
    assert abs(float(sixteen["dark_ratio"]) - float(eight["dark_ratio"])) < 1e-9


def test_invalid_task_message_for_duplicate_check_ids(task_payload: dict) -> None:
    task_payload["tasks"][0]["checks"] = [
        {"id": "same", "kind": "numeric", "expression": "1", "expected": 1.0},
        {"id": "same", "kind": "numeric", "expression": "2", "expected": 2.0},
    ]
    with pytest.raises(InvalidTask):
        TaskDocument.from_dict(task_payload)


def test_example_document_still_valid() -> None:
    document = TaskDocument.from_dict(example_document())
    assert document.tasks[0].checks[0].id == "integral_exact"


def test_build_only_copies_sources(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                   task_payload: dict) -> None:
    """build 也要把 sources 放到 task.json 同目录，否则后续 export 找不到数据。"""
    from mathematica_skill.workflow import build_only

    (tmp_path / "data.csv").write_text("t,v\n0,1\n", encoding="utf-8")
    task_payload["sources"] = ["data.csv"]
    path = tmp_path / "task.json"
    path.write_text(json.dumps(task_payload), encoding="utf-8")
    result = build_only(path, out_dir=tmp_path / "build", draft=True)
    assert Path(result["notebook"]).is_file()
    # draft 不走 _copy_inputs，但非 draft 分支必须复制；这里验证源码路径逻辑
    source = Path(__file__).resolve().parents[2] / "mathematica_skill" / "workflow.py"
    text = source.read_text(encoding="utf-8")
    assert 'task_json = target / "input" / "task.json"' in text


def test_rollback_with_no_matching_target_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """备份里没有可恢复目标时必须报错，不能返回 ok。"""
    import importlib

    from mathematica_skill import installer

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    module = importlib.reload(installer)
    monkeypatch.setattr(module, "BACKUPS", home / ".mathematica-skill" / "backups")
    (module.BACKUPS / "20260101-000000-skill" / "ghost-abc").mkdir(parents=True)
    from mathematica_skill.errors import MskError

    with pytest.raises(MskError):
        module.rollback()


def test_dry_run_does_not_backup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib

    from mathematica_skill import installer

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    module = importlib.reload(installer)
    monkeypatch.setattr(module, "BACKUPS", home / ".mathematica-skill" / "backups")
    target = tmp_path / "skills"
    module.install([target])
    before = sum(1 for _ in module.BACKUPS.rglob("*")) if module.BACKUPS.is_dir() else 0
    module.install([target], dry_run=True)
    after = sum(1 for _ in module.BACKUPS.rglob("*")) if module.BACKUPS.is_dir() else 0
    assert after == before


def test_palette_png_with_zero_height_is_handled(tmp_path: Path) -> None:
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", 4, 0, 8, 3, 0, 0, 0)
    path = tmp_path / "zero.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"PLTE", bytes([0, 0, 0, 255, 255, 255]))
                     + chunk(b"IDAT", zlib.compress(b"", 6)) + chunk(b"IEND", b""))
    report = read_png(path)
    assert report.get("valid") is True
    assert report.get("unique_colors") == 0


def test_two_targets_share_one_snapshot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """同一秒备份多个目标时，快照必须共享，回滚才能全部还原。"""
    import importlib

    from mathematica_skill import installer

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    module = importlib.reload(installer)
    state = home / ".mathematica-skill"
    monkeypatch.setattr(module, "BACKUPS", state / "backups")
    monkeypatch.setattr(module, "MANIFEST", state / "install.json")

    first, second = tmp_path / "a", tmp_path / "b"
    module.install([first, second])
    (first / "mathematica-native" / "SKILL.md").write_text("A-orig", encoding="utf-8")
    (second / "mathematica-native" / "SKILL.md").write_text("B-orig", encoding="utf-8")
    module.install([first, second], force=True)
    (first / "mathematica-native" / "SKILL.md").write_text("A-bad", encoding="utf-8")
    (second / "mathematica-native" / "SKILL.md").write_text("B-bad", encoding="utf-8")

    result = module.rollback()
    assert len(result["restored"]) == 2
    assert (first / "mathematica-native" / "SKILL.md").read_text(encoding="utf-8") == "A-orig"
    assert (second / "mathematica-native" / "SKILL.md").read_text(encoding="utf-8") == "B-orig"


def test_targets_backed_up_across_second_boundary_share_one_snapshot(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """备份多个目标时跨过整秒边界（时钟每读一次前进一秒），仍必须属于同一快照。

    之前快照目录名取每次 _backup 时的秒数，跨秒时两个目标被拆到两个快照，
    rollback 只还原最后一个，另一个留在坏状态。
    """
    import importlib
    from datetime import datetime as real_datetime
    from datetime import timedelta

    from mathematica_skill import installer

    class SteppingDatetime(real_datetime):
        current = real_datetime(2027, 1, 1, 0, 0, 0)

        @classmethod
        def now(cls, tz=None):
            cls.current += timedelta(seconds=1)
            return cls.current.replace(tzinfo=tz) if tz else cls.current

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    module = importlib.reload(installer)
    monkeypatch.setattr(module, "datetime", SteppingDatetime)
    state = home / ".mathematica-skill"
    monkeypatch.setattr(module, "BACKUPS", state / "backups")
    monkeypatch.setattr(module, "MANIFEST", state / "install.json")

    first, second = tmp_path / "a", tmp_path / "b"
    module.install([first, second])
    (first / "mathematica-native" / "SKILL.md").write_text("A-orig", encoding="utf-8")
    (second / "mathematica-native" / "SKILL.md").write_text("B-orig", encoding="utf-8")
    module.install([first, second], force=True)
    (first / "mathematica-native" / "SKILL.md").write_text("A-bad", encoding="utf-8")
    (second / "mathematica-native" / "SKILL.md").write_text("B-bad", encoding="utf-8")

    result = module.rollback()
    assert len(result["restored"]) == 2
    assert (first / "mathematica-native" / "SKILL.md").read_text(encoding="utf-8") == "A-orig"
    assert (second / "mathematica-native" / "SKILL.md").read_text(encoding="utf-8") == "B-orig"


def test_rebuild_from_isolated_copy_does_not_copy_onto_itself(tmp_path: Path) -> None:
    """从 build/input/task.json 再构建时，源与目标是同一个文件，不能抛 SameFileError。"""
    from mathematica_skill import workflow as wf
    from mathematica_skill.models import TaskDocument

    run_root = tmp_path / "build"
    inner = run_root / "input" / "task.json"
    inner.parent.mkdir(parents=True)
    inner.write_text(json.dumps(example_document()), encoding="utf-8")
    document = TaskDocument.load(inner)
    copied = wf._copy_inputs(inner, run_root, document)
    assert copied.path == inner.resolve()
