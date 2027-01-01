"""安装、更新、回滚、卸载与 MCP 配置合并。

全部在临时 HOME 下运行，绝不碰真实用户配置。
"""

from __future__ import annotations

import json
from datetime import datetime as real_datetime
from pathlib import Path

import pytest

from mathematica_skill import SKILL_NAME
from mathematica_skill.errors import MskError
from mathematica_skill.installer import configure_mcp, install, rollback, uninstall, update


@pytest.fixture()
def fake_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    for module in ("mathematica_skill.installer",):
        import importlib

        importlib.reload(__import__(module, fromlist=["_"]))
    return home


def test_install_requires_explicit_target_when_no_host(fake_home: Path) -> None:
    with pytest.raises(MskError) as excinfo:
        install()
    assert "target" in str(excinfo.value)


def test_default_targets_include_agents_skills_when_host_exists(fake_home: Path) -> None:
    from mathematica_skill.installer import default_targets

    assert default_targets() == []
    (fake_home / ".agents").mkdir()
    assert default_targets() == [fake_home / ".agents" / "skills"]


def test_install_writes_marker_and_manifest(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    result = install([target])
    destination = target / SKILL_NAME
    assert result["ok"] is True
    assert (destination / "SKILL.md").is_file()
    assert (destination / ".mathematica-skill.json").is_file()
    assert (fake_home / ".mathematica-skill" / "install.json").is_file()


def test_dry_run_does_not_write(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    install([target], dry_run=True)
    assert not (target / SKILL_NAME).exists()


def test_install_refuses_foreign_directory(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    foreign = target / SKILL_NAME
    foreign.mkdir(parents=True)
    (foreign / "SKILL.md").write_text("someone else's skill")
    with pytest.raises(MskError) as excinfo:
        install([target])
    assert excinfo.value.code == "INSTALL_CONFLICT"
    assert "someone else's skill" in (foreign / "SKILL.md").read_text()


def test_force_overwrites_foreign_with_backup(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    foreign = target / SKILL_NAME
    foreign.mkdir(parents=True)
    (foreign / "SKILL.md").write_text("old")
    result = install([target], force=True)
    assert result["ok"] is True
    backups = list((fake_home / ".mathematica-skill" / "backups").rglob("SKILL.md"))
    assert backups


def test_update_without_previous_install_fails(fake_home: Path) -> None:
    with pytest.raises(MskError):
        update()


def test_uninstall_removes_only_marked_directory(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    other = target / "keep-me"
    other.mkdir(parents=True)
    (other / "SKILL.md").write_text("keep")
    install([target])
    result = uninstall()
    assert result["removed"]
    assert not (target / SKILL_NAME).exists()
    assert (other / "SKILL.md").is_file()


def test_uninstall_dry_run_keeps_files(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    install([target])
    uninstall(dry_run=True)
    assert (target / SKILL_NAME).is_dir()


def test_rollback_restores_backup(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    install([target])
    (target / SKILL_NAME / "SKILL.md").write_text("modified")
    install([target])  # 第二次安装会先备份当前内容
    result = rollback()
    assert result["restored"]


def test_mcp_config_merges_into_existing_json(fake_home: Path, tmp_path: Path) -> None:
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}, "keep": 1}))
    result = configure_mcp("claude", config_path=config)
    data = json.loads(config.read_text())
    assert result["changed"] is True
    assert data["keep"] == 1
    assert data["mcpServers"]["other"]["command"] == "x"
    assert "mathematica-skill" in data["mcpServers"]


def test_mcp_config_refuses_silent_overwrite(fake_home: Path, tmp_path: Path) -> None:
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"mcpServers": {"mathematica-skill": {"command": "old"}}}))
    result = configure_mcp("claude", config_path=config)
    assert result["changed"] is False
    assert json.loads(config.read_text())["mcpServers"]["mathematica-skill"]["command"] == "old"


def test_mcp_config_rejects_broken_json(fake_home: Path, tmp_path: Path) -> None:
    config = tmp_path / "config.json"
    config.write_text("{not json")
    with pytest.raises(MskError) as excinfo:
        configure_mcp("claude", config_path=config)
    assert excinfo.value.code == "INSTALL_CONFLICT"


def test_codex_toml_section_is_appended(fake_home: Path, tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text('model = "x"\n')
    configure_mcp("codex", config_path=config)
    text = config.read_text()
    assert "[mcp_servers.mathematica-skill]" in text
    assert 'model = "x"' in text


def test_opencode_uses_local_type(fake_home: Path, tmp_path: Path) -> None:
    config = tmp_path / "opencode.json"
    config.write_text("{}")
    configure_mcp("opencode", config_path=config)
    data = json.loads(config.read_text())
    entry = data["mcp"]["mathematica-skill"]
    assert entry["type"] == "local"
    assert entry["enabled"] is True
    assert isinstance(entry["command"], list)


def test_mcp_entry_carries_pythonpath_for_source_installs(fake_home: Path, tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """npx/源码安装时包目录不在 site-packages 里，GUI 宿主启动时必须靠配置里的 PYTHONPATH 找到它。"""
    from mathematica_skill import installer

    root = tmp_path / "mathematica-skill"
    monkeypatch.setattr(installer, "_package_root", lambda: root)
    entry = installer._mcp_entry()
    assert entry["env"]["PYTHONPATH"] == str(root)
    assert entry["env"]["PYTHONUTF8"] == "1"


def test_mcp_entry_skips_pythonpath_for_pip_installs(fake_home: Path, tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    from mathematica_skill import installer

    monkeypatch.setattr(installer, "_package_root", lambda: tmp_path / "lib" / "python3.12" / "site-packages")
    entry = installer._mcp_entry()
    assert "PYTHONPATH" not in entry["env"]
    assert entry["env"]["PYTHONUTF8"] == "1"


def test_opencode_entry_uses_environment_key(fake_home: Path, tmp_path: Path,
                                             monkeypatch: pytest.MonkeyPatch) -> None:
    from mathematica_skill import installer

    monkeypatch.setattr(installer, "_package_root", lambda: tmp_path / "mathematica-skill")
    entry = installer._mcp_entry(opencode=True)
    assert "env" not in entry
    assert entry["environment"]["PYTHONPATH"] == str(tmp_path / "mathematica-skill")


def test_codex_toml_env_survives_forced_reinstall(fake_home: Path, tmp_path: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """--force 重写 TOML 段时，Windows 路径里的反斜杠不能被正则替换吃掉（曾经会写成 C:\\Users 这种坏值）。"""
    from mathematica_skill import installer

    root = r"C:\Users\me\mathematica-skill"
    monkeypatch.setattr(installer, "_package_root", lambda: Path(root))
    config = tmp_path / "config.toml"
    config.write_text('model = "x"\n', encoding="utf-8")
    configure_mcp("codex", config_path=config)
    configure_mcp("codex", config_path=config, force=True)
    text = config.read_text(encoding="utf-8")
    assert text.count("[mcp_servers.mathematica-skill]") == 1
    assert 'model = "x"' in text
    assert json.dumps(root) in text


def test_rollback_restores_only_its_own_target(fake_home: Path, tmp_path: Path) -> None:
    """两个目标分别备份、分别回滚，不能互相串档。"""
    first = tmp_path / "a"
    second = tmp_path / "b"
    install([first])
    install([second])
    (first / SKILL_NAME / "SKILL.md").write_text("A-modified", encoding="utf-8")
    install([first])                    # 备份 A 的修改版
    (first / SKILL_NAME / "SKILL.md").write_text("A-broken", encoding="utf-8")
    (second / SKILL_NAME / "SKILL.md").write_text("B-untouched", encoding="utf-8")
    rollback()
    assert (first / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "A-modified"
    assert (second / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "B-untouched"


def test_update_without_force_keeps_foreign_directory(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    install([target])
    # 模拟目标被别的技能接管：去掉标记
    (target / SKILL_NAME / ".mathematica-skill.json").unlink()
    with pytest.raises(MskError):
        update()
    assert (target / SKILL_NAME).is_dir()


def test_update_with_force_replaces_foreign_directory(fake_home: Path, tmp_path: Path) -> None:
    target = tmp_path / "skills"
    install([target])
    (target / SKILL_NAME / ".mathematica-skill.json").unlink()
    (target / SKILL_NAME / "SKILL.md").write_text("foreign", encoding="utf-8")
    result = update(force=True)
    assert result["ok"] is True
    assert "mathematica-native" in (target / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8")


def test_claude_desktop_uses_app_support_on_macos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib

    from mathematica_skill import installer

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setattr(installer.platform, "system", lambda: "Darwin")
    module = importlib.reload(installer)
    monkeypatch.setattr(module, "BACKUPS", home / ".mathematica-skill" / "backups")
    monkeypatch.setattr(module, "MANIFEST", home / ".mathematica-skill" / "install.json")
    expected = home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    assert module.claude_desktop_config() == expected
    result = module.configure_mcp("claude-desktop")
    assert result["path"] == str(expected)
    data = json.loads(expected.read_text(encoding="utf-8"))
    assert "mathematica-skill" in data["mcpServers"]


def test_claude_desktop_uses_appdata_on_windows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib

    from mathematica_skill import installer

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setattr(installer.platform, "system", lambda: "Windows")
    module = importlib.reload(installer)
    monkeypatch.setattr(module, "BACKUPS", tmp_path / "state" / "backups")
    monkeypatch.setattr(module, "MANIFEST", tmp_path / "state" / "install.json")
    expected = tmp_path / "roaming" / "Claude" / "claude_desktop_config.json"
    assert module.claude_desktop_config() == expected


# --- 事务、回滚顺序与旧快照兼容（0.1.3） -----------------------------------------


def _module():
    from mathematica_skill import installer

    return installer


def _freeze(monkeypatch: pytest.MonkeyPatch, module, start=None):
    clock = [start or real_datetime(2027, 1, 1, 15, 0, 0)]

    class Frozen(real_datetime):
        @classmethod
        def now(cls, tz=None):
            return clock[0].replace(tzinfo=tz) if tz else clock[0]

    monkeypatch.setattr(module, "datetime", Frozen)
    return clock


def _prepare_existing(home: Path, module) -> tuple[Path, Path]:
    """先装好 skill 与 MCP 配置，再改成旧内容，模拟老用户升级时会被覆盖的状态。"""
    target = home / ".claude" / "skills"
    target.mkdir(parents=True)
    module.install([target])                      # 初次安装没有覆盖任何东西，不产生快照
    (target / SKILL_NAME / "SKILL.md").write_text("OLD-SKILL", encoding="utf-8")
    config = home / ".claude.json"
    config.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}, "keep": 1}), encoding="utf-8")
    return target, config


def _snapshots(module) -> list[str]:
    if not module.BACKUPS.is_dir():
        return []
    return sorted(p.name for p in module.BACKUPS.iterdir() if p.is_dir() and not p.name.startswith("."))


def test_same_second_transactions_roll_back_in_real_order(fake_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """同一秒内先 install 再 configure_mcp：序号决定先后，回滚一次退一步，全部还原。"""
    module = _module()
    _freeze(monkeypatch, module)
    target, config = _prepare_existing(fake_home, module)

    module.install([target], force=True)
    module.configure_mcp("claude", config_path=config)
    names = _snapshots(module)
    assert len(names) == 2
    assert names[0].startswith("000001-20270101-150000-") and names[0].endswith("-skill")
    assert names[1].startswith("000002-20270101-150000-") and names[1].endswith("-mcp")

    first = module.rollback()                     # 最近的事务是 configure_mcp
    assert first["restored"] == [str(config)]
    assert first["backup_removed"] is True
    assert "mathematica-skill" not in json.loads(config.read_text(encoding="utf-8"))["mcpServers"]
    assert (target / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") != "OLD-SKILL"
    assert _snapshots(module) == [names[0]]

    second = module.rollback()                    # 再退一步才是 install
    assert second["restored"] == [str(target / SKILL_NAME)]
    assert (target / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "OLD-SKILL"
    assert _snapshots(module) == []
    with pytest.raises(MskError):
        module.rollback()


def test_same_second_same_label_uses_sequence_not_name(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                        tmp_path: Path) -> None:
    """同一秒两次 install（同标签）：序号 1、2 仍能分出先后，回滚先还原后一次。"""
    module = _module()
    _freeze(monkeypatch, module)
    target = tmp_path / "skills"
    module.install([target])                      # 初次安装
    skill = target / SKILL_NAME / "SKILL.md"
    skill.write_text("v1", encoding="utf-8")
    module.install([target], force=True)          # 备份 v1 -> 000001
    skill.write_text("v2", encoding="utf-8")
    module.install([target], force=True)          # 备份 v2 -> 000002
    names = _snapshots(module)
    assert [name.split("-")[0] for name in names] == ["000001", "000002"]

    assert module.rollback()["restored"] == [str(target / SKILL_NAME)]
    assert skill.read_text(encoding="utf-8") == "v2"
    assert module.rollback()["restored"] == [str(target / SKILL_NAME)]
    assert skill.read_text(encoding="utf-8") == "v1"


def test_cli_install_with_mcp_is_one_transaction(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                 capsys: pytest.CaptureFixture[str]) -> None:
    """`install --mcp-client` 是一条命令一个事务：回滚一次同时还原 skill 与 MCP 配置。"""
    from mathematica_skill import cli

    module = _module()
    _freeze(monkeypatch, module)
    target, config = _prepare_existing(fake_home, module)

    code = cli.main(["install", "--target", str(target), "--mcp-client", "claude",
                     "--config", str(config), "--force"])
    capsys.readouterr()
    assert code == 0
    names = _snapshots(module)
    assert len(names) == 1 and names[0].startswith("000001-")
    meta = json.loads((module.BACKUPS / names[0] / "meta.json").read_text(encoding="utf-8"))
    assert {item["path"] for item in meta["targets"]} == {str(target / SKILL_NAME), str(config)}

    result = module.rollback()
    assert set(result["restored"]) == {str(target / SKILL_NAME), str(config)}
    assert (target / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "OLD-SKILL"
    assert json.loads(config.read_text(encoding="utf-8")) == {"mcpServers": {"other": {"command": "x"}}, "keep": 1}
    manifest = json.loads(module.MANIFEST.read_text(encoding="utf-8"))
    assert "mcp" not in manifest or not manifest["mcp"]
    assert _snapshots(module) == []


def test_cli_install_transaction_spans_second_boundary(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                       capsys: pytest.CaptureFixture[str]) -> None:
    """一条命令跨过整秒边界（时钟每次读取前进一秒）仍是一个事务、一份快照。"""
    from mathematica_skill import cli

    module = _module()
    target, config = _prepare_existing(fake_home, module)

    class Stepping(real_datetime):
        current = real_datetime(2027, 1, 1, 15, 0, 0)

        @classmethod
        def now(cls, tz=None):
            cls.current += __import__("datetime").timedelta(seconds=1)
            return cls.current.replace(tzinfo=tz) if tz else cls.current

    monkeypatch.setattr(module, "datetime", Stepping)
    code = cli.main(["install", "--target", str(target), "--mcp-client", "claude",
                     "--config", str(config), "--force"])
    capsys.readouterr()
    assert code == 0
    names = _snapshots(module)
    assert len(names) == 1
    result = module.rollback()
    assert set(result["restored"]) == {str(target / SKILL_NAME), str(config)}
    assert (target / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "OLD-SKILL"


def test_legacy_snapshot_restored_after_new_snapshots(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                      tmp_path: Path) -> None:
    """0.1.2 之前的无序号快照仍可回滚，但排在所有带序号的新快照之前。"""
    from mathematica_skill.installer import encode_target

    module = _module()
    _freeze(monkeypatch, module)
    target = tmp_path / "skills"
    module.install([target])                      # 登记到 manifest
    destination = target / SKILL_NAME

    # 手工造一份旧格式备份：backups/<时间>-<标签>/<encoded>/ + .targets sidecar
    encoded = encode_target(destination)
    legacy = module.BACKUPS / "20260101-000000-skill" / encoded
    legacy.mkdir(parents=True)
    (legacy / "SKILL.md").write_text("LEGACY-OLD", encoding="utf-8")
    sidecar = module.BACKUPS / ".targets" / f"{encoded}.txt"
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(str(destination), encoding="utf-8")
    (destination / "SKILL.md").write_text("CURRENT-OLD", encoding="utf-8")

    module.install([target], force=True)          # 新事务：备份 CURRENT-OLD -> 000001-...-skill
    assert len(_snapshots(module)) == 2

    first = module.rollback()                     # 先撤销新事务，旧快照不受影响
    assert first["restored"] == [str(destination)]
    assert (destination / "SKILL.md").read_text(encoding="utf-8") == "CURRENT-OLD"
    assert _snapshots(module) == ["20260101-000000-skill"]

    second = module.rollback()                    # 再回滚旧版留下的备份
    assert second["restored"] == [str(destination)]
    assert (destination / "SKILL.md").read_text(encoding="utf-8") == "LEGACY-OLD"
    assert _snapshots(module) == []


def test_legacy_snapshots_still_ordered_by_timestamp(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                     tmp_path: Path) -> None:
    """只有旧格式快照时仍按目录名里的时间戳排序（含同秒 -1 后缀）。"""
    from mathematica_skill.installer import encode_target

    module = _module()
    target = tmp_path / "skills"
    module.install([target])
    destination = target / SKILL_NAME
    encoded = encode_target(destination)
    for stamp, content in (("20260101-000000-skill", "OLD-A"), ("20260101-000001-skill", "OLD-B")):
        encoded_dir = module.BACKUPS / stamp / encoded
        encoded_dir.mkdir(parents=True)
        (encoded_dir / "SKILL.md").write_text(content, encoding="utf-8")
    sidecar = module.BACKUPS / ".targets" / f"{encoded}.txt"
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(str(destination), encoding="utf-8")

    assert module.rollback()["backup"].endswith("20260101-000001-skill")
    assert (destination / "SKILL.md").read_text(encoding="utf-8") == "OLD-B"
    assert module.rollback()["backup"].endswith("20260101-000000-skill")
    assert (destination / "SKILL.md").read_text(encoding="utf-8") == "OLD-A"


def test_corrupt_sequence_file_falls_back_to_directory_scan(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                            tmp_path: Path) -> None:
    """journal（.sequence.json）损坏时从目录名恢复序号，并把它修回有效内容。"""
    module = _module()
    _freeze(monkeypatch, module)
    target = tmp_path / "skills"
    module.install([target])
    (target / SKILL_NAME / "SKILL.md").write_text("v1", encoding="utf-8")
    module.install([target], force=True)          # 000001
    sequence_file = module.BACKUPS / ".sequence.json"
    sequence_file.write_text("{broken", encoding="utf-8")
    (module.BACKUPS / ".msk-leftover.json").write_text("junk", encoding="utf-8")  # 中断写入的残留临时文件

    (target / SKILL_NAME / "SKILL.md").write_text("v2", encoding="utf-8")
    module.install([target], force=True)          # 应接着编号 000002
    names = _snapshots(module)
    assert [name.split("-")[0] for name in names] == ["000001", "000002"]
    assert json.loads(sequence_file.read_text(encoding="utf-8")) == {"version": 1, "next": 3}


def test_future_sequence_value_is_respected(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                            tmp_path: Path) -> None:
    """journal 记录的序号比现有目录大时以 journal 为准，不回退编号。"""
    module = _module()
    module.BACKUPS.mkdir(parents=True, exist_ok=True)
    (module.BACKUPS / ".sequence.json").write_text(json.dumps({"version": 1, "next": 41}), encoding="utf-8")
    target = tmp_path / "skills"
    module.install([target])
    (target / SKILL_NAME / "SKILL.md").write_text("v1", encoding="utf-8")
    module.install([target], force=True)
    assert _snapshots(module)[0].startswith("000041-")


def test_incomplete_snapshot_without_meta_refuses_rollback(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                           tmp_path: Path) -> None:
    """带序号的新快照缺 meta.json（事务中断）时拒绝回滚，不动宿主文件，也不删快照。"""
    from mathematica_skill.installer import encode_target

    module = _module()
    target = tmp_path / "skills"
    module.install([target])
    destination = target / SKILL_NAME
    (destination / "SKILL.md").write_text("BROKEN-BY-USER", encoding="utf-8")
    broken = module.BACKUPS / "000001-20270101-150000-skill"
    encoded = encode_target(destination)
    (broken / encoded).mkdir(parents=True)
    (broken / encoded / "SKILL.md").write_text("partial", encoding="utf-8")

    with pytest.raises(MskError) as excinfo:
        module.rollback()
    assert "incomplete" in str(excinfo.value).lower()
    assert (destination / "SKILL.md").read_text(encoding="utf-8") == "BROKEN-BY-USER"
    assert broken.is_dir()


def test_snapshot_with_partial_entry_or_bad_meta_refuses_rollback(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                                 tmp_path: Path) -> None:
    """校验失败时先不还原任何目标：缺 payload、残留 .partial、meta 损坏都拒绝。"""
    from mathematica_skill.installer import encode_target

    module = _module()
    _freeze(monkeypatch, module)
    first, second = tmp_path / "a", tmp_path / "b"
    module.install([first, second])
    (first / SKILL_NAME / "SKILL.md").write_text("A-OLD", encoding="utf-8")
    (second / SKILL_NAME / "SKILL.md").write_text("B-OLD", encoding="utf-8")
    module.install([first, second], force=True)
    (first / SKILL_NAME / "SKILL.md").write_text("A-NEW", encoding="utf-8")
    (second / SKILL_NAME / "SKILL.md").write_text("B-NEW", encoding="utf-8")
    snapshot = module.BACKUPS / _snapshots(module)[0]

    # 1) 残留 .partial 项（说明事务没写完）-> 拒绝，且一个目标都没还原
    partial = snapshot / ".partial-leftover"
    partial.mkdir()
    with pytest.raises(MskError):
        module.rollback()
    assert (first / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "A-NEW"
    assert (second / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "B-NEW"
    partial.rmdir()

    # 2) 缺一个目标的 payload -> 拒绝，且另一个也不还原
    lost = snapshot / encode_target(second / SKILL_NAME)
    import shutil

    shutil.rmtree(lost)
    with pytest.raises(MskError):
        module.rollback()
    assert (first / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "A-NEW"
    assert snapshot.is_dir()

    # 3) meta 损坏 -> 拒绝
    (snapshot / "meta.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(MskError):
        module.rollback()
    assert (first / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "A-NEW"


def test_backup_failure_cleans_partial_and_leaves_no_snapshot(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                              tmp_path: Path) -> None:
    """备份中途失败：清理 .partial 临时目录；没有完成任何备份就不留空快照。"""
    import shutil as shutil_module

    module = _module()
    target = tmp_path / "skills"
    module.install([target])
    (target / SKILL_NAME / "SKILL.md").write_text("KEEP", encoding="utf-8")
    real_copytree = shutil_module.copytree

    def failing_copytree(src, dst, *args, **kwargs):
        if "backups" in str(dst):
            raise OSError("disk full")
        return real_copytree(src, dst, *args, **kwargs)

    monkeypatch.setattr(module.shutil, "copytree", failing_copytree)
    with pytest.raises(OSError):
        module.install([target], force=True)
    monkeypatch.setattr(module.shutil, "copytree", real_copytree)

    assert (target / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "KEEP"
    assert _snapshots(module) == []
    with pytest.raises(MskError):
        module.rollback()


def test_failed_second_target_backup_still_allows_rollback_of_first(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                                     tmp_path: Path) -> None:
    """第二个目标备份失败时，第一个已被覆盖的目标仍能通过 rollback 还原。"""
    import shutil as shutil_module

    module = _module()
    first, second = tmp_path / "a", tmp_path / "b"
    module.install([first, second])
    (first / SKILL_NAME / "SKILL.md").write_text("A-OLD", encoding="utf-8")
    (second / SKILL_NAME / "SKILL.md").write_text("B-OLD", encoding="utf-8")
    real_copytree = shutil_module.copytree
    encoded_b = module.encode_target(second / SKILL_NAME)

    def failing_copytree(src, dst, *args, **kwargs):
        if "backups" in str(dst) and encoded_b in str(dst):
            raise OSError("disk full on second target")
        return real_copytree(src, dst, *args, **kwargs)

    monkeypatch.setattr(module.shutil, "copytree", failing_copytree)
    with pytest.raises(OSError):
        module.install([first, second], force=True)
    monkeypatch.setattr(module.shutil, "copytree", real_copytree)

    result = module.rollback()
    assert result["restored"] == [str(first / SKILL_NAME)]
    assert (first / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "A-OLD"
    # 第二个目标没被覆盖过（备份失败时还没动它）
    assert (second / SKILL_NAME / "SKILL.md").read_text(encoding="utf-8") == "B-OLD"


def test_uninstall_is_backed_up_and_rollback_restores_it(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                         tmp_path: Path) -> None:
    """uninstall 删除前先备份：rollback 能把目录和 manifest 一起还原。"""
    module = _module()
    _freeze(monkeypatch, module)
    target = tmp_path / "skills"
    module.install([target])
    destination = target / SKILL_NAME
    (destination / "SKILL.md").write_text("INSTALLED", encoding="utf-8")

    result = module.uninstall()
    assert result["removed"] == [str(destination)]
    assert not destination.exists()
    assert _snapshots(module)[0].endswith("-uninstall")

    restored = module.rollback()
    assert restored["restored"] == [str(destination)]
    assert (destination / "SKILL.md").read_text(encoding="utf-8") == "INSTALLED"
    assert (destination / ".mathematica-skill.json").is_file()
    manifest = json.loads(module.MANIFEST.read_text(encoding="utf-8"))
    assert [item["path"] for item in manifest["targets"]] == [str(destination)]
    assert _snapshots(module) == []


def test_rollback_preserves_original_config_bytes_including_crlf(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                                 tmp_path: Path) -> None:
    """MCP 配置原件带 CRLF 时，回滚按字节还原（copy2，不经过重新序列化）。"""
    module = _module()
    config = tmp_path / "config.toml"
    original = b'model = "x"\r\n\r\n[mcp_servers.other]\r\ncommand = "y"\r\n'
    config.write_bytes(original)
    module.configure_mcp("codex", config_path=config)
    assert config.read_bytes() != original
    module.rollback()
    assert config.read_bytes() == original


def test_windows_style_target_encodes_to_single_safe_directory(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                               tmp_path: Path) -> None:
    """Windows 路径（盘符、反斜杠）编码后是单层安全目录名，sidecar 原样保存路径。"""
    from mathematica_skill.installer import decode_target, encode_target

    path = Path(r"C:\Users\me\.claude\skills\mathematica-native")
    encoded = encode_target(path)
    assert "/" not in encoded and "\\" not in encoded and ":" not in encoded
    assert encode_target(path) == encoded
    sidecar = _module().BACKUPS / ".targets" / f"{encoded}.txt"
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_bytes(b"C:\\Users\\me\\.claude\\skills\\mathematica-native\r\n")
    assert decode_target(encoded) == r"C:\Users\me\.claude\skills\mathematica-native"


def test_concurrent_transactions_get_unique_sequences(fake_home: Path, monkeypatch: pytest.MonkeyPatch,
                                                      tmp_path: Path) -> None:
    """并发分配快照（线程各自开事务、各备各的目标）：占位冲突就顺延，序号唯一且不回退。

    只比事务与备份本身（不并发写共享的 manifest），Windows 上也不会因 os.replace 撞车而随机失败。
    """
    from concurrent.futures import ThreadPoolExecutor

    module = _module()
    targets = []
    for index in range(6):
        skill = tmp_path / f"t{index}" / "skills" / SKILL_NAME
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(f"old-{index}", encoding="utf-8")
        targets.append(skill)

    def worker(index: int):
        with module.transaction("skill"):
            module._backup(targets[index], "skill")
        (targets[index] / "SKILL.md").write_text(f"new-{index}", encoding="utf-8")

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(worker, range(6)))
    names = _snapshots(module)
    assert len(names) == 6
    assert len({name.split("-")[0] for name in names}) == 6
    assert sorted(int(name.split("-")[0]) for name in names) == [1, 2, 3, 4, 5, 6]

    # 回滚只还原序号最大的那个快照里的目标，且能读出它的 meta
    latest = max(_snapshot_paths(module), key=module._snapshot_sort_key)
    meta = json.loads((latest / "meta.json").read_text(encoding="utf-8"))
    expected = meta["targets"][0]["path"]
    result = module.rollback()
    assert result["restored"] == [expected]
    index = int(Path(expected).parents[1].name[1:])
    assert (targets[index] / "SKILL.md").read_text(encoding="utf-8") == f"old-{index}"
    assert len(_snapshots(module)) == 5

    # 下一个序号接着 7，不复用
    _, seq = module._allocate_snapshot("skill")
    assert seq == 7


def test_leftover_claim_directory_forces_next_sequence(fake_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """backups/.claims/<序号> 已存在（上一次进程留的）时顺延序号，不覆盖它；隐藏目录不参与回滚排序。"""
    module = _module()
    module.BACKUPS.mkdir(parents=True, exist_ok=True)
    leftover = module.BACKUPS / ".claims" / "000001"
    leftover.mkdir(parents=True)
    root, seq = module._allocate_snapshot("skill")
    assert seq == 2 and root.name.startswith("000002-")
    assert leftover.is_dir()
    assert _snapshots(module) == [root.name]


def _snapshot_paths(module) -> list[Path]:
    if not module.BACKUPS.is_dir():
        return []
    return [p for p in module.BACKUPS.iterdir() if p.is_dir() and not p.name.startswith(".")]
