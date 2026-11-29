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
    import threading

    from gi.repository import Gio, GLib

    from big_hardware_info.export import html_generator
    from big_hardware_info.ui import dialogs

    closed = threading.Event()
    finished = threading.Event()
    write = html_generator.write_html_report

    def generate_after_cancel(self) -> str:
        # The report is generated only once the dialog's Cancel has run.
        assert closed.wait(10)
        return "<html>new</html>"

    def tracked_write(*args) -> None:
        try:
            write(*args)
        finally:
            finished.set()

    monkeypatch.setattr(dialogs, "_resolve_export_data", lambda *_: {})
    monkeypatch.setattr(html_generator.HtmlGenerator, "generate", generate_after_cancel)
    monkeypatch.setattr(html_generator, "write_html_report", tracked_write)
    target = tmp_path / "report.html"
    target.write_text("old", encoding="utf-8")
    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        dialogs.export_to_html(window, Gio.File.new_for_path(str(target)))
        dialog = window.get_visible_dialog()
        # Connected after the export's own handler, so it runs after the cancel.
        dialog.connect("closed", lambda _dialog: closed.set())
        dialog.close()

        def after() -> bool:
            if not finished.is_set():
                return True
            seen["after"] = window.get_visible_dialog()
            app.quit()
            return False

        GLib.timeout_add(50, after)
        GLib.timeout_add_seconds(10, app.quit)

    _run_app(activate)
    assert finished.is_set()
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


def test_cancel_drops_queued_failure() -> None:
    import threading

    from gi.repository import GLib

    from big_hardware_info.ui import builders, dialogs

    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        progress = builders.progress_dialog("Uploading", "", "Cancel")
        closed = threading.Event()
        progress.connect("closed", lambda _dialog: closed.set())
        progress.present(window)
        progress.close()

        def queued_failures() -> bool:
            # The worker queued these before it saw the Cancel.
            dialogs._on_share_complete(window, progress, closed, False, "timeout")
            dialogs._show_root_failure(window, progress, closed, "denied")
            seen["after"] = window.get_visible_dialog()
            app.quit()
            return False

        GLib.timeout_add(100, queued_failures)

    _run_app(activate)
    assert seen["after"] is None
