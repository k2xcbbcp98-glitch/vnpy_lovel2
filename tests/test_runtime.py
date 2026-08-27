from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from vnpy_lovel2.runtime import ClientConfigurationError, JsonlTailer, configured_output_path


def test_configured_output_path_is_relative_to_config(tmp_path: Path) -> None:
    config_path = tmp_path / "client.json"
    config_path.write_text(
        json.dumps({"schema": "L2_CLIENT_CONFIG_V2", "output_file": "data/realtime.jsonl"}),
        encoding="utf-8",
    )

    assert configured_output_path(config_path) == (tmp_path / "data/realtime.jsonl").resolve()


def test_unknown_client_schema_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "client.json"
    config_path.write_text('{"schema":"old","output_file":"x"}', encoding="utf-8")
    with pytest.raises(ClientConfigurationError):
        configured_output_path(config_path)


def test_tailer_waits_for_complete_line(tmp_path: Path) -> None:
    path = tmp_path / "stream.jsonl"
    path.write_bytes(b"")
    received: list[str] = []
    ready = threading.Event()

    def callback(line: str) -> None:
        received.append(line)
        ready.set()

    tailer = JsonlTailer(path, callback, from_end=False, poll_interval=0.01)
    tailer.start()
    try:
        with path.open("ab") as handle:
            handle.write(b'{"partial":true}')
            handle.flush()
        assert not ready.wait(0.05)
        with path.open("ab") as handle:
            handle.write(b"\n")
            handle.flush()
        assert ready.wait(1)
        assert received == ['{"partial":true}\n']
    finally:
        tailer.stop()

