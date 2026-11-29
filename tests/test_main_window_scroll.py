"""The window keeps the reader's place when root data re-renders the page."""

from __future__ import annotations

from collections.abc import Callable

import pytest

pytestmark = pytest.mark.gtk

MARKER = "<superuser required>"
# Root reads values where the user run had the "Requires Administrator" pill,
# so the Motherboard card changes height.
ROOT = {
    "machine": {
        "serial": "SYS-1",
        "mobo_serial": "M80-GA020000105",
        "uuid": "3b006b9c-caa0-0000-0000-000000000000",
    }
}


def _run_window(
    tmp_path, monkeypatch: pytest.MonkeyPatch, when, start: Callable
) -> None:
    """Show the window on fixed data and call start(app, window) once it rendered."""
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio

    from big_hardware_info.collectors import HardwareCollector
    from big_hardware_info.config import AppConfig
    from big_hardware_info.ui import MainWindow

    monkeypatch.setattr("gi.repository.GLib.get_user_config_dir", lambda: str(tmp_path))
    machine = {
        "mobo": "ASRock",
        "type": "Desktop",
        "serial": MARKER,
        "mobo_serial": MARKER,
        "uuid": MARKER,
    }
    monkeypatch.setattr(
        HardwareCollector,
        "collect_all",
        lambda self, progress_callback=None: {
            "machine": dict(machine),
            "cpu": {"model": "CPU"},
        },
    )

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

            def rendered() -> bool:
                # Collected, and its sections laid out below one another.
                sections = window.section_widgets
                return (
                    not window._collecting
                    and "sensors" in sections
                    and sections["machine"].get_height() > 0
                    and window._section_top(sections["sensors"]) > 0
                )

            def started() -> None:
                start(self, window)

            when(self, rendered, started)

    _App().run([])


def test_root_merge_keeps_reading_position(
    tmp_path, monkeypatch: pytest.MonkeyPatch, when
) -> None:
    from gi.repository import GLib

    result: dict[str, float] = {}

    def start(app, window) -> None:
        vadj = window.content_scroll.get_vadjustment()
        vadj.set_value(window._section_top(window.section_widgets["sensors"]) + 40)
        result["before"] = window.section_widgets["machine"].get_height()

        def offset() -> float:
            return vadj.get_value() - window._section_top(
                window.section_widgets["sensors"]
            )

        def merge() -> bool:
            window._merge_admin_data(ROOT)
            when(app, settled, check)
            return False

        def settled() -> bool:
            # The taller card is laid out and the scroll position restored.
            return (
                window.section_widgets["machine"].get_height() != result["before"]
                and abs(offset() - 40) <= 1
            )

        def check() -> None:
            result["after"] = window.section_widgets["machine"].get_height()
            result["offset"] = offset()
            app.quit()

        GLib.timeout_add(300, merge)

    _run_window(tmp_path, monkeypatch, when, start)

    assert result["after"] != result["before"]
    assert result["offset"] == pytest.approx(40, abs=1)


def test_root_merge_keeps_search_results(
    tmp_path, monkeypatch: pytest.MonkeyPatch, when
) -> None:
    from gi.repository import GLib

    result: dict[str, object] = {}

    def start(app, window) -> None:
        window.search_entry.set_text("asrock")

        def merge() -> bool:
            window._merge_admin_data(ROOT)
            # The merge re-renders the search results before it returns.
            check()
            return False

        def check() -> None:
            header = window.content_container.get_first_child()
            result["heading"] = header.get_last_child().get_label()
            result["scroll"] = window.content_scroll.get_vadjustment().get_value()
            app.quit()

        GLib.timeout_add(600, merge)

    _run_window(tmp_path, monkeypatch, when, start)

    assert "asrock" in result["heading"]
    assert result["scroll"] == 0


def test_category_leaves_search(
    tmp_path, monkeypatch: pytest.MonkeyPatch, when
) -> None:
    from gi.repository import GLib

    result: dict[str, float] = {}

    def start(app, window) -> None:
        window.search_entry.set_text("asrock")

        def choose() -> bool:
            row = window.category_list.get_first_child()
            while row.cat_id != "sensors":
                row = row.get_next_sibling()
            window.category_list.select_row(row)
            when(app, lambda: abs(offset() + 8) <= 1, check)
            return False

        def offset() -> float:
            section = window.section_widgets["sensors"]
            return window.content_scroll.get_vadjustment().get_value() - (
                window._section_top(section)
            )

        def check() -> None:
            result["offset"] = offset()
            app.quit()

        GLib.timeout_add(600, choose)

    _run_window(tmp_path, monkeypatch, when, start)

    assert result["offset"] == pytest.approx(-8, abs=1)


def test_failed_refresh_keeps_sections(
    tmp_path, monkeypatch: pytest.MonkeyPatch, when
) -> None:
    result: dict[str, object] = {}

    def start(app, window) -> None:
        # The administrator collection ends while the refresh still runs.
        window._collecting = True
        window._merge_admin_data({"machine": {"serial": "M80-ABC"}})
        window._on_collection_failed("inxi timed out")
        result["serial"] = window.hardware_data["machine"]["serial"]
        result["sections"] = set(window.section_widgets)
        result["shown"] = all(
            widget.get_parent() is window.content_container
            for widget in window.section_widgets.values()
        )
        app.quit()

    _run_window(tmp_path, monkeypatch, when, start)

    assert {"machine", "sensors"} <= result["sections"]
    assert result["shown"]
    assert result["serial"] == "M80-ABC"


def test_export_waits_for_first_collection(
    tmp_path, monkeypatch: pytest.MonkeyPatch, when
) -> None:
    import threading

    import gi

    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio

    from big_hardware_info.collectors import HardwareCollector
    from big_hardware_info.config import AppConfig
    from big_hardware_info.ui import MainWindow

    monkeypatch.setattr("gi.repository.GLib.get_user_config_dir", lambda: str(tmp_path))
    collected = threading.Event()

    def slow_collect(self, progress_callback=None):
        collected.wait(5)
        return {"cpu": {"model": "CPU"}}

    monkeypatch.setattr(HardwareCollector, "collect_all", slow_collect)
    result: dict[str, object] = {}

    class _App(Adw.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id="test.biglinux.bhi.export",
                flags=Gio.ApplicationFlags.FLAGS_NONE,
            )

        def do_activate(self) -> None:
            window = MainWindow(application=self, config=AppConfig())
            window.present()

            # The collection waits for this event, so the window is loading.
            result["while_loading"] = window.lookup_action("export").get_enabled()
            window.activate_action("win.export", None)
            result["dialog_while_loading"] = window.get_visible_dialog()
            collected.set()

            def loaded() -> None:
                result["loaded"] = True
                window.activate_action("win.export", None)
                result["dialog"] = window.get_visible_dialog()
                self.quit()

            when(self, window.lookup_action("export").get_enabled, loaded)

    _App().run([])

    assert result["while_loading"] is False
    assert result["dialog_while_loading"] is None
    assert result["loaded"] is True
    assert isinstance(result["dialog"], Adw.AlertDialog)
