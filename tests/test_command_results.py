"""One collection runs a command several collectors read only once."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from big_hardware_info.collectors.base_collector import CommandResults


def test_same_command_runs_once_for_concurrent_callers() -> None:
    results = CommandResults()
    runs = []
    started = threading.Event()

    def run() -> tuple[int, str, str]:
        runs.append(1)
        started.wait(1)
        return 0, "Bus 001 Device 002", ""

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(results.get, ["lsusb"], run) for _ in range(3)]
        started.set()
        outputs = [future.result() for future in futures]

    assert len(runs) == 1
    assert outputs == [(0, "Bus 001 Device 002", "")] * 3
    assert results.get(["lsusb", "-v"], lambda: (0, "verbose", "")) == (
        0,
        "verbose",
        "",
    )


def test_failure_reaches_every_caller() -> None:
    results = CommandResults()

    def broken() -> tuple[int, str, str]:
        raise OSError("no such device")

    with pytest.raises(OSError):
        results.get(["sensors"], broken)
    with pytest.raises(OSError):
        results.get(["sensors"], lambda: (0, "late", ""))
