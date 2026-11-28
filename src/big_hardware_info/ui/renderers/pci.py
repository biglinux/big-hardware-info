"""
PCI section renderer.
"""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.i18n import _, labeled, ngettext
from big_hardware_info.linux_hardware import linux_hardware_url
from big_hardware_info.section_fields import (
    copy_text,
    is_pci_infrastructure,
    pci_device,
    pci_inxi_lookup,
)
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer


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

        if important_devices:
            self.section_title(_("Hardware Devices"))
        for device in important_devices:
            fields = pci_device(device, inxi_lookup.get(device.get("slot", ""), {}))
            self.container.append(
                self.device_card(
                    fields.name,
                    fields.left,
                    fields.right,
                    "pci",
                    fields.chip_id,
                    title_class="hero-title",
                )
            )

        if infrastructure_devices:
            self._render_infrastructure_expander(infrastructure_devices, inxi_lookup)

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

        rows = ui.box(vertical=True, spacing=8)
        rows.set_margin_top(8)
        for index, device in enumerate(devices):
            if index:
                rows.append(ui.separator(margins=(4, 4)))
            fields = pci_device(device, inxi_lookup.get(device.get("slot", ""), {}))
            details = [device.get("category", "")]
            details += [
                f"{labeled(label)} {value}" for label, value in fields.right[:2]
            ]
            rows.append(
                ui.compact_device_row(
                    "drive-multidisk-symbolic",
                    fields.name,
                    [detail for detail in details if detail],
                    on_copy=lambda f=fields: self.copy_to_clipboard(
                        copy_text(f.name, f.left + f.right)
                    ),
                    info_url=linux_hardware_url("pci", fields.chip_id),
                    open_url=self.open_url,
                )
            )
        expander.set_child(rows)
        self.container.append(expander)
