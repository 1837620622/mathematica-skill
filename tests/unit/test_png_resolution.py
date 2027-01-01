"""PNG pHYs 分辨率：read_png 读回 dpi，validate_png / validate_artifacts 按任务 dpi 校验。"""

from __future__ import annotations

from pathlib import Path
import struct
import zlib

from mathematica_skill.plotqa import read_png, resolution_error, validate_png
from mathematica_skill.validation import ValidationReport, validate_artifacts


def _png(path: Path, *, phys: tuple[int, int, int] | None = None) -> Path:
    """写一张 400x300 的可读 PNG；phys 给定时写入 pHYs（x ppm, y ppm, unit）。"""
    width, height = 400, 300
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            dark = 0 if (x // 8 + y // 8) % 2 else 255
            rows.extend((dark, dark, dark))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    body = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
    if phys is not None:
        body += chunk(b"pHYs", struct.pack(">IIB", *phys))
    body += chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b"")
    path.write_bytes(body)
    return path


def test_reads_phys_dpi_within_rounding(tmp_path: Path) -> None:
    path = _png(tmp_path / "300.png", phys=(11811, 11811, 1))
    report = read_png(path)
    assert report["valid"] is True
    assert report["pixels_per_meter"] == [11811, 11811]
    assert abs(float(report["dpi"]) - 300) < 0.05
    assert resolution_error(report, 300) is None


def test_missing_phys_is_reported_as_none(tmp_path: Path) -> None:
    report = read_png(_png(tmp_path / "none.png"))
    assert report["pixels_per_meter"] is None
    assert report["dpi"] is None
    assert "no pHYs" in str(resolution_error(report, 300))


def test_mismatched_dpi_is_rejected(tmp_path: Path) -> None:
    path = _png(tmp_path / "96.png", phys=(3780, 3780, 1))
    result = validate_png(path, expected_dpi=300)
    assert result["ok"] is False
    assert any("dpi" in message for message in result["errors"])
    assert abs(float(result["dpi"]) - 96) < 0.05


def test_unitless_or_anisotropic_phys_is_not_a_dpi(tmp_path: Path) -> None:
    unitless = read_png(_png(tmp_path / "unit0.png", phys=(7874, 7874, 0)))
    assert unitless["pixels_per_meter"] == [7874, 7874]
    assert unitless["dpi"] is None
    anisotropic = read_png(_png(tmp_path / "xy.png", phys=(7874, 3937, 1)))
    assert anisotropic["dpi"] is None
    assert validate_png(tmp_path / "xy.png", expected_dpi=200)["ok"] is False


def test_exact_integer_dpis_round_trip(tmp_path: Path) -> None:
    for dpi in (72, 96, 150, 200, 300, 600, 1200):
        ppm = round(dpi / 0.0254)
        report = read_png(_png(tmp_path / f"{dpi}.png", phys=(ppm, ppm, 1)))
        assert resolution_error(report, dpi) is None, dpi


def test_validate_artifacts_checks_task_dpi(tmp_path: Path) -> None:
    _png(tmp_path / "ok.png", phys=(11811, 11811, 1))
    _png(tmp_path / "old.png", phys=(7874, 7874, 1))
    _png(tmp_path / "none.png")
    specs = [
        {"id": "ok", "filename": "ok.png", "kind": "figure", "width": 400, "height": 300, "dpi": 300},
        {"id": "old", "filename": "old.png", "kind": "figure", "width": 400, "height": 300, "dpi": 300},
        {"id": "none", "filename": "none.png", "kind": "figure", "width": 400, "height": 300, "dpi": 300},
    ]
    report = ValidationReport()
    validate_artifacts(tmp_path, specs, report=report)
    failed = {finding.path for finding in report.errors()}
    assert failed == {"old.png", "none.png"}
    assert all(finding.code == "PNG_INVALID" for finding in report.errors())
    assert any("dpi" in finding.message for finding in report.errors())
    assert report.artifacts[0]["ok"] is True
    assert abs(float(report.artifacts[0]["dpi"]) - 300) < 0.05


def test_validate_artifacts_without_expected_dpi_keeps_old_behaviour(tmp_path: Path) -> None:
    _png(tmp_path / "none.png")
    report = ValidationReport()
    validate_artifacts(tmp_path, [{"id": "n", "filename": "none.png", "kind": "figure",
                                   "width": 400, "height": 300}], report=report)
    assert report.ok
