"""
Summary section renderer.
"""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.i18n import _, labeled
from big_hardware_info.section_fields import (
    copy_text,
    memory_usage,
    root_partition_usage,
    system_summary,
)
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer


class SummaryRenderer(SectionRenderer):
    """Renderer for summary/overview section."""

    def render(self) -> None:
        """Render summary section with quick actions and system overview."""
        # Quick Actions row
        actions_row = ui.row(spacing=16)
        actions_row.set_homogeneous(True)
        actions_row.set_margin_bottom(8)

        actions_row.append(
            ui.action_card(
                "document-save-symbolic",
                _("Export Report"),
                _(
                    "Save a complete HTML report of your hardware to share with support or keep for reference."
                ),
                _("Export"),
                lambda b: self.window.activate_action("win.export", None),
            )
        )

        actions_row.append(
            ui.action_card(
                "send-to-symbolic",
                _("Share Online"),
                _(
                    "Upload your hardware report to get a shareable link for forums or support tickets."
                ),
                _("Share"),
                lambda b: self.window.activate_action("win.share", None),
            )
        )

        self.container.append(actions_row)

        overview_row = ui.row(spacing=16)
        overview_row.set_homogeneous(True)
        overview_row.append(self._usage_card())
        overview_row.append(self._system_card())
        self.container.append(overview_row)

    def _usage_card(self) -> Gtk.Box:
        """Memory and root partition usage, each with its bar."""
        usages = (
            (_("Memory RAM"), memory_usage(self.data.get("memory", {}))),
            (
                _("Root Partition"),
                root_partition_usage(self.data.get("disk_usage", {})),
            ),
        )
        copy_fields = []
        for label, usage in usages:
            copy_fields += [(label, usage.name), *usage.fields]
            copy_fields.append((_("Usage"), f"{usage.percent:.1f}%"))
        clipboard_text = copy_text(_("Usage Overview"), copy_fields)

        card = ui.card()
        header = ui.row(spacing=8)
        title = ui.heading(_("Usage Overview"), selectable=False)
        title.set_hexpand(True)
        header.append(title)
        header.append(
            ui.copy_button(on_click=lambda b: self.copy_to_clipboard(clipboard_text))
        )
        card.append(header)
        for index, (label, usage) in enumerate(usages):
            if index:
                card.append(ui.separator())
            name_row = ui.row(spacing=8)
            name_row.append(ui.dim_label(labeled(label)))
            name_row.append(ui.heading(usage.name))
            card.append(name_row)
            details = ui.grid()
            for column, (name, value) in enumerate(usage.fields):
                details.attach(ui.dim_label(name, caption=True), column * 2, 0, 1, 1)
                details.attach(
                    ui.label(value, halign=Gtk.Align.START), column * 2 + 1, 0, 1, 1
                )
            card.append(details)
            if usage.percent > 0:
                card.append(
                    ui.progress_bar(
                        usage.percent / 100.0, f"{labeled(label)} {usage.name}"
                    )
                )
        return card

    def _system_card(self) -> Gtk.Box:
        """Distribution, video, install date and kernel."""
        fields = system_summary(self.data)
        clipboard_text = copy_text(_("System Info"), fields)
        card = ui.card()
        header = ui.row(spacing=8)
        title = ui.heading(_("System Info"), selectable=False)
        title.set_hexpand(True)
        header.append(title)
        header.append(
            ui.copy_button(on_click=lambda b: self.copy_to_clipboard(clipboard_text))
        )
        card.append(header)
        for label, value in fields:
            section = ui.box(vertical=True, spacing=4)
            section.append(ui.dim_label(label, caption=True))
            value_label = ui.heading(value)
            value_label.set_wrap(True)
            value_label.set_xalign(0)
            section.append(value_label)
            card.append(section)
        return card
