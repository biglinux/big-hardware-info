"""Long actions show a progress dialog while they run."""

from __future__ import annotations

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


def test_admin_collection_shows_progress(monkeypatch: pytest.MonkeyPatch, when) -> None:
    import threading

    from gi.repository import Gtk

    from big_hardware_info.ui import admin_data

    release = threading.Event()

    def held_collection():
        assert release.wait(10)
        return admin_data.RootCollection.DONE, {"machine": {"uuid": "x"}}

    monkeypatch.setattr(admin_data, "collect_root_data", held_collection)
    monkeypatch.setattr(admin_data.os, "access", lambda *_: True)
    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        controller = admin_data.AdminDataController(
            window, on_complete=lambda data: seen.setdefault("data", data)
        )
        controller.collect(Gtk.Button())

        def during() -> None:
            seen["during"] = window.get_visible_dialog().get_heading()
            release.set()
            when(app, lambda: "data" in seen, after)

        def after() -> None:
            seen["after"] = window.get_visible_dialog()
            app.quit()

        when(app, lambda: window.get_visible_dialog() is not None, during)

    _run_app(activate)
    assert seen["during"] == admin_data._("Collecting Administrator Data")
    assert seen["after"] is None
    assert seen["data"] == {"machine": {"uuid": "x"}}


def test_export_shows_progress(tmp_path, monkeypatch: pytest.MonkeyPatch, when) -> None:
    import threading

    from gi.repository import Gio

    from big_hardware_info.ui import dialogs

    release = threading.Event()

    def held_data(window, filter_sensitive):
        assert release.wait(10)
        return {"cpu": {"model": "CPU"}}

    monkeypatch.setattr(dialogs, "_resolve_export_data", held_data)
    target = tmp_path / "report.html"
    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        window.hardware_data = {}
        dialogs.export_to_html(window, Gio.File.new_for_path(str(target)))
        progress = window.get_visible_dialog()
        seen["during"] = progress.get_heading()
        release.set()

        def after() -> None:
            seen["after"] = window.get_visible_dialog().get_heading()
            app.quit()

        when(app, lambda: window.get_visible_dialog() not in (None, progress), after)

    _run_app(activate)
    assert seen["during"] == dialogs._("Exporting Report")
    assert seen["after"] == dialogs._("Report Exported")
    assert target.exists()


def test_export_cancel_keeps_file(
    tmp_path, monkeypatch: pytest.MonkeyPatch, when
) -> None:
    import threading

    from gi.repository import Gio

    from big_hardware_info.export import html_generator
    from big_hardware_info.ui import dialogs

    entered = threading.Event()
    closed = threading.Event()
    finished = threading.Event()
    write = html_generator.write_html_report

    def generate_after_cancel(self) -> str:
        # Cancel comes while the report is being generated.
        entered.set()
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

        def cancel() -> None:
            dialog.close()
            when(app, finished.is_set, after)

        def after() -> None:
            seen["after"] = window.get_visible_dialog()
            app.quit()

        when(app, entered.is_set, cancel)

    _run_app(activate)
    assert finished.is_set()
    assert seen["after"] is None
    assert target.read_text(encoding="utf-8") == "old"
    assert [path.name for path in tmp_path.iterdir()] == ["report.html"]


def test_late_cancel_reports_file(
    tmp_path, monkeypatch: pytest.MonkeyPatch, when
) -> None:
    import threading

    from gi.repository import Gio, GLib

    from big_hardware_info.export import html_generator
    from big_hardware_info.ui import dialogs

    target = tmp_path / "report.html"
    seen: dict[str, object] = {}

    def activate(app, window) -> None:
        closed = threading.Event()

        def cancel_progress() -> bool:
            progress = window.get_visible_dialog()
            progress.connect("closed", lambda _dialog: closed.set())
            progress.close()
            return GLib.SOURCE_REMOVE

        def write_then_cancel(data, destination, cancellable=None) -> None:
            target.write_text("<html></html>", encoding="utf-8")
            # Cancel lands after the file is replaced and before the result is shown.
            GLib.idle_add(cancel_progress)
            assert closed.wait(10)

        monkeypatch.setattr(html_generator, "write_html_report", write_then_cancel)
        dialogs.export_to_html(window, Gio.File.new_for_path(str(target)))
        progress = window.get_visible_dialog()

        def after() -> None:
            seen["after"] = window.get_visible_dialog().get_heading()
            app.quit()

        when(app, lambda: window.get_visible_dialog() not in (None, progress), after)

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
