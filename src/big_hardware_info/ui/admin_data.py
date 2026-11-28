"""Hardware data collected as root through pkexec.

The one place that runs inxi as root: the header's admin button, the
"Requires Administrator" fields and the export with sensitive data all go
through ``collect_root_data``, off the GTK main thread.
"""

from __future__ import annotations

import enum
import json
import logging
import os
import threading
from collections.abc import Callable
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib

from big_hardware_info.collectors.inxi_collector import (
    InxiCollector,
    _build_inxi_command,
    _looks_like_inxi_failure,
)
from big_hardware_info.collectors.inxi_parser import InxiParser
from big_hardware_info.i18n import _
from big_hardware_info.ui import builders as ui

logger = logging.getLogger(__name__)

# Absolute paths: a bare name resolves through the caller's PATH, where any
# program of the same user could plant a "pkexec" that fakes the password
# dialog, or an "inxi" that pkexec then runs as root. Without a graphical
# agent, --disable-internal-agent makes pkexec fail (127) instead of trying a
# terminal prompt.
PKEXEC = "/usr/bin/pkexec"
INXI_ROOT_COMMAND = [
    PKEXEC,
    "--disable-internal-agent",
    "/usr/bin/inxi",
    *_build_inxi_command(["-Fxxx", "-v8"])[1:],
]

# pkexec(1): 126 when the person dismissed the authentication dialog,
# 127 when authorization failed or could not be obtained.
_PKEXEC_DISMISSED = 126


class RootCollectionFailed(RuntimeError):
    """The root collection an export or share asked for did not succeed."""


class RootCollection(enum.Enum):
    """How a root collection ended."""

    DONE = enum.auto()
    CANCELLED = enum.auto()
    FAILED = enum.auto()


def collect_root_data() -> tuple[RootCollection, dict[str, Any] | None]:
    """Run inxi as root and return its parsed data; call it off the main thread.

    No timeout: once inxi runs as root this process cannot kill it, and the
    time spent typing the password belongs to the person.
    """
    if not os.access(PKEXEC, os.X_OK):
        logger.warning("%s not available", PKEXEC)
        return RootCollection.FAILED, None

    returncode, stdout, stderr = InxiCollector().run_command_status(
        INXI_ROOT_COMMAND, timeout=None
    )
    if returncode == _PKEXEC_DISMISSED:
        return RootCollection.CANCELLED, None
    if returncode != 0:
        logger.warning("pkexec inxi exited with %s: %s", returncode, stderr[:200])
        return RootCollection.FAILED, None

    if _looks_like_inxi_failure(stdout):
        logger.warning("pkexec inxi returned non-JSON output: %r", stdout[:200])
        return RootCollection.FAILED, None
    try:
        root_json = json.loads(stdout)
    except json.JSONDecodeError as exc:
        logger.warning("Failed to parse root inxi output: %s", exc)
        return RootCollection.FAILED, None
    return RootCollection.DONE, InxiParser().parse_full(root_json)


# What unprivileged inxi prints for a field only root can read.
_ROOT_MARKERS = frozenset(
    {"<superuser required>", "<superuser/root required>", "<requires root>"}
)
_UNKNOWN_VALUES = frozenset({"", "n/a"}) | _ROOT_MARKERS


# The fields that name one device in a list: a memory slot, a drive or
# battery ID, a PCI bus, a network interface.
_ITEM_KEYS = ("slot", "id", "bus_id", "IF")


def _item_key(item: Any) -> tuple | None:
    if isinstance(item, dict):
        for key in _ITEM_KEYS:
            if item.get(key):
                return key, item[key]
    return None


def _marker(value: Any) -> str:
    return value.strip().lower() if isinstance(value, str) else ""


def is_root_marker(value: Any) -> bool:
    """Whether value is what unprivileged inxi prints for a root-only field."""
    return _marker(value) in _ROOT_MARKERS


def _unknown(value: Any) -> bool:
    return value is None or _marker(value) in _UNKNOWN_VALUES


def merge_root_data(base_data: Any, root_data: Any) -> Any:
    """Return base_data with the fields it lacks taken from the root collection.

    pkexec clears the session's environment, so inxi run as root reports a
    console (no desktop, display server or compositor): only a field the
    unprivileged run left unknown, or one it never had, comes from root.
    List items merge with the root item of the same slot, ID, bus or
    interface; lists without such keys (top processes) keep the base items,
    and an empty base list takes the root one.
    """
    if isinstance(base_data, dict) and isinstance(root_data, dict):
        merged = dict(base_data)
        for key, root_value in root_data.items():
            merged[key] = (
                merge_root_data(base_data[key], root_value)
                if key in base_data
                else root_value
            )
        return merged
    if isinstance(base_data, list) and isinstance(root_data, list):
        # An empty list is one the unprivileged run could not read (memory modules).
        if not base_data:
            return root_data
        root_items = {_item_key(item): item for item in root_data}
        return [
            merge_root_data(item, root_items[_item_key(item)])
            if _item_key(item) is not None and _item_key(item) in root_items
            else item
            for item in base_data
        ]
    # Root's answer to a field marked root-only is final, "N/A" included: the
    # firmware left it empty, and the field stops asking for root.
    if (
        _marker(base_data) in _ROOT_MARKERS
        and root_data is not None
        and _marker(root_data) not in _ROOT_MARKERS
    ):
        return root_data
    if _unknown(base_data) and not _unknown(root_data):
        return root_data
    return base_data


class AdminDataController:
    """Run the root collection for the header button and report it in the window."""

    def __init__(
        self,
        window,
        on_complete: Callable[[dict[str, Any]], None],
    ) -> None:
        """Initialize the controller.

        Args:
            window: the window dialogs open over.
            on_complete: Called on the main thread with the root data when
                the collection succeeded; not called otherwise.
        """
        self._window = window
        self._on_complete = on_complete
        self._running = False

    def collect(self, button) -> None:
        """Kick off the root collection in a background thread.

        Args:
            button: GTK button to show an in-progress icon on; restored
                when the worker finishes.
        """
        if self._running:
            return
        if not os.access(PKEXEC, os.X_OK):
            self._show_unavailable_dialog()
            return

        self._running = True
        button.set_sensitive(False)
        button.set_icon_name("emblem-synchronizing-symbolic")
        # Hide only hides it: a root inxi run cannot be stopped from here.
        progress = ui.progress_dialog(
            _("Collecting Administrator Data"),
            _("Reading the hardware details only the administrator can see..."),
            _("Hide"),
        )
        hidden = threading.Event()
        progress.connect("closed", lambda _dialog: hidden.set())
        progress.present(self._window)

        def worker() -> None:
            outcome, root_data = collect_root_data()
            GLib.idle_add(self._finalize, button, progress, hidden, outcome, root_data)

        threading.Thread(target=worker, daemon=True).start()

    def _finalize(
        self,
        button,
        progress: Adw.AlertDialog,
        hidden: threading.Event,
        outcome: RootCollection,
        root_data: dict[str, Any] | None,
    ) -> bool:
        if not hidden.is_set():
            progress.force_close()
        self._running = False
        button.set_sensitive(True)
        button.set_icon_name("system-lock-screen-symbolic")

        if outcome is RootCollection.DONE:
            self._on_complete(root_data)
        elif outcome is RootCollection.FAILED:
            dialog = Adw.AlertDialog(
                heading=_("Failed to collect admin data"),
                body=_("Could not collect the data that needs administrator access."),
            )
            dialog.add_response("close", _("Close"))
            dialog.present(self._window)
        return False

    def _show_unavailable_dialog(self) -> None:
        dialog = Adw.AlertDialog()
        dialog.set_heading(_("Admin Access Unavailable"))
        dialog.set_body(_("The pkexec command is not available on this system."))
        dialog.add_response("ok", _("OK"))
        dialog.present(self._window)
