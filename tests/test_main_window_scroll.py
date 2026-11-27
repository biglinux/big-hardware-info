"""The window keeps the reader's place when root data re-renders the page."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gtk


def test_root_merge_keeps_reading_position(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib

    from big_hardware_info.collectors import HardwareCollector
    from big_hardware_info.ui import MainWindow
    from big_hardware_info.utils.config import AppConfig

    monkeypatch.setattr("gi.repository.GLib.get_user_config_dir", lambda: str(tmp_path))
    marker = "<superuser required>"
    machine = {
        "mobo": "ASRock",
        "type": "Desktop",
        "serial": marker,
        "mobo_serial": marker,
        "uuid": marker,
    }
    monkeypatch.setattr(
        HardwareCollector,
        "collect_all",
        lambda self, progress_callback=None: {
            "machine": dict(machine),
            "cpu": {"model": "CPU"},
        },
    )
    # Root reads values where the user run had the "Requires Administrator"
    # pill, so the Motherboard card above the reader changes height.
    root = {
        "machine": {
            "serial": "SYS-1",
            "mobo_serial": "M80-GA020000105",
            "uuid": "3b006b9c-caa0-0000-0000-000000000000",
        }
    }
    result: dict[str, float] = {}

    class _App(Adw.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id="test.biglinux.bhi.scroll",
                flags=Gio.ApplicationFlags.FLAGS_NONE,
            )

        def do_activate(self) -> None:
            window = MainWindow(application=self, config=AppConfig())
            window.set_default_size(900, 500)
            window.present()
            vadj = window.content_scroll.get_vadjustment()

            def scroll_to_sensors() -> bool:
                vadj.set_value(
                    window.section_widgets["sensors"].get_allocation().y + 40
                )
                result["before"] = window.section_widgets[
                    "machine"
                ].get_allocated_height()
                GLib.timeout_add(300, merge)
                return False

            def merge() -> bool:
                window._merge_admin_data(root)
                GLib.timeout_add(1000, check)
                return False

            def check() -> bool:
                result["after"] = window.section_widgets[
                    "machine"
                ].get_allocated_height()
                result["offset"] = (
                    vadj.get_value()
                    - window.section_widgets["sensors"].get_allocation().y
                )
                self.quit()
                return False

            GLib.timeout_add(1500, scroll_to_sensors)

    _App().run([])

    assert result["after"] != result["before"]
    assert result["offset"] == pytest.approx(40, abs=1)
