"""MainWindow renders every section from partial or corrupt data.

The real window gets ``memory=None`` and missing inxi sections, and every
section in the registry must still produce a widget.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gtk


def test_window_survives_broken_data(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With memory=None and a bare inxi_error, 17 sections still appear."""
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib

    from big_hardware_info.collectors import HardwareCollector
    from big_hardware_info.ui import MainWindow, sections
    from big_hardware_info.utils.config import AppConfig

    # The window saves its size; keep that out of the runner's own settings.
    monkeypatch.setattr("gi.repository.GLib.get_user_config_dir", lambda: str(tmp_path))

    # No real hardware calls during tests.
    def fake_collect(self, progress_callback=None):
        return {
            "inxi_error": "simulated",
            "memory": None,  # known crash path for SummaryRenderer
            "gpu": {},
            "cpu": {},
            "system": {},
        }

    HardwareCollector.collect_all = fake_collect  # type: ignore[method-assign]

    rendered_count = {"value": 0}
    app_result = {"code": None}

    class _TestApp(Adw.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id="test.biglinux.bhi.smoke",
                flags=Gio.ApplicationFlags.FLAGS_NONE,
            )

        def do_activate(self) -> None:
            window = MainWindow(application=self, config=AppConfig())
            window.present()

            def _check() -> bool:
                rendered_count["value"] = len(window.section_widgets)
                self.quit()
                return False

            GLib.timeout_add(2500, _check)

    app_result["code"] = _TestApp().run([])

    assert rendered_count["value"] == len(sections.SECTIONS), (
        f"Expected every section to survive one renderer crash; "
        f"got {rendered_count['value']} / {len(sections.SECTIONS)}"
    )
