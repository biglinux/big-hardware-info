"""Export, share, and privacy dialogs for the hardware info app."""

import logging
import os
import threading
from datetime import datetime
from typing import Any

import gi

from big_hardware_info.utils.i18n import _

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.admin_data import (
    RootCollection,
    RootCollectionFailed,
    collect_root_data,
    merge_root_data,
)

logger = logging.getLogger(__name__)


def show_privacy_export_dialog(
    window: Adw.ApplicationWindow,
    is_upload: bool = False,
) -> None:
    """Ask whether to include sensitive data, then dispatch export or upload."""
    dialog = Adw.AlertDialog()

    if is_upload:
        dialog.set_heading(_("Share Report Online"))
        dialog.set_body(
            _(
                "Your hardware report will be uploaded to filebin.net, "
                "a public file hosting service.\n\n"
                "The generated link will be publicly accessible for 7 days."
            )
        )
    else:
        dialog.set_heading(_("Export Hardware Report"))
        dialog.set_body(_("Your hardware report will be saved as an HTML file."))

    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    content.set_margin_top(12)

    privacy_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    privacy_box.add_css_class("card")
    privacy_box.set_margin_start(0)
    privacy_box.set_margin_end(0)

    warning_icon = ui.icon("dialog-warning-symbolic", 24)
    warning_icon.add_css_class("warning")
    privacy_box.append(warning_icon)

    privacy_label = Gtk.Label(
        label=_(
            "Sensitive data (serial numbers, MAC addresses) can be included. "
            "For privacy, it's recommended to exclude them when sharing."
        )
    )
    privacy_label.set_wrap(True)
    privacy_label.set_xalign(0)
    privacy_label.add_css_class("caption")
    privacy_box.append(privacy_label)

    content.append(privacy_box)

    switch_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    switch_box.set_margin_top(8)

    switch_label = Gtk.Label(label=_("Include sensitive information"))
    switch_label.set_hexpand(True)
    switch_label.set_xalign(0)
    switch_box.append(switch_label)

    sensitive_switch = Gtk.Switch()
    sensitive_switch.update_property(
        [Gtk.AccessibleProperty.LABEL],
        [switch_label.get_label()],
    )
    sensitive_switch.set_active(False)
    sensitive_switch.set_valign(Gtk.Align.CENTER)
    switch_box.append(sensitive_switch)

    content.append(switch_box)
    dialog.set_extra_child(content)

    if is_upload:
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("share", _("Share"))
        dialog.set_response_appearance("share", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("share")
    else:
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("export", _("Export"))
        dialog.set_response_appearance("export", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("export")

    dialog.set_close_response("cancel")

    def on_response(dlg, response):
        include_sensitive = sensitive_switch.get_active()
        if is_upload and response == "share":
            start_share_upload(window, filter_sensitive=not include_sensitive)
        elif not is_upload and response == "export":
            show_export_file_dialog(window, filter_sensitive=not include_sensitive)

    dialog.connect("response", on_response)
    dialog.present(window)


def show_export_file_dialog(
    window: Adw.ApplicationWindow,
    filter_sensitive: bool = True,
) -> None:
    """Show the HTML save dialog, then export to the chosen file."""

    dialog = Gtk.FileDialog()
    dialog.set_title(_("Export Hardware Report"))
    dialog.set_modal(True)

    timestamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
    dialog.set_initial_name(f"big_hardware_info_{timestamp}.html")

    filter_html = Gtk.FileFilter()
    filter_html.set_name(_("HTML files"))
    filter_html.add_mime_type("text/html")
    filter_html.add_pattern("*.html")

    filters = Gio.ListStore.new(Gtk.FileFilter)
    filters.append(filter_html)
    dialog.set_filters(filters)

    def on_response(dlg: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
        try:
            file = dlg.save_finish(result)
        except GLib.Error as exc:
            if exc.code != Gtk.DialogError.DISMISSED:
                logger.error("Export error: %s", exc)
            return
        if file:
            export_to_html(window, file.get_path(), filter_sensitive=filter_sensitive)

    dialog.save(window, None, on_response)


def start_share_upload(
    window: Adw.ApplicationWindow,
    filter_sensitive: bool = True,
) -> None:
    """Generate, upload, and notify the report via filebin in a worker thread."""

    progress_dialog = ui.progress_dialog(
        _("Uploading Report"),
        _("Generating and uploading your hardware report..."),
        _("Cancel"),
    )

    # Per share: a second share must not reset this one's Cancel.
    cancelled = threading.Event()
    progress_dialog.connect("closed", lambda _dialog: cancelled.set())

    def on_progress_response(dialog: Adw.AlertDialog, response: str) -> None:
        if response == "close":
            cancelled.set()
            dialog.close()

    progress_dialog.connect("response", on_progress_response)
    progress_dialog.present(window)

    def share_in_thread() -> None:
        import tempfile

        timestamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")

        try:
            from big_hardware_info.export.html_generator import write_html_report
            from big_hardware_info.export.uploader import upload_to_filebin

            export_data = _resolve_export_data(window, filter_sensitive)
            if export_data is None:
                GLib.idle_add(_close_progress, progress_dialog, cancelled)
                return
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_file = os.path.join(
                    temp_dir, f"big_hardware_info_{timestamp}.html"
                )
                write_html_report(export_data, temp_file)

                if cancelled.is_set():
                    return

                success, result = upload_to_filebin(temp_file)

            # Once curl ran, the report may be public: show its link even
            # after Cancel, so the person can find and delete it.
            if success or not cancelled.is_set():
                GLib.idle_add(
                    lambda s=success, r=result: _on_share_complete(
                        window, progress_dialog, cancelled, s, r
                    ),
                )

        except RootCollectionFailed as err:
            if not cancelled.is_set():
                GLib.idle_add(
                    lambda msg=str(err): _show_root_failure(
                        window, progress_dialog, cancelled, msg
                    ),
                )
        except Exception as err:
            logger.exception("Share upload failed")
            if not cancelled.is_set():
                error_msg = str(err)
                GLib.idle_add(
                    lambda msg=error_msg: _on_share_complete(
                        window, progress_dialog, cancelled, False, msg
                    ),
                )

    threading.Thread(target=share_in_thread, daemon=True).start()


def _resolve_export_data(
    window: Adw.ApplicationWindow,
    filter_sensitive: bool,
) -> dict[str, Any] | None:
    """Return the data to export: a filtered re-collection, or the root merge.

    Runs in a worker thread. None when the person dismissed the
    administrator prompt, which cancels the export or share.
    """
    if filter_sensitive:
        from big_hardware_info.collectors.inxi_collector import InxiCollector
        from big_hardware_info.collectors.inxi_parser import InxiParser
        from big_hardware_info.utils.ai_context import redact_identifiers

        collector = InxiCollector()
        filtered_inxi = collector.collect(filter_sensitive=True)

        if "data" not in filtered_inxi:
            raise RuntimeError(filtered_inxi["error"])

        parser = InxiParser()
        parsed_filtered = parser.parse_full(
            filtered_inxi["data"], filter_sensitive=True
        )
        export_data = dict(window.hardware_data)
        export_data.update(parsed_filtered)
        return redact_identifiers(export_data)

    outcome, root_data = collect_root_data()
    if outcome is RootCollection.CANCELLED:
        return None
    if outcome is RootCollection.FAILED:
        raise RootCollectionFailed(
            _("Could not collect the data that needs administrator access.")
        )
    return merge_root_data(window.hardware_data, root_data)


def _close_progress(progress_dialog: Adw.AlertDialog, closed: threading.Event) -> bool:
    """Close the share's progress dialog unless the person already did; an idle callback."""
    if not closed.is_set():
        progress_dialog.close()
    return GLib.SOURCE_REMOVE


def _show_root_failure(
    window: Adw.ApplicationWindow,
    progress_dialog: Adw.AlertDialog,
    closed: threading.Event,
    message: str,
) -> None:
    _close_progress(progress_dialog, closed)
    dialog = Adw.AlertDialog()
    dialog.set_heading(_("Nothing Was Shared"))
    dialog.set_body(message)
    dialog.add_response("close", _("Close"))
    dialog.present(window)


def _on_share_complete(
    window: Adw.ApplicationWindow,
    progress_dialog: Adw.AlertDialog,
    closed: threading.Event,
    success: bool,
    result: str,
) -> None:
    _close_progress(progress_dialog, closed)

    if success:
        _show_share_success_dialog(window, result)
    else:
        show_share_error(window, result)


def _show_share_success_dialog(window: Adw.ApplicationWindow, url: str) -> None:
    clipboard = Gdk.Display.get_default().get_clipboard()
    clipboard.set(url)

    dialog = Adw.AlertDialog()
    dialog.set_heading(_("Report Uploaded Successfully"))
    dialog.set_body(
        _("Your report has been uploaded. The link is available for 7 days.")
    )

    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    content.set_margin_top(12)

    url_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    url_box.add_css_class("card")

    url_entry = Gtk.Entry()
    url_entry.set_text(url)
    url_entry.set_editable(False)
    url_entry.set_hexpand(True)
    url_entry.add_css_class("monospace")
    url_box.append(url_entry)

    copy_btn = Gtk.Button(icon_name="edit-copy-symbolic")
    copy_btn.set_tooltip_text(_("Copy URL to clipboard"))
    copy_btn.add_css_class("flat")

    def on_copy_clicked(btn: Gtk.Button) -> None:
        Gdk.Display.get_default().get_clipboard().set(url)
        btn.set_icon_name("emblem-ok-symbolic")
        btn.add_css_class("success")
        GLib.timeout_add(
            1500,
            lambda: (
                btn.set_icon_name("edit-copy-symbolic"),
                btn.remove_css_class("success"),
            ),
        )

    copy_btn.connect("clicked", on_copy_clicked)
    url_box.append(copy_btn)

    content.append(url_box)

    info_label = Gtk.Label(
        label=_("Tip: Click the copy button or select the URL to copy it.")
    )
    info_label.add_css_class("dim-label")
    info_label.add_css_class("caption")
    content.append(info_label)

    dialog.set_extra_child(content)

    dialog.add_response("close", _("Close"))
    dialog.add_response("open", _("Open in Browser"))
    dialog.set_response_appearance("open", Adw.ResponseAppearance.SUGGESTED)
    dialog.set_default_response("close")

    window._shared_url = url

    def on_response(dlg: Adw.AlertDialog, response: str) -> None:
        dlg.close()
        if response == "open" and hasattr(window, "_shared_url"):
            window._open_url(window._shared_url)

    dialog.connect("response", on_response)
    dialog.present(window)


def show_share_error(window: Adw.ApplicationWindow, error_message: str) -> None:
    dialog = Adw.AlertDialog()
    dialog.set_heading(_("Upload Failed"))
    dialog.set_body(_("Could not upload the report:\n\n") + str(error_message))
    dialog.add_response("close", _("Close"))
    dialog.present(window)


def export_to_html(
    window: Adw.ApplicationWindow,
    file_path: str,
    filter_sensitive: bool = True,
) -> None:
    """Generate the HTML report in a worker thread and notify on completion."""
    from big_hardware_info.export.html_generator import write_html_report

    progress = ui.progress_dialog(
        _("Exporting Report"),
        _("Collecting the hardware data and writing the report..."),
        _("Cancel"),
    )
    # Cancel, or closing the dialog, drops the report before it is written.
    cancelled = threading.Event()
    progress.connect("closed", lambda _dialog: cancelled.set())
    progress.present(window)

    def finish(error: str | None) -> bool:
        if not cancelled.is_set():
            cancelled.set()
            progress.close()
            _on_export_complete(window, file_path, error)
        return GLib.SOURCE_REMOVE

    def generate_html() -> None:
        try:
            export_data = _resolve_export_data(window, filter_sensitive)
            if export_data is None or cancelled.is_set():
                GLib.idle_add(_close_progress, progress, cancelled)
                return
            write_html_report(export_data, file_path)
            GLib.idle_add(finish, None)
        except Exception as err:
            logger.exception("Export error")
            GLib.idle_add(finish, str(err))

    threading.Thread(target=generate_html, daemon=True).start()


def _on_export_complete(
    window: Adw.ApplicationWindow,
    file_path: str,
    error: str | None = None,
) -> bool:
    if error:
        dialog = Adw.AlertDialog()
        dialog.set_heading(_("Export Failed"))
        dialog.set_body(_("Could not export the report:\n\n") + str(error))
        dialog.add_response("close", _("Close"))
        dialog.present(window)
        return False

    dialog = Adw.AlertDialog()
    dialog.set_heading(_("Report Exported"))
    dialog.set_body(
        _("Report saved successfully to:\n\n") + os.path.basename(file_path)
    )

    dialog.add_response("close", _("Close"))
    dialog.add_response("open", _("Open in Browser"))
    dialog.set_response_appearance("open", Adw.ResponseAppearance.SUGGESTED)
    dialog.set_default_response("open")
    dialog.set_close_response("close")

    def on_response(dlg: Adw.AlertDialog, response: str) -> None:
        dlg.close()
        if response != "open":
            return
        import subprocess

        try:
            subprocess.Popen(["xdg-open", file_path])
        except OSError as exc:
            logger.error("Failed to open browser: %s", exc)
            error_toast = Adw.Toast.new(_("Failed to open browser"))
            error_toast.set_timeout(3)
            if hasattr(window, "toast_overlay"):
                window.toast_overlay.add_toast(error_toast)

    dialog.connect("response", on_response)
    dialog.present(window)

    return False
