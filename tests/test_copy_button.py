"""A copy button confirms the copy in place, then returns to its icon."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gtk


def test_copy_shows_check_then_restores() -> None:
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib

    from big_hardware_info.ui import builders as ui

    copied: list[str] = []
    button = ui.copy_button(tooltip="Copy it", on_click=lambda _b: copied.append("x"))
    button.emit("clicked")
    after_click = (button.get_icon_name(), button.get_tooltip_text())

    # timeout_add_seconds wakes within the second after its deadline.
    loop = GLib.MainLoop()

    def restored() -> bool:
        if button.get_icon_name() == "edit-copy-symbolic":
            loop.quit()
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    GLib.timeout_add(100, restored)
    GLib.timeout_add(5000, loop.quit)
    loop.run()

    assert copied == ["x"]
    assert after_click == ("object-select-symbolic", ui._("Copied to clipboard"))
    assert (button.get_icon_name(), button.get_tooltip_text()) == (
        "edit-copy-symbolic",
        "Copy it",
    )
