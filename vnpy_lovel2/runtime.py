"""Optional process runner and a rotation-aware JSONL tailer."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any


class ClientConfigurationError(ValueError):
    """Raised when the official client configuration is missing or unsupported."""


def load_client_config(config_path: str | Path) -> tuple[dict[str, Any], Path]:
    """Read the public path fields from an official client configuration."""

    path = Path(config_path).expanduser().resolve()
    with path.open("r", encoding="utf-8") as handle:
        config = json.load(handle)
    if config.get("schema") != "L2_CLIENT_CONFIG_V2":
        raise ClientConfigurationError("expected L2_CLIENT_CONFIG_V2 client configuration")
    return config, path


def configured_output_path(config_path: str | Path) -> Path:
    config, path = load_client_config(config_path)
    raw_output = config.get("output_file")
    if not raw_output:
        raise ClientConfigurationError("client configuration has no output_file")
    output = Path(str(raw_output)).expanduser()
    return output.resolve() if output.is_absolute() else (path.parent / output).resolve()


class ClientRunner:
    """Start the separately supplied official client without exposing credentials."""

    def __init__(self, executable: str | Path, config_path: str | Path) -> None:
        self.executable = Path(executable).expanduser().resolve()
        self.config_path = Path(config_path).expanduser().resolve()
        self.process: subprocess.Popen[bytes] | None = None

    def validate(self, timeout: float = 20) -> bool:
        try:
            result = subprocess.run(
                [str(self.executable), "validate", "--config", str(self.config_path)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return False
        return result.returncode == 0

    def start(self) -> None:
        if self.process and self.process.poll() is None:
            return
        self.process = subprocess.Popen(
            [str(self.executable), "subscribe", "--config", str(self.config_path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def stop(self, timeout: float = 5) -> None:
        process = self.process
        if not process or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=timeout)


class JsonlTailer:
    """Follow appended UTF-8 JSONL records and recover from truncation or rotation."""

    def __init__(
        self,
        path: str | Path,
        callback: Callable[[str], None],
        *,
        from_end: bool = True,
        poll_interval: float = 0.1,
    ) -> None:
        self.path = Path(path).expanduser().resolve()
        self.callback = callback
        self.from_end = from_end
        self.poll_interval = max(0.01, poll_interval)
        self._active = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def active(self) -> bool:
        return self._active.is_set()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._active.set()
        self._thread = threading.Thread(target=self._run, name="lovel2-jsonl", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5) -> None:
        self._active.clear()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def _run(self) -> None:
        handle = None
        identity: tuple[int, int] | None = None
        first_open = True
        try:
            while self._active.is_set():
                try:
                    stat = self.path.stat()
                    current_identity = (stat.st_dev, stat.st_ino)
                    if handle is None or identity != current_identity:
                        if handle:
                            handle.close()
                        handle = self.path.open("rb")
                        identity = current_identity
                        if first_open and self.from_end:
                            handle.seek(0, os.SEEK_END)
                        first_open = False
                    elif stat.st_size < handle.tell():
                        handle.seek(0)

                    line = handle.readline()
                    if line.endswith(b"\n"):
                        self.callback(line.decode("utf-8"))
                    elif line:
                        handle.seek(handle.tell() - len(line))
                        time.sleep(self.poll_interval)
                    else:
                        time.sleep(self.poll_interval)
                except FileNotFoundError:
                    if handle:
                        handle.close()
                        handle = None
                        identity = None
                    time.sleep(self.poll_interval)
        finally:
            if handle:
                handle.close()
