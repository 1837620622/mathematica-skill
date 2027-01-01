"""安装、更新、回滚和卸载。

原则：只写自己拥有或有明确记录的文件；不覆盖用户已有的 Skill/MCP 配置；
所有写操作先备份，支持 --dry-run。

备份按「事务」组织：一次会改动宿主文件的用户操作（install / configure_mcp / uninstall）
里被覆盖的内容进入同一份快照；快照目录名带单调递增序号（000001-<时间>-<标签>），
回滚撤销最近一次事务的全部目标，成功后删除这份快照。v0.1.2 及之前产生的
<时间>-<标签> 旧快照仍可识别，排序时排在带序号的新快照之前。
"""

from __future__ import annotations

import contextvars
import hashlib
import json
import os
import platform
import re
import shutil
import sys
import uuid
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import SKILL_NAME, __version__
from .errors import MskError
from .jsonio import atomic_write_text, read_json, write_json
from .paths import skill_dir

MARKER = ".mathematica-skill.json"
STATE_HOME = Path.home() / ".mathematica-skill"
MANIFEST = STATE_HOME / "install.json"
BACKUPS = STATE_HOME / "backups"
META_FILE = "meta.json"
SEQUENCE_FILE = ".sequence.json"
# 新快照：000001-20270101-150000-skill；旧快照（<=0.1.2）：20270101-150000-skill[-N]。
_SEQ_DIR_RE = re.compile(r"^(?P<seq>\d{6,})-(?P<stamp>\d{8}-\d{6})-(?P<label>[A-Za-z0-9._-]+)$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_manifest() -> dict[str, Any]:
    if MANIFEST.is_file():
        try:
            data = read_json(MANIFEST)
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {"version": __version__, "installed_at": "", "targets": [], "mcp": []}


def encode_target(path: Path) -> str:
    """把绝对路径编码成单层目录名，回滚时才能精确还原到原目标。"""
    digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:10]
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", path.name)[:40] or "target"
    return f"{safe}-{digest}"


def decode_target(name: str) -> str:
    """从备份目录名还原目标路径：形如 <名称>-<hash>，原路径存在 sidecar 里。"""
    sidecar = BACKUPS / ".targets" / f"{name}.txt"
    if sidecar.is_file():
        return sidecar.read_text(encoding="utf-8").strip()
    return name


def _manifest_state() -> dict[str, Any]:
    """事务开始前的 manifest 快照，回滚时随之恢复，不只还原宿主文件。"""
    if not MANIFEST.is_file():
        return {"exists": False, "data": None}
    try:
        data = read_json(MANIFEST)
    except (OSError, ValueError):
        return {"exists": True, "data": None}
    return {"exists": True, "data": data if isinstance(data, dict) else None}


def _highest_snapshot_seq() -> int:
    """已经用过的最大序号：现有快照目录名和 .claims 里的占位目录都算（后者保证回滚删掉快照后序号也不复用）。"""
    if not BACKUPS.is_dir():
        return 0
    highest = 0
    for path in BACKUPS.iterdir():
        if path.name.startswith(".") or not path.is_dir():
            continue
        match = _SEQ_DIR_RE.match(path.name)
        if match:
            highest = max(highest, int(match.group("seq")))
    claims = BACKUPS / ".claims"
    if claims.is_dir():
        for path in claims.iterdir():
            if path.is_dir() and path.name.isdigit():
                highest = max(highest, int(path.name))
    return highest


def _read_sequence() -> int:
    path = BACKUPS / SEQUENCE_FILE
    if not path.is_file():
        return 0
    try:
        data = read_json(path)
    except (OSError, ValueError):
        return 0
    value = data.get("next") if isinstance(data, dict) else None
    return value if isinstance(value, int) and value > 0 else 0


def _write_sequence(next_value: int) -> None:
    """原子写入下一个序号（临时文件 + os.replace）；写失败不阻断安装，序号仍可从目录名恢复。"""
    with suppress(OSError):
        write_json(BACKUPS / SEQUENCE_FILE, {"version": 1, "next": int(next_value)})


def _allocate_snapshot(label: str) -> tuple[Path, int]:
    """分配下一个事务序号并占位。

    序号取 journal、快照目录名与 .claims 占位目录的最大值 + 1；先用 os.mkdir 原子占住
    backups/.claims/<序号>（并发时只有一个能成功，其余顺延），再建 <序号>-<时间>-<标签>。
    占位目录长期保留（每事务一个空目录），所以即使回滚删了快照、时钟怎么走，序号也不会撞。
    """
    BACKUPS.mkdir(parents=True, exist_ok=True)
    claims = BACKUPS / ".claims"
    claims.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    seq = max(_read_sequence(), _highest_snapshot_seq() + 1, 1)
    while True:
        try:
            os.mkdir(claims / f"{seq:06d}")
        except FileExistsError:
            seq += 1
            continue
        root = BACKUPS / f"{seq:06d}-{stamp}-{label}"
        try:
            os.mkdir(root)
        except FileExistsError:
            seq += 1
            continue
        _write_sequence(seq + 1)
        return root, seq


def _remove_empty_dir(path: Path) -> None:
    try:
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    except OSError:
        pass


class _Transaction:
    """一次会改动宿主文件的操作。

    快照目录在第一次真正备份时才分配（没覆盖任何东西就不产生快照）；
    最后写入 meta.json 记录事务的全部目标与事务前的 manifest，回滚据此验证和还原。
    """

    def __init__(self, label: str) -> None:
        self.label = label
        self.snapshot: Path | None = None
        self.seq = 0
        self.targets: list[dict[str, Any]] = []
        self.manifest_before = _manifest_state()

    def ensure_snapshot(self) -> Path:
        if self.snapshot is None:
            self.snapshot, self.seq = _allocate_snapshot(self.label or "backup")
        return self.snapshot

    def backed_up(self, encoded: str) -> Path | None:
        """同一事务里同一目标只保留第一份（事务开始前）的备份。"""
        if self.snapshot is None:
            return None
        if any(item["encoded"] == encoded for item in self.targets):
            return self.snapshot / encoded
        return None

    def close(self) -> None:
        if self.snapshot is None:
            return
        if not self.targets:
            _remove_empty_dir(self.snapshot)
            return
        meta = {
            "version": 1,
            "seq": self.seq,
            "label": self.label,
            "created_at": _now(),
            "targets": self.targets,
            "manifest_before": self.manifest_before,
        }
        write_json(self.snapshot / META_FILE, meta)


_ACTIVE_TX: contextvars.ContextVar[_Transaction | None] = contextvars.ContextVar(
    "mathematica_skill_installer_tx", default=None)


@contextmanager
def transaction(label: str = "") -> Iterator[_Transaction]:
    """把一次用户命令里的全部写入归入同一个事务；嵌套调用复用外层事务。"""
    current = _ACTIVE_TX.get()
    if current is not None:
        if not current.label and label:
            current.label = label
        yield current
        return
    tx = _Transaction(label)
    token = _ACTIVE_TX.set(tx)
    try:
        yield tx
    except BaseException:
        with suppress(OSError):
            tx.close()
        _ACTIVE_TX.reset(token)
        raise
    else:
        _ACTIVE_TX.reset(token)
        tx.close()


def _backup(destination: Path, label: str = "") -> Path | None:
    if not destination.exists():
        return None
    tx = _ACTIVE_TX.get()
    if tx is None:
        with transaction(label or "backup"):
            return _backup(destination, label)
    encoded = encode_target(destination)
    existing = tx.backed_up(encoded)
    if existing is not None:
        return existing
    snapshot = tx.ensure_snapshot()
    partial = snapshot / f".partial-{encoded}-{uuid.uuid4().hex[:8]}"
    target = snapshot / encoded
    kind = "dir" if destination.is_dir() else "file"
    try:
        # 先写到 .partial- 临时目录，完整拷贝并记录 sidecar 后再改名；
        # 中途被杀不会留下一个看起来像完整备份的编码目录。
        if kind == "dir":
            shutil.copytree(destination, partial)
        else:
            partial.mkdir(parents=True)
            shutil.copy2(destination, partial / destination.name)
        sidecar = BACKUPS / ".targets" / f"{encoded}.txt"
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(sidecar, str(destination))
        os.replace(partial, target)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    tx.targets.append({"encoded": encoded, "path": str(destination), "kind": kind})
    return target


def default_targets() -> list[Path]:
    """只在宿主已经存在的配置目录里安装，避免凭空创建一堆目录。"""
    home = Path.home()
    candidates = [
        home / ".claude" / "skills",
        home / ".agents" / "skills",            # Codex、Cursor 等 Agent Skills 宿主读取的通用位置
        home / ".config" / "opencode" / "skills",
        home / ".codex" / "skills",              # Codex 旧位置，旧安装仍可继续更新
        home / ".pi" / "skills",
        home / ".cursor" / "skills",
    ]
    return [path for path in candidates if path.parent.exists()]


def install(targets: list[Path] | None = None, *, force: bool = False, dry_run: bool = False) -> dict[str, Any]:
    source = skill_dir()
    if not (source / "SKILL.md").is_file():
        raise MskError("INSTALL_FAILED", f"Skill source not found: {source}")
    targets = [Path(item).expanduser().resolve() for item in (targets or default_targets())]
    if not targets:
        raise MskError("INSTALL_FAILED",
                       "No known agent skill directory was found; pass --target <dir> explicitly.")
    actions: list[dict[str, Any]] = []
    installed: list[dict[str, Any]] = []
    with transaction("skill"):
        for target in targets:
            destination = target / SKILL_NAME
            conflict = destination.exists() and not (destination / MARKER).is_file()
            if conflict and not force:
                raise MskError("INSTALL_CONFLICT",
                               f"Existing non-managed skill will not be overwritten: {destination}")
            if destination.exists() and not dry_run:
                backup = _backup(destination, "skill")
            else:
                backup = None
            action = {"action": "install", "target": str(destination), "backup": str(backup) if backup else ""}
            actions.append(action)
            if dry_run:
                continue
            target.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(source, destination)
            write_json(destination / MARKER, {
                "name": SKILL_NAME, "version": __version__, "installed_at": _now(),
                "source": str(source),
            })
            installed.append({"path": str(destination), "version": __version__,
                              "backup": str(backup) if backup else ""})
        if not dry_run:
            manifest = _read_manifest()
            manifest["targets"] = [item for item in manifest.get("targets", [])
                                   if isinstance(item, dict) and item.get("path") not in {x["path"] for x in installed}]
            manifest["targets"].extend(installed)
            manifest["version"] = __version__
            manifest["installed_at"] = _now()
            write_json(MANIFEST, manifest)
    planned = [str(item / SKILL_NAME) for item in targets]
    return {"ok": True, "dry_run": dry_run, "version": __version__, "actions": actions,
            "targets": [item["path"] for item in installed] if not dry_run else planned}


def update(*, force: bool = False, dry_run: bool = False) -> dict[str, Any]:
    manifest = _read_manifest()
    targets = [Path(item["path"]).parent for item in manifest.get("targets", [])
               if isinstance(item, dict) and item.get("path")]
    if not targets:
        raise MskError("INSTALL_FAILED", "No previous installation was recorded; run install first.")
    return install(targets, force=force, dry_run=dry_run)


def uninstall(*, dry_run: bool = False, targets: list[Path] | None = None) -> dict[str, Any]:
    manifest = _read_manifest()
    removed: list[str] = []
    wanted = {str(Path(item).expanduser().resolve() / SKILL_NAME) for item in targets} if targets else None
    with transaction("uninstall"):
        for entry in manifest.get("targets", []):
            if not isinstance(entry, dict):
                continue
            destination = Path(entry.get("path", ""))
            if wanted is not None and str(destination) not in wanted:
                continue
            if not destination.is_dir() or not (destination / MARKER).is_file():
                continue
            if not dry_run:
                # 删除前先备份，rollback 才能把 uninstall 退回去。
                _backup(destination, "uninstall")
                shutil.rmtree(destination)
            removed.append(str(destination))
        if not dry_run:
            manifest["targets"] = [item for item in manifest.get("targets", [])
                                   if str(Path(item.get("path", ""))) not in set(removed)]
            write_json(MANIFEST, manifest)
    return {"ok": True, "dry_run": dry_run, "removed": removed}


def _snapshot_sort_key(path: Path) -> tuple[int, int, str]:
    """带序号的新快照排在旧快照（<=0.1.2，按目录名的时间戳）之后；同类按序号/目录名排序。"""
    match = _SEQ_DIR_RE.match(path.name)
    if match:
        return (1, int(match.group("seq")), path.name)
    return (0, 0, path.name)


def _snapshot_dirs() -> list[Path]:
    if not BACKUPS.is_dir():
        return []
    return [path for path in BACKUPS.iterdir() if path.is_dir() and not path.name.startswith(".")]


def _plan_from_meta(snapshot: Path, meta_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    try:
        meta = read_json(meta_path)
    except (OSError, ValueError) as exc:
        raise MskError("INSTALL_FAILED", f"Backup snapshot metadata is unreadable: {meta_path}") from exc
    if not isinstance(meta, dict) or meta.get("version") != 1 or not isinstance(meta.get("targets"), list):
        raise MskError("INSTALL_FAILED", f"Backup snapshot metadata is malformed: {meta_path}")
    seq_match = _SEQ_DIR_RE.match(snapshot.name)
    if seq_match is None or meta.get("seq") != int(seq_match.group("seq")):
        raise MskError("INSTALL_FAILED", f"Backup snapshot does not match its metadata: {snapshot}")
    targets = meta["targets"]
    if not targets:
        raise MskError("INSTALL_FAILED", "the latest backup contains no restorable target")
    plan: list[dict[str, Any]] = []
    expected = {META_FILE}
    for item in targets:
        if not isinstance(item, dict):
            raise MskError("INSTALL_FAILED", f"Backup snapshot metadata is malformed: {meta_path}")
        encoded, path_text, kind = item.get("encoded"), item.get("path"), item.get("kind")
        if not (isinstance(encoded, str) and encoded and isinstance(path_text, str) and path_text
                and kind in {"dir", "file"}):
            raise MskError("INSTALL_FAILED", f"Backup snapshot metadata is malformed: {meta_path}")
        destination = Path(path_text)
        if not destination.name or encode_target(destination) != encoded:
            raise MskError("INSTALL_FAILED", f"Backup snapshot target does not match its path: {path_text}")
        encoded_dir = snapshot / encoded
        if kind == "dir":
            payload_ok = encoded_dir.is_dir()
            source = encoded_dir
        else:
            source = encoded_dir / destination.name
            payload_ok = source.is_file()
        if not payload_ok:
            raise MskError("INSTALL_FAILED", f"Backup snapshot is incomplete: missing payload for {destination}",
                           "The snapshot was kept; nothing was restored.")
        plan.append({"destination": destination, "source": source, "kind": kind})
        expected.add(encoded)
    entries = {path.name for path in snapshot.iterdir()}
    unexpected = sorted(entries - expected)
    if unexpected:
        raise MskError("INSTALL_FAILED",
                       f"Backup snapshot is incomplete or has unexpected entries: {snapshot} -> {unexpected[:3]}",
                       "The snapshot was kept; nothing was restored.")
    manifest_restore = None
    manifest_before = meta.get("manifest_before")
    if (isinstance(manifest_before, dict) and isinstance(manifest_before.get("exists"), bool)
            and (not manifest_before["exists"] or isinstance(manifest_before.get("data"), dict))):
        manifest_restore = manifest_before
    return plan, manifest_restore


def _plan_legacy(snapshot: Path) -> list[dict[str, Any]]:
    """旧版（<=0.1.2）快照：没有 meta.json，按 sidecar 还原目标路径，且目标必须在 manifest 里。"""
    manifest = _read_manifest()
    known = {
        str(Path(entry.get("path", "")))
        for key in ("targets", "mcp")
        for entry in manifest.get(key, [])
        if isinstance(entry, dict) and entry.get("path")
    }
    plan: list[dict[str, Any]] = []
    for encoded in sorted(snapshot.iterdir()):
        if not encoded.is_dir() or encoded.name.startswith("."):
            continue
        destination = Path(decode_target(encoded.name))
        if str(destination) not in known:
            continue
        nested = encoded / destination.name
        if nested.is_file():
            plan.append({"destination": destination, "source": nested, "kind": "file"})
        else:
            plan.append({"destination": destination, "source": encoded, "kind": "dir"})
    if not plan:
        raise MskError("INSTALL_FAILED", "the latest backup contains no restorable target")
    return plan


def _plan_restore(snapshot: Path) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """先验证再还原：验证阶段不碰任何宿主文件。"""
    meta_path = snapshot / META_FILE
    if meta_path.is_file():
        return _plan_from_meta(snapshot, meta_path)
    if _SEQ_DIR_RE.match(snapshot.name):
        raise MskError("INSTALL_FAILED",
                       f"Backup snapshot is incomplete (missing {META_FILE}): {snapshot}",
                       "It was left by an interrupted operation; restore or remove it manually.")
    return _plan_legacy(snapshot), None


def _restore_one(item: dict[str, Any]) -> None:
    destination: Path = item["destination"]
    source: Path = item["source"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.parent / f".{destination.name}.mathematica-rollback-{uuid.uuid4().hex[:8]}"
    try:
        if item["kind"] == "file":
            shutil.copy2(source, temporary)
            os.replace(temporary, destination)
        else:
            shutil.copytree(source, temporary)
            if destination.is_dir() and not destination.is_symlink():
                shutil.rmtree(destination)
            elif destination.exists() or destination.is_symlink():
                destination.unlink()
            os.replace(temporary, destination)
    except OSError as exc:
        if temporary.is_dir():
            shutil.rmtree(temporary, ignore_errors=True)
        elif temporary.exists():
            temporary.unlink(missing_ok=True)
        raise MskError("INSTALL_FAILED", f"Failed to restore {destination}: {exc}",
                       "The backup snapshot was kept; fix the problem and run rollback again.") from exc


def rollback() -> dict[str, Any]:
    """撤销最近一次事务。

    快照结构是 backups/<序号>-<时间>-<标签>/<encoded-target>/<files> 加 meta.json。
    先校验快照完整（meta、payload、没有残留临时项），再还原事务里的全部目标，
    最后恢复事务前的 manifest 并删除这份快照；再执行一次 rollback 就继续往前退。
    旧版（<=0.1.2）无 meta.json 的 <时间>-<标签> 快照按原规则识别，排在所有新快照之前。
    """
    snapshots = _snapshot_dirs()
    if not snapshots:
        raise MskError("INSTALL_FAILED", "No backup is available.")
    latest = max(snapshots, key=_snapshot_sort_key)
    plan, manifest_restore = _plan_restore(latest)
    restored: list[str] = []
    for item in plan:
        _restore_one(item)
        restored.append(str(item["destination"]))
    manifest_restored = False
    if manifest_restore is not None:
        if manifest_restore["exists"]:
            write_json(MANIFEST, manifest_restore["data"])
        else:
            with suppress(FileNotFoundError):
                MANIFEST.unlink()
        manifest_restored = True
    backup_removed = True
    try:
        shutil.rmtree(latest)
    except OSError:
        backup_removed = False
    result: dict[str, Any] = {"ok": True, "restored": restored, "backup": str(latest),
                              "backup_removed": backup_removed}
    if manifest_restored:
        result["manifest_restored"] = True
    return result


def _package_root() -> Path:
    """包源码所在目录：pip 安装时在 site-packages 下；npm 包或源码运行时就是包目录本身。"""
    return Path(__file__).resolve().parent.parent


def _runtime_env() -> dict[str, str]:
    """写进 MCP 配置的环境变量。

    Claude Desktop 等 GUI 宿主直接启动 `python -m mathematica_skill.mcp_server`，不经过 npm 包装脚本，
    包装脚本设置的 PYTHONPATH 不会带过来；npx 安装时包目录又在临时缓存里，所以必须显式写出。
    pip 安装的包已经在 site-packages 里，不需要 PYTHONPATH。
    """
    env = {"PYTHONUTF8": "1"}
    root = _package_root()
    if not {"site-packages", "dist-packages"} & set(root.parts):
        env["PYTHONPATH"] = str(root)
    return env


def _mcp_entry(*, opencode: bool = False) -> dict[str, Any]:
    command = [sys.executable, "-m", "mathematica_skill.mcp_server"]
    env = _runtime_env()
    if opencode:
        # OpenCode 的 MCP 配置格式：type=local，command 是数组，enabled 显式开启，环境变量叫 environment。
        return {"type": "local", "command": command, "enabled": True, "environment": env}
    return {"command": command[0], "args": command[1:], "env": env}


def _merge_json(path: Path, *, opencode: bool, force: bool, dry_run: bool) -> dict[str, Any]:
    if path.is_file():
        try:
            data = read_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            raise MskError("INSTALL_CONFLICT", f"Existing config is not valid JSON: {path}") from exc
        if not isinstance(data, dict):
            raise MskError("INSTALL_CONFLICT", f"Existing config must be a JSON object: {path}")
    else:
        data = {}
    entry = _mcp_entry(opencode=opencode)
    key = "mcp" if opencode else "mcpServers"
    existing = data.setdefault(key, {})
    if not isinstance(existing, dict):
        raise MskError("INSTALL_CONFLICT", f"Config key {key!r} must be an object: {path}")
    if "mathematica-skill" in existing and not force:
        return {"ok": True, "changed": False, "path": str(path),
                "message": "mathematica-skill is already configured; use --force to replace"}
    existing["mathematica-skill"] = entry
    if not dry_run:
        if path.exists():
            _backup(path, "mcp")
        write_json(path, data)
    return {"ok": True, "changed": True, "path": str(path), "dry_run": dry_run}


def _merge_toml(path: Path, *, force: bool, dry_run: bool) -> dict[str, Any]:
    section = "[mcp_servers.mathematica-skill]"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    env = ", ".join(f"{json.dumps(key)} = {json.dumps(value)}" for key, value in _runtime_env().items())
    block = (f"{section}\n"
             f"command = {json.dumps(sys.executable)}\n"
             f"args = [\"-m\", \"mathematica_skill.mcp_server\"]\n"
             f"env = {{{env}}}\n")
    if section in text:
        if not force:
            return {"ok": True, "changed": False, "path": str(path),
                    "message": "mathematica-skill is already configured; use --force to replace"}
        pattern = re.compile(re.escape(section) + r".*?(?=\n\[|\Z)", re.S)
        # 用函数而不是字符串作替换：block 里有 Windows 路径的反斜杠，字符串形式会被 re 当作转义。
        text = pattern.sub(lambda _match: block.rstrip(), text)
    else:
        text = (text.rstrip() + "\n\n" + block) if text.strip() else block
    if not dry_run:
        if path.exists():
            _backup(path, "mcp")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return {"ok": True, "changed": True, "path": str(path), "dry_run": dry_run}


def claude_desktop_config() -> Path:
    """Claude Desktop 的配置文件路径：macOS 在 Application Support 下，Windows 在 APPDATA。"""
    home = Path.home()
    if platform.system() == "Darwin":
        return home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    if platform.system() == "Windows":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else home / "AppData" / "Roaming"
        return base / "Claude" / "claude_desktop_config.json"
    return home / ".config" / "Claude" / "claude_desktop_config.json"


def configure_mcp(client: str, *, config_path: Path | None = None, force: bool = False,
                  dry_run: bool = False) -> dict[str, Any]:
    with transaction("mcp"):
        home = Path.home()
        if client == "claude-desktop":
            path = config_path or claude_desktop_config()
            result = _merge_json(path, opencode=False, force=force, dry_run=dry_run)
        elif client == "claude":
            path = config_path or home / ".claude.json"
            result = _merge_json(path, opencode=False, force=force, dry_run=dry_run)
        elif client == "cursor":
            path = config_path or home / ".cursor" / "mcp.json"
            result = _merge_json(path, opencode=False, force=force, dry_run=dry_run)
        elif client == "opencode":
            path = config_path or home / ".config" / "opencode" / "opencode.json"
            result = _merge_json(path, opencode=True, force=force, dry_run=dry_run)
        elif client == "codex":
            path = config_path or home / ".codex" / "config.toml"
            result = _merge_toml(path, force=force, dry_run=dry_run)
        elif client == "generic":
            path = config_path or home / ".config" / "mathematica-skill" / "mcp.json"
            result = _merge_json(path, opencode=False, force=force, dry_run=dry_run)
        else:
            raise MskError("INSTALL_FAILED", f"Unknown MCP client: {client}")
        if result.get("changed"):
            manifest = _read_manifest()
            entries = [item for item in manifest.get("mcp", []) if isinstance(item, dict)
                       and item.get("path") != result["path"]]
            entries.append({"client": client, "path": result["path"], "configured_at": _now()})
            manifest["mcp"] = entries
            if not dry_run:
                write_json(MANIFEST, manifest)
        return result
