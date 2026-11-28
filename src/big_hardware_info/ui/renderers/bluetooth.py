"""Bluetooth section renderer."""

from big_hardware_info.section_fields import bluetooth_device
from big_hardware_info.ui.renderers.base import SectionRenderer
from big_hardware_info.utils.i18n import _


class BluetoothRenderer(SectionRenderer):
    def render(self) -> None:
        devices = self.data.get("bluetooth", {}).get("devices", [])
        if not devices:
            self.show_no_data(_("No Bluetooth devices detected"))
            return
        for device in devices:
            name, left, right = bluetooth_device(device)
            self.container.append(
                self.device_card(name, left, right, "usb", device.get("chip_id", ""))
            )
