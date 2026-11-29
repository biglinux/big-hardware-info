"""collect_root_data and merge_root_data: inxi run as root through pkexec."""

import json
from unittest.mock import patch

import pytest

from big_hardware_info.collectors.base_collector import BaseCollector
from big_hardware_info.ui.admin_data import (
    INXI_ROOT_COMMAND,
    RootCollection,
    collect_root_data,
    merge_root_data,
)

ROOT_JSON = json.dumps(
    [
        {
            "000#1#0#Battery": [
                {
                    "001#1#2#ID": "BAT0",
                    "002#0#2#charge": "38.2 Wh (93.1%)",
                    "003#0#2#serial": "B12345",
                },
            ]
        }
    ]
)


def _collect(returncode: int | None, stdout: str = "", pkexec: bool = True) -> tuple:
    with (
        patch("big_hardware_info.ui.admin_data.os.access", return_value=pkexec),
        patch.object(
            BaseCollector, "run_command_status", return_value=(returncode, stdout, "")
        ) as run,
    ):
        outcome = collect_root_data()
    return outcome, run


def test_root_command_names_programs_by_path() -> None:
    # A bare name resolves through the caller's PATH, which the same user
    # can write to: a planted pkexec could fake the password dialog, a
    # planted inxi would run as root.
    assert INXI_ROOT_COMMAND[:3] == [
        "/usr/bin/pkexec",
        "--disable-internal-agent",
        "/usr/bin/inxi",
    ]
    assert "-z" not in INXI_ROOT_COMMAND


def test_root_data_parsed() -> None:
    (outcome, data), run = _collect(0, ROOT_JSON)
    assert outcome is RootCollection.DONE
    assert data["battery"]["batteries"][0]["serial"] == "B12345"
    assert run.call_args.args[0] == INXI_ROOT_COMMAND
    assert run.call_args.kwargs["timeout"] is None


@pytest.mark.parametrize(
    ("returncode", "stdout", "expected"),
    [
        (126, "", RootCollection.CANCELLED),
        (127, "", RootCollection.FAILED),
        (None, "", RootCollection.FAILED),
        (0, "Error 1: You can't run option in an IRC client!", RootCollection.FAILED),
        (0, "[{", RootCollection.FAILED),
    ],
)
def test_root_run_refusals(
    returncode: int | None, stdout: str, expected: RootCollection
) -> None:
    (outcome, data), _run = _collect(returncode, stdout)
    assert (outcome, data) == (expected, None)


def test_missing_pkexec_fails() -> None:
    (outcome, data), run = _collect(0, ROOT_JSON, pkexec=False)
    assert (outcome, data) == (RootCollection.FAILED, None)
    run.assert_not_called()


def test_merge_fills_only_unknown_fields() -> None:
    # pkexec clears the desktop environment, so the root run reports a console.
    base = {
        "system": {"desktop": "KDE Plasma", "wm": "kwin_wayland"},
        "machine": {
            "serial": "<superuser required>",
            "uuid": "<superuser required>",
            "type": "Desktop",
        },
        "memory": {
            "modules": [
                {"slot": "DIMM0", "serial": "N/A"},
                {"slot": "DIMM1", "serial": "N/A"},
            ]
        },
        "gpu": {"devices": [{"name": "TU116"}]},
        "processes": {"cpu_top": [{"command": "kwin", "mem": ""}]},
    }
    root = {
        "system": {"desktop": "", "wm": "", "dm": "SDDM"},
        "machine": {"serial": "M80-ABC", "uuid": "N/A", "type": "Desktop"},
        "memory": {
            "modules": [
                {"slot": "DIMM1", "serial": "3C4D"},
                {"slot": "DIMM0", "serial": "1A2B"},
            ]
        },
        "gpu": {"devices": [{"name": "TU116"}, {"name": "llvmpipe"}]},
        "processes": {"cpu_top": [{"command": "inxi", "mem": "2.1"}]},
    }
    merged = merge_root_data(base, root)
    assert merged["system"] == {
        "desktop": "KDE Plasma",
        "wm": "kwin_wayland",
        "dm": "SDDM",
    }
    assert merged["machine"]["serial"] == "M80-ABC"
    assert merged["machine"]["uuid"] == "N/A"
    assert [m["serial"] for m in merged["memory"]["modules"]] == ["1A2B", "3C4D"]
    assert merged["gpu"] == base["gpu"]
    assert merged["processes"] == base["processes"]
    assert base["machine"]["serial"] == "<superuser required>"
    # Unprivileged inxi lists no memory modules on some boards.
    modules = [{"slot": "DIMM0", "serial": "1A2B"}]
    assert merge_root_data({"modules": []}, {"modules": modules}) == {
        "modules": modules
    }
    # A refresh after the admin collection: the dongle was unplugged since.
    stale = {"bluetooth": {"devices": [{"name": "Intel AX201", "bus_id": "1-14"}]}}
    assert merge_root_data({"bluetooth": {"devices": []}}, stale) == {
        "bluetooth": {"devices": []}
    }


def test_export_stops_when_prompt_dismissed() -> None:
    from big_hardware_info.ui import dialogs

    window = type(
        "Window", (), {"hardware_data": {"cpu": {"model": "x"}}, "root_data": {}}
    )()
    with patch.object(
        dialogs, "collect_root_data", return_value=(RootCollection.CANCELLED, None)
    ):
        assert dialogs._resolve_export_data(window, filter_sensitive=False) is None
    with (
        patch.object(
            dialogs, "collect_root_data", return_value=(RootCollection.FAILED, None)
        ),
        pytest.raises(dialogs.RootCollectionFailed),
    ):
        dialogs._resolve_export_data(window, filter_sensitive=False)


def test_export_reuses_root_data() -> None:
    from big_hardware_info.collectors.inxi_collector import InxiCollector
    from big_hardware_info.ui import dialogs

    modules = [{"slot": "DIMM0", "serial": "1A2B"}]
    # The window holds its collection with root's data already merged.
    root = {"memory": {"modules": modules}}
    window = type("Window", (), {"hardware_data": root, "root_data": root})()
    with (
        patch.object(dialogs, "collect_root_data") as collect,
        patch.object(InxiCollector, "collect", return_value={"data": []}),
        patch("big_hardware_info.collectors.host_details.add_host_details"),
    ):
        unfiltered = dialogs._resolve_export_data(window, filter_sensitive=False)
        filtered = dialogs._resolve_export_data(window, filter_sensitive=True)
    collect.assert_not_called()
    assert unfiltered["memory"]["modules"] == modules
    # Root data that arrived while a refresh ran, not merged into the window yet.
    window.hardware_data = {"memory": {"modules": []}}
    with patch.object(dialogs, "collect_root_data") as collect:
        unfiltered = dialogs._resolve_export_data(window, filter_sensitive=False)
    assert unfiltered["memory"]["modules"] == modules
    assert filtered["memory"]["modules"] == [{"slot": "DIMM0", "serial": "<filter>"}]


def test_progress_close_runs_once() -> None:
    import threading

    from gi.repository import GLib

    from big_hardware_info.ui import dialogs

    class _Dialog:
        closes = 0

        def close(self) -> bool:
            self.closes += 1
            return True

    dialog, closed = _Dialog(), threading.Event()
    assert dialogs._close_progress(dialog, closed) is GLib.SOURCE_REMOVE
    closed.set()
    dialogs._close_progress(dialog, closed)
    assert dialog.closes == 1
