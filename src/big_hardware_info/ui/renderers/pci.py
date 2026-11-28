"""
PCI section renderer.
"""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.linux_hardware import linux_hardware_url
from big_hardware_info.section_fields import (
    is_pci_infrastructure,
    pci_device,
    pci_inxi_lookup,
)
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer
from big_hardware_info.utils.i18n import _, ngettext


class PciRenderer(SectionRenderer):
    """Renderer for PCI devices section."""

    def render(self) -> None:
        """Render PCI devices."""
        inxi_lookup = pci_inxi_lookup(self.data)
        devices = self.data.get("pci", {}).get("devices", [])

        if not devices:
            self.show_no_data(_("No PCI devices detected"))
            return

        important_devices = [d for d in devices if not is_pci_infrastructure(d)]
        infrastructure_devices = [d for d in devices if is_pci_infrastructure(d)]

        # Hardware Devices Section
        if important_devices:
            self._add_section_title(_("Hardware Devices"))
            for device in important_devices:
                self._render_device_card(device, inxi_lookup)

        # Infrastructure Devices (collapsible)
        if infrastructure_devices:
            self._render_infrastructure_expander(infrastructure_devices, inxi_lookup)

    def _add_section_title(self, title: str) -> None:
        """Add a section title."""
        lbl = Gtk.Label(label=title)
        lbl.add_css_class("title-4")
        lbl.set_halign(Gtk.Align.START)
        lbl.set_margin_top(12)
        lbl.set_margin_bottom(8)
        self.container.append(lbl)

    def _render_device_card(self, device: dict, inxi_lookup: dict) -> None:
        """Render a PCI device card."""
        fields = pci_device(device, inxi_lookup.get(device.get("slot", ""), {}))
        name = fields.name
        info_url = linux_hardware_url("pci", fields.chip_id)

        card = ui.hero_card()

        # Title row
        title_row = ui.row(spacing=12)

        title_lbl = ui.label(
            name,
            css_classes=["hero-title"],
            halign=Gtk.Align.START,
            wrap=True,
            hexpand=True,
        )
        title_lbl.set_xalign(0)
        title_row.append(title_lbl)

        # Info button
        if info_url:
            info_btn = ui.flat_button(
                label_text=_("info"),
                tooltip=_("View device info on Linux Hardware Database"),
                on_click=lambda b, u=info_url: self.open_url(u),
            )
            info_btn.set_valign(Gtk.Align.CENTER)
            title_row.append(info_btn)

        # Copy button
        copy_text = self.format_copy_text(name, fields.left + fields.right)
        title_row.append(
            ui.copy_button(on_click=lambda b: self.copy_to_clipboard(copy_text, name))
        )

        card.append(title_row)

        if fields.left or fields.right:
            card.append(self._render_columns(fields.left, fields.right))

        self.container.append(card)

    def _render_infrastructure_expander(
        self, devices: list[dict], inxi_lookup: dict
    ) -> None:
        """Render infrastructure devices in an expandable section."""
        expander = Gtk.Expander()
        expander.set_label(
            ngettext(
                "System Controllers & Bridges ({count} device)",
                "System Controllers & Bridges ({count} devices)",
                len(devices),
            ).format(count=len(devices))
        )
        expander.add_css_class("card")
        expander.set_margin_top(16)

        box = ui.box(vertical=True, spacing=8)
        box.set_margin_top(8)

        for i, device in enumerate(devices):
            self._render_infrastructure_row(box, device, inxi_lookup)

            if i < len(devices) - 1:
                box.append(ui.separator(margins=(4, 4)))

        expander.set_child(box)
        self.container.append(expander)

    def _render_infrastructure_row(
        self, container: Gtk.Box, device: dict, inxi_lookup: dict
    ) -> None:
        """Render a single infrastructure device row."""
        slot = device.get("slot", "")
        fields = pci_device(device, inxi_lookup.get(slot, {}))
        name = fields.name
        category = device.get("category", "")
        class_id = device.get("class_id", "")
        full_id = fields.chip_id
        info_url = linux_hardware_url("pci", full_id)

        row = ui.row(spacing=12)

        icon = ui.icon("drive-multidisk-symbolic", 20)
        icon.add_css_class("dim-label")
        row.append(icon)

        info_box = ui.box(vertical=True, spacing=2)
        info_box.set_hexpand(True)

        name_lbl = ui.heading(name)
        name_lbl.set_halign(Gtk.Align.START)
        name_lbl.set_wrap(True)
        name_lbl.set_xalign(0)
        info_box.append(name_lbl)

        details = []
        if category:
            details.append(category)
        if slot:
            details.append(_("Bus: %s") % slot)
        if class_id:
            details.append(_("Class: %s") % class_id)
        if full_id:
            details.append(f"ID: {full_id}")

        if details:
            detail_lbl = ui.label(
                " • ".join(details),
                css_classes=["dim-label", "caption"],
                halign=Gtk.Align.START,
                wrap=True,
            )
            detail_lbl.set_xalign(0)
            info_box.append(detail_lbl)

        row.append(info_box)

        # Copy button
        copy_text = self.format_copy_text(name, fields.left + fields.right)
        row.append(
            ui.copy_button(on_click=lambda b: self.copy_to_clipboard(copy_text, name))
        )

        # Info button
        if info_url:
            row.append(
                ui.flat_button(
                    label_text=_("info"),
                    tooltip=_("View device info on Linux Hardware Database"),
                    on_click=lambda b, u=info_url: self.open_url(u),
                )
            )

        container.append(row)

    def _render_columns(self, left: list, right: list) -> Gtk.Box:
        """Render two-column layout."""
        columns = ui.row(spacing=0)

        left_col = ui.box(vertical=True, spacing=8)
        left_col.set_hexpand(True)
        for label, value in left:
            left_col.append(ui.spec_item(label, value))
        columns.append(left_col)

        if right:
            sep = ui.separator(vertical=True)
            sep.set_margin_start(24)
            sep.set_margin_end(24)
            columns.append(sep)

            right_col = ui.box(vertical=True, spacing=8)
            right_col.set_hexpand(True)
            for label, value in right:
                right_col.append(ui.spec_item(label, value))
            columns.append(right_col)

        return columns
