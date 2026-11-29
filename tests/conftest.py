import os
import sys
from pathlib import Path

import pytest

# Ensure local src is first in sys.path so tests import the local package, not an installed one
sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
)


def _display_available() -> bool:
    # Gtk.init_check() returns True even when WAYLAND_DISPLAY names no
    # compositor; only an opened default display proves widgets can be built.
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gtk

    return Gtk.init_check() and Gdk.Display.get_default() is not None


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "gtk: builds GTK widgets and needs a display")


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    gtk_items = [item for item in items if item.get_closest_marker("gtk")]
    if not gtk_items or _display_available():
        return
    skip = pytest.mark.skip(reason="no display to build GTK widgets on")
    for item in gtk_items:
        item.add_marker(skip)


@pytest.fixture(autouse=True)
def _no_machine_serials(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the serials of the machine running the tests out of redaction."""
    from big_hardware_info import ai_context

    monkeypatch.setattr(ai_context, "UDEV_DATA", os.fspath(tmp_path))
    monkeypatch.setattr(ai_context, "USB_DEVICES", os.fspath(tmp_path))
    monkeypatch.setattr(ai_context, "MACHINE_ID", os.fspath(tmp_path / "machine-id"))
    ai_context.machine_serials.cache_clear()
    ai_context.machine_id.cache_clear()
