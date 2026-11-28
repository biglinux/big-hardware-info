"""
Bluetooth section renderer.
"""

import gi

gi.require_version("Gtk", "4.0")

from big_hardware_info.linux_hardware import linux_hardware_url
from big_hardware_info.section_fields import copy_text
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer
from big_hardware_info.utils.i18n import _


class BluetoothRenderer(SectionRenderer):
    """Renderer for Bluetooth section."""

    def render(self) -> None:
        """Render Bluetooth devices."""
        bt_data = self.data.get("bluetooth", {})
        devices = bt_data.get("devices", [])

        if not devices:
            self.show_no_data(_("No Bluetooth devices detected"))
            return

        for device in devices:
            self._render_device_card(device)

    def _render_device_card(self, device: dict) -> None:
        """Render a Bluetooth device card."""
        name = device.get("name", _("Unknown Bluetooth Device"))
        vendor = device.get("vendor", "")
        bus_id = device.get("bus_id", "")
        chip_id = device.get("chip_id", "")
        driver = device.get("driver", "")

        # Build hardware info URL
        info_url = linux_hardware_url("usb", chip_id)

        left_items = [
            (_("Vendor"), vendor),
            (_("Chip ID"), chip_id),
        ]

        right_items = [
            (_("Bus ID"), bus_id),
            (_("Driver"), driver),
        ]

        title_widgets = []
        if info_url:
            title_widgets.append(
                ui.flat_button(
                    label_text=_("info"),
                    tooltip=_("View device info on Linux Hardware Database"),
                    on_click=lambda b, u=info_url: self.open_url(u),
                )
            )

        clipboard_text = copy_text(
            name,
            [
                (_("Vendor"), vendor),
                (_("Chip ID"), chip_id),
                (_("Bus ID"), bus_id),
                (_("Driver"), driver),
            ],
        )
        title_widgets.append(
            ui.copy_button(
                on_click=lambda b: self.copy_to_clipboard(clipboard_text, name)
            )
        )

        card = ui.two_column_card(name, left_items, right_items, title_widgets)
        self.container.append(card)
