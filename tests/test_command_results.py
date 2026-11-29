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


def test_failure_runs_again() -> None:
    # A failure or a timeout is the caller's: a retry, or a caller with a
    # longer timeout, runs the command itself.
    results = CommandResults()

    def broken() -> tuple[int, str, str]:
        raise OSError("no such device")

    with pytest.raises(OSError):
        results.get(["sensors"], broken)
    assert results.get(["sensors"], lambda: (0, "late", "")) == (0, "late", "")
    assert results.get(["dmesg"], lambda: (None, "", "timed out")) == (
        None,
        "",
        "timed out",
    )
    assert results.get(["dmesg"], lambda: (0, "log", "")) == (0, "log", "")


def test_waiter_runs_after_owner_fails() -> None:
    results = CommandResults()
    started = threading.Event()
    release = threading.Event()

    def failing() -> tuple[int, str, str]:
        started.set()
        release.wait(1)
        return 1, "", "busy"

    with ThreadPoolExecutor(max_workers=2) as pool:
        owner = pool.submit(results.get, ["lsusb"], failing)
        started.wait(1)
        waiter = pool.submit(results.get, ["lsusb"], lambda: (0, "Bus 001", ""))
        release.set()
        assert owner.result() == (1, "", "busy")
        assert waiter.result() == (0, "Bus 001", "")
