"""MCP 协议版本：initialize 协商到 2025-11-25，未知版本回落到最新握手版本。

版本口径来自 mcp SDK 2.4.1：initialize 只协商 HANDSHAKE_PROTOCOL_VERSIONS
（2024-11-05 / 2025-03-26 / 2025-06-18 / 2025-11-25，最新 LATEST_HANDSHAKE_VERSION = "2025-11-25"）。
2026-07-28 是每请求 _meta 信封的 MODERN_PROTOCOL_VERSIONS，不走 initialize；SDK 客户端先发
server/discover，本服务回 -32601 后客户端自动回退到 initialize。本文件用 stdio 探针验证上述行为；
本机装了 mcp SDK 时再用真实 SDK 客户端走一遍。
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from mathematica_skill import mcp_server

ROOT = Path(__file__).resolve().parents[2]
HAS_SDK = importlib.util.find_spec("mcp") is not None


def _probe(messages: list[dict]) -> list[dict]:
    """把 JSON-RPC 请求按行送给真实子进程（python -m mathematica_skill.mcp_server），读回响应。"""
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": str(ROOT)}
    payload = "".join(json.dumps(item) + "\n" for item in messages).encode("utf-8")
    done = subprocess.run([sys.executable, "-m", "mathematica_skill.mcp_server"], input=payload,
                          capture_output=True, cwd=ROOT, env=env, timeout=120, check=False)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return [json.loads(line) for line in done.stdout.decode("utf-8").splitlines() if line.strip()]


def test_protocol_set_is_the_handshake_era() -> None:
    assert mcp_server.PROTOCOL_DEFAULT == "2025-11-25"
    assert mcp_server.PROTOCOL_SUPPORTED == {"2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"}


def test_initialize_negotiates_newest_handshake_version() -> None:
    for requested in ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"):
        response = mcp_server._handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                       "params": {"protocolVersion": requested}})
        assert response["result"]["protocolVersion"] == requested


def test_initialize_falls_back_to_latest_handshake_version() -> None:
    """未知版本（包括 modern 的 2026-07-28）不能当成果认；回落到最新握手版本。"""
    for requested in ("1999-01-01", "2026-07-28", ""):
        response = mcp_server._handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                       "params": {"protocolVersion": requested}})
        assert response["result"]["protocolVersion"] == mcp_server.PROTOCOL_DEFAULT
    missing = mcp_server._handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert missing["result"]["protocolVersion"] == "2025-11-25"


def test_stdio_probe_negotiates_and_falls_back() -> None:
    replies = _probe([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {"protocolVersion": "2026-07-28"}},
        {"jsonrpc": "2.0", "id": 3, "method": "initialize", "params": {"protocolVersion": "2099-01-01"}},
        {"jsonrpc": "2.0", "id": 4, "method": "server/discover", "params": {}},
    ])
    by_id = {item["id"]: item for item in replies if "id" in item}
    assert by_id[1]["result"]["protocolVersion"] == "2025-11-25"
    assert by_id[2]["result"]["protocolVersion"] == "2025-11-25"
    assert by_id[3]["result"]["protocolVersion"] == "2025-11-25"
    # server/discover 不实现：-32601 让 SDK 客户端（mode=auto）回退到 initialize（见 mcp/client/_probe.py）。
    assert by_id[4]["error"]["code"] == -32601


@pytest.mark.skipif(not HAS_SDK, reason="mcp SDK not installed")
def test_sdk_constants_agree_with_protocol_set() -> None:
    from mcp_types.version import HANDSHAKE_PROTOCOL_VERSIONS, LATEST_HANDSHAKE_VERSION

    assert mcp_server.PROTOCOL_SUPPORTED == set(HANDSHAKE_PROTOCOL_VERSIONS)
    assert mcp_server.PROTOCOL_DEFAULT == LATEST_HANDSHAKE_VERSION == "2025-11-25"
    assert "2026-07-28" not in HANDSHAKE_PROTOCOL_VERSIONS


@pytest.mark.skipif(not HAS_SDK, reason="mcp SDK not installed")
def test_sdk_client_connects_at_latest_handshake_version() -> None:
    """真实 mcp SDK 客户端（mode=auto：先探 server/discover，再回退 initialize）连上本服务。"""
    from mcp.client import Client
    from mcp.client.stdio import StdioServerParameters

    params = StdioServerParameters(command=sys.executable, args=["-m", "mathematica_skill.mcp_server"],
                                   env={**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": str(ROOT)}, cwd=str(ROOT))

    async def run() -> tuple[str, int]:
        async with Client(params, mode="auto", read_timeout_seconds=60) as client:
            listed = await client.list_tools()
            return client.protocol_version, len(listed.tools)

    version, count = asyncio.run(run())
    assert version == "2025-11-25"
    assert count == 11
