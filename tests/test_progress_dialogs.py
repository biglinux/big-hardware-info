"""Long actions show a progress dialog while they run."""

from __future__ import annotations

import time

import pytest

pytestmark = pytest.mark.gtk


def _run_app(activate) -> None:
    import gi

    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio

    class _App(Adw.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id="test.biglinux.bhi.progress",
                flags=Gio.ApplicationFlags.FLAGS_NONE,
            )

        def do_activate(self) -> None:
            window = Adw.ApplicationWindow(application=self)
            window.present()
            activate(self, window)

    _App().run([])


def test_admin_collection_shows_progress(monkeypatch: pytest.MonkeyPatch) -> None:
    from gi.repository import GLib, Gtk

    from big_hardware_info.ui import admin_data

    def slow_collection():
        time.sleep(0.6)
        return admin_data.RootCollection.DONE, {"machine": {"uuid": "x"}}

    monkeypatch.setattr(admin_data, "collect_root_data", slow_collection)
    monkeypatch.setattr(admin_data.os, "access", lambda *_: True)
    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        controller = admin_data.AdminDataController(
            window, on_complete=lambda data: seen.setdefault("data", data)
        )
        controller.collect(Gtk.Button())

        def during() -> bool:
            dialog = window.get_visible_dialog()
            seen["during"] = dialog.get_heading() if dialog else None
            return False

        def after() -> bool:
            seen["after"] = window.get_visible_dialog()
            app.quit()
            return False

        GLib.timeout_add(250, during)
        GLib.timeout_add(1800, after)

    _run_app(activate)
    assert seen["during"] == admin_data._("Collecting Administrator Data")
    assert seen["after"] is None
    assert seen["data"] == {"machine": {"uuid": "x"}}


def test_export_shows_progress(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from gi.repository import Gio, GLib

    from big_hardware_info.ui import dialogs

    def slow_data(window, filter_sensitive):
        time.sleep(0.6)
        return {"cpu": {"model": "CPU"}}

    monkeypatch.setattr(dialogs, "_resolve_export_data", slow_data)
    target = tmp_path / "report.html"
    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        window.hardware_data = {}
        dialogs.export_to_html(window, Gio.File.new_for_path(str(target)))

        def during() -> bool:
            seen["during"] = window.get_visible_dialog().get_heading()
            return False

        def after() -> bool:
            seen["after"] = window.get_visible_dialog().get_heading()
            app.quit()
            return False

        GLib.timeout_add(250, during)
        GLib.timeout_add(2000, after)

    _run_app(activate)
    assert seen["during"] == dialogs._("Exporting Report")
    assert seen["after"] == dialogs._("Report Exported")
    assert target.exists()


def test_export_cancel_keeps_file(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from gi.repository import Gio, GLib

    from big_hardware_info.export import html_generator
    from big_hardware_info.ui import dialogs

    def slow_generate(self) -> str:
        time.sleep(0.6)
        return "<html>new</html>"

    monkeypatch.setattr(dialogs, "_resolve_export_data", lambda *_: {})
    monkeypatch.setattr(html_generator.HtmlGenerator, "generate", slow_generate)
    target = tmp_path / "report.html"
    target.write_text("old", encoding="utf-8")
    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        dialogs.export_to_html(window, Gio.File.new_for_path(str(target)))

        def cancel() -> bool:
            window.get_visible_dialog().close()
            return False

        def after() -> bool:
            seen["after"] = window.get_visible_dialog()
            app.quit()
            return False

        GLib.timeout_add(250, cancel)
        GLib.timeout_add(1500, after)

    _run_app(activate)
    assert seen["after"] is None
    assert target.read_text(encoding="utf-8") == "old"
    assert [path.name for path in tmp_path.iterdir()] == ["report.html"]


def test_late_cancel_reports_file(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from gi.repository import Gio, GLib

    from big_hardware_info.export import html_generator
    from big_hardware_info.ui import dialogs

    target = tmp_path / "report.html"
    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        def write_then_cancel(data, destination, cancellable=None) -> None:
            target.write_text("<html></html>", encoding="utf-8")
            # Cancel lands after the file is replaced, before the result is shown.
            GLib.idle_add(lambda: window.get_visible_dialog().close())
            time.sleep(0.3)

        monkeypatch.setattr(html_generator, "write_html_report", write_then_cancel)
        dialogs.export_to_html(window, Gio.File.new_for_path(str(target)))

        def after() -> bool:
            dialog = window.get_visible_dialog()
            seen["after"] = dialog.get_heading() if dialog else None
            app.quit()
            return False

        GLib.timeout_add(1500, after)

    monkeypatch.setattr(dialogs, "_resolve_export_data", lambda *_: {})
    _run_app(activate)
    assert seen["after"] == dialogs._("Report Exported")
