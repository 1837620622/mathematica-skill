"""适配器与错误传播（用假内核，不产生任何真实交付）。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from mathematica_skill.adapter_base import NativeRun, extract_json, run_process
from mathematica_skill.adapter_wolframscript import WolframscriptAdapter
from mathematica_skill.errors import FrontendUnavailable
from mathematica_skill.adapter_frontend import FrontendAdapter

# 这些测试执行 #!/bin/sh 假脚本；Windows 不能直接执行它，所以只在 Windows 上跳过，并写明原因。
POSIX_STUB = pytest.mark.skipif(os.name == "nt", reason="executes a POSIX shell stub; Windows cannot run it")


def test_extract_json_from_noisy_stdout() -> None:
    payload = extract_json('Mathematica says hello\n{"ok": true, "value": 1}\ntrailing')
    assert payload == {"ok": True, "value": 1}


def test_extract_json_ignores_braces_in_strings() -> None:
    payload = extract_json('noise {"ok": true, "text": "a } b"} noise')
    assert payload["text"] == "a } b"


def test_extract_json_returns_none_for_garbage() -> None:
    assert extract_json("no json here") is None


def test_run_process_reports_missing_executable() -> None:
    result = run_process(["definitely-not-a-real-binary-xyz"], timeout=5)
    assert result.ok is False
    assert result.error_code == "ENGINE_NOT_FOUND"


def test_run_process_times_out(tmp_path: Path) -> None:
    result = run_process(["sleep", "5"], timeout=0.4)
    assert result.status == "timeout"
    assert result.error_code == "TIMEOUT"


@POSIX_STUB
def test_adapter_propagates_native_failure(fake_wolframscript_failure: Path, tmp_path: Path) -> None:
    adapter = WolframscriptAdapter(fake_wolframscript_failure, default_timeout=10)
    run = adapter.evaluate_notebook(tmp_path / "x.nb", tmp_path / "r.json")
    assert run.ok is False
    assert run.error_code == "EVALUATION_FAILED"
    assert "stub failure" in run.message


@POSIX_STUB
def test_adapter_accepts_success_payload(fake_wolframscript: Path, tmp_path: Path) -> None:
    adapter = WolframscriptAdapter(fake_wolframscript, default_timeout=10)
    run = adapter.build_notebook(tmp_path / "t.json", tmp_path / "x.nb", tmp_path / "c.wl", tmp_path / "r.json")
    assert run.ok is True
    assert run.payload["version"] == "stub"


def test_frontend_adapter_refuses_when_unavailable(tmp_path: Path, fake_wolframscript: Path) -> None:
    adapter = WolframscriptAdapter(fake_wolframscript)
    frontend = FrontendAdapter(adapter, available=False, detail="no desktop session")
    with pytest.raises(FrontendUnavailable):
        frontend.evaluate(tmp_path / "x.nb", tmp_path / "r.json")


def test_native_run_defaults_are_false() -> None:
    run = NativeRun()
    assert run.ok is False
    assert run.payload == {}


@POSIX_STUB
def test_adapter_prefers_result_file_over_stdout(tmp_path: Path) -> None:
    """用户代码打印噪音时，仍应以脚本写出的结果文件为准。"""
    result = tmp_path / "result.json"
    script = tmp_path / "wolframscript"
    script.write_text(
        "#!/bin/sh\n"
        "echo 'noise {\"ok\": false}'\n"
        f"printf '%s' '{{\"ok\": true, \"via\": \"file\"}}' > '{result}'\n"
        "exit 0\n"
    )
    script.chmod(0o755)
    adapter = WolframscriptAdapter(script, default_timeout=10)
    run = adapter.build_notebook(tmp_path / "t.json", tmp_path / "x.nb", tmp_path / "c.wl", result)
    assert run.ok is True
    assert run.payload["via"] == "file"


@POSIX_STUB
def test_adapter_ignores_stale_result_file(tmp_path: Path) -> None:
    """上一轮遗留的 result.json 不能被当成这一轮的成功证据。"""
    script = tmp_path / "wolframscript"
    script.write_text("""#!/bin/sh
echo '{"ok": true, "via": "stdout"}'
exit 0
""")
    script.chmod(0o755)
    result = tmp_path / "result.json"
    result.write_text('{"ok": true, "via": "stale"}', encoding="utf-8")
    adapter = WolframscriptAdapter(script, default_timeout=10)
    run = adapter.build_notebook(tmp_path / "t.json", tmp_path / "x.nb", tmp_path / "c.wl", result)
    assert run.payload["via"] == "stdout"


def test_command_uses_documented_flags(tmp_path: Path) -> None:
    """官方文档的调用形状：-charset UTF8 -file <script> <args>。"""
    fake = tmp_path / "wolframscript"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    adapter = WolframscriptAdapter(fake, default_timeout=30)
    command = adapter.command_for("VerifyResults.wls", ["a.json", "b.wl"], timeout=30)
    assert command[0] == str(fake)
    assert "-charset" in command and command[command.index("-charset") + 1] == "UTF8"
    assert "-timeout" in command
    assert "-file" in command
    assert "--" not in command
    assert command[-2:] == ["a.json", "b.wl"]


def test_command_includes_local_kernel_when_known(tmp_path: Path) -> None:
    fake = tmp_path / "wolframscript"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    kernel = tmp_path / "WolframKernel"
    kernel.write_text("#!/bin/sh\nexit 0\n")
    kernel.chmod(0o755)
    adapter = WolframscriptAdapter(fake, kernel_path=kernel)
    command = adapter.command_for("BuildNotebook.wls", [], timeout=10)
    assert "-local" in command
    assert command[command.index("-local") + 1] == str(kernel)


def test_command_falls_back_to_kernel_run(tmp_path: Path) -> None:
    kernel = tmp_path / "WolframKernel"
    kernel.write_text("#!/bin/sh\nexit 0\n")
    kernel.chmod(0o755)
    adapter = WolframscriptAdapter(kernel)
    command = adapter.command_for("BuildNotebook.wls", ["x"], timeout=10)
    assert command[1] == "-noprompt"
    assert command[2] == "-run"
    assert "Get[" in command[3]


def test_evaluate_notebook_passes_timeout(tmp_path: Path) -> None:
    fake = tmp_path / "wolframscript"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    adapter = WolframscriptAdapter(fake, default_timeout=30)
    command = adapter.command_for("EvaluateNotebook.wls", ["nb", "r.json", "evaluate", "240"], timeout=240)
    assert "-timeout" in command
    assert command[command.index("-timeout") + 1] == "240"


def test_launcher_timeout_is_more_generous_than_kernel_budget(tmp_path: Path) -> None:
    """脚本内部 TimeConstrained 是 N，外层 wolframscript -timeout 必须更大。"""
    fake = tmp_path / "wolframscript"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    adapter = WolframscriptAdapter(fake, default_timeout=30)
    command = adapter.command_for("EvaluateNotebook.wls", ["nb", "r", "evaluate", "240"],
                                  timeout=240, launcher_timeout=390)
    assert command[command.index("-timeout") + 1] == "390"
    assert "240" in command


def test_compute_code_passes_dpi_as_sixth_argument(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """ComputeCode.wls 分辨率从第 6 个参数读；缺省仍是 200，不改变原有行为。"""
    adapter = WolframscriptAdapter("wolframscript", default_timeout=30)
    captured: list[list[str]] = []

    def fake_run(script: str, args: list, **kwargs: object) -> NativeRun:
        captured.append([script, *[str(item) for item in args]])
        return NativeRun(ok=True, status="completed", payload={"ok": True})

    monkeypatch.setattr(adapter, "_run", fake_run)
    adapter.compute_code(tmp_path / "c.wl", tmp_path / "r.json", tmp_path / "f.png", tmp_path, timeout=30)
    adapter.compute_code(tmp_path / "c.wl", tmp_path / "r.json", tmp_path / "f.png", tmp_path, timeout=30, dpi=300)
    assert captured[0][0] == "ComputeCode.wls"
    assert captured[0][-2:] == ["30", "200"]
    assert captured[1][-2:] == ["30", "300"]
