"""Big Hardware Info application package."""

import logging
import os
import sys
import tempfile

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gio, GLib, Gtk

from big_hardware_info import app_info
from big_hardware_info.collectors import HardwareCollector
from big_hardware_info.config import AppConfig
from big_hardware_info.export import upload_to_filebin, write_html_report
from big_hardware_info.i18n import _
from big_hardware_info.ui import MainWindow

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class BigHardwareInfoApplication(Adw.Application):
    """Application lifecycle, menus, and window management."""

    def __init__(self) -> None:
        super().__init__(
            application_id="br.com.biglinux.bighardwareinfo",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )

        self.window: MainWindow | None = None

        GLib.set_application_name(app_info.NAME)

        self.add_main_option(
            "upload-report",
            0,
            GLib.OptionFlags.NONE,
            GLib.OptionArg.NONE,
            _(
                "Upload the hardware report, without serial numbers, MAC or IP "
                "addresses, to filebin.net and print its link"
            ),
            None,
        )
        self.add_main_option(
            "save-report",
            0,
            GLib.OptionFlags.NONE,
            GLib.OptionArg.FILENAME,
            _(
                "Save the hardware report, without serial numbers, MAC or IP "
                "addresses, to FILE"
            ),
            _("FILE"),
        )

    def do_handle_local_options(self, options: GLib.VariantDict) -> int:
        save_path = options.lookup_value("save-report", GLib.VariantType.new("ay"))
        upload = options.contains("upload-report")
        if save_path is None and not upload:
            return -1
        return run_report_command(
            os.fsdecode(save_path.get_bytestring()) if save_path else None,
            upload,
        )

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        self._setup_actions()

    def do_activate(self) -> None:
        if not self.window:
            self.window = MainWindow(application=self, config=AppConfig())

        self.window.present()

    def _setup_actions(self) -> None:
        for name, accel, handler in (
            ("refresh", ["<Ctrl>r", "F5"], self._on_refresh),
            ("export", ["<Ctrl>s"], self._on_export),
            ("share", ["<Ctrl><Shift>s"], self._on_share),
            ("about", [], self._on_about),
            ("quit", ["<Ctrl>q"], self._on_quit),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", handler)
            self.add_action(action)
            if accel:
                self.set_accels_for_action(f"app.{name}", accel)

    def _on_refresh(
        self, _action: Gio.SimpleAction, _param: GLib.Variant | None
    ) -> None:
        if self.window:
            self.window._refresh_data()

    def _on_export(
        self, _action: Gio.SimpleAction, _param: GLib.Variant | None
    ) -> None:
        if self.window:
            self.window._on_export_clicked(None)

    def _on_share(self, _action: Gio.SimpleAction, _param: GLib.Variant | None) -> None:
        if self.window:
            self.window._on_share_clicked(None)

    def _on_about(self, _action: Gio.SimpleAction, _param: GLib.Variant | None) -> None:
        dialog = Adw.AboutDialog.new()
        dialog.set_application_name(app_info.NAME)
        dialog.set_version(app_info.VERSION)
        dialog.set_developer_name(app_info.DEVELOPER)
        dialog.set_license_type(Gtk.License.GPL_3_0)
        dialog.set_comments(
            _(
                "View detailed hardware information and share diagnostic reports.\n\n"
                "Collect comprehensive system data including CPU, GPU, memory, "
                "storage, network, and more. Export reports to HTML or share online."
            )
        )
        dialog.set_website(app_info.DEVELOPER_URL)
        dialog.set_issue_url("https://github.com/biglinux/big-hardware-info/issues")
        dialog.set_application_icon("big-hardware-info")

        dialog.set_developers([f"{app_info.DEVELOPER} {app_info.DEVELOPER_URL}"])
        dialog.set_designers([app_info.DEVELOPER])

        dialog.add_credit_section(
            _("Special Thanks"),
            [
                "inxi developers",
                "GTK/libadwaita team",
            ],
        )

        dialog.set_copyright("© 2024-2025 BigLinux")

        dialog.set_release_notes(
            _(
                "<p>Big Hardware Info {version} - Complete Rewrite:</p>"
                "<ul>"
                "<li>Comprehensive hardware detection</li>"
                "<li>Export to HTML with modern design</li>"
                "<li>Online sharing via filebin.net</li>"
                "<li>Syntax highlighting for system files</li>"
                "<li>USB/PCIe device distinction</li>"
                "</ul>"
            ).format(version=app_info.VERSION)
        )

        dialog.present(self.window)

    def _on_quit(self, _action: Gio.SimpleAction, _param: GLib.Variant | None) -> None:
        self.quit()


def run_report_command(save_path: str | None, upload: bool) -> int:
    """Write the privacy-filtered report to save_path, upload it, or both.

    Prints the upload link alone on stdout; any failure goes to stderr with
    exit status 1, so a caller can show either one as it is.
    """
    # Collector logs on stderr would bury the one message a caller shows.
    logging.disable(logging.CRITICAL)
    try:
        data = HardwareCollector().collect_all(filter_sensitive=True)
        if data.get("inxi_error"):
            print(data["inxi_error"], file=sys.stderr)
            return 1
        with tempfile.TemporaryDirectory() as temp_dir:
            if save_path is None:
                report_path = os.path.join(temp_dir, "big_hardware_info.html")
            else:
                report_path = save_path
            write_html_report(data, Gio.File.new_for_path(report_path))
            if not upload:
                return 0
            uploaded, result = upload_to_filebin(report_path)
    except GLib.Error as err:
        print(err.message, file=sys.stderr)
        return 1
    except Exception as err:  # noqa: BLE001 - escaping a PyGObject vfunc exits 0
        print(err, file=sys.stderr)
        return 1
    print(result, file=sys.stdout if uploaded else sys.stderr)
    return 0 if uploaded else 1


def main() -> int:
    # Started as "python3 -m", the program would be named __main__.py on the
    # accessibility bus and in the window list.
    GLib.set_prgname("big-hardware-info")
    app = BigHardwareInfoApplication()
    return app.run(sys.argv)
