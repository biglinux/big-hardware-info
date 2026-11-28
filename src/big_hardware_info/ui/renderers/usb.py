"""USB section renderer."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.linux_hardware import linux_hardware_url
from big_hardware_info.section_fields import (
    copy_text,
    is_system_usb,
    lsusb_device,
    usb_device,
)
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer
from big_hardware_info.utils.i18n import _, ngettext


class UsbRenderer(SectionRenderer):
    def render(self) -> None:
        usb_inxi = self.data.get("usb_inxi", {})
        lsusb_devices = self.data.get("usb", {}).get("devices", [])
        if usb_inxi.get("devices") or usb_inxi.get("hubs"):
            self._render_inxi(usb_inxi)
        elif lsusb_devices:
            self._render_lsusb(lsusb_devices)
        else:
            self.show_no_data(_("No USB devices found"))

    def _render_inxi(self, data: dict) -> None:
        devices, hubs = data.get("devices", []), data.get("hubs", [])
        if devices:
            self.section_title(_("Connected Devices"))
        for device in devices:
            name, left, right = usb_device(device)
            self.container.append(
                self.device_card(
                    name,
                    left,
                    right,
                    "usb",
                    device.get("chip_id", ""),
                    title_class="hero-title",
                )
            )
        if hubs:
            self._render_hubs(hubs)

    def _render_hubs(self, hubs: list[dict]) -> None:
        rows = ui.box(vertical=True, spacing=8)
        rows.set_margin_top(8)
        for index, hub in enumerate(hubs):
            if index:
                rows.append(ui.separator(margins=(4, 4)))
            name, left, right = usb_device(hub)
            details = []
            ports = str(hub.get("ports", ""))
            if ports.isdigit():
                details.append(
                    ngettext("{count} port", "{count} ports", int(ports)).format(
                        count=int(ports)
                    )
                )
            details += [str(hub[key]) for key in ("speed", "mode") if hub.get(key)]
            rows.append(
                ui.compact_device_row(
                    "network-server-symbolic",
                    name,
                    details,
                    on_copy=lambda n=name, f=left + right: self.copy_to_clipboard(
                        copy_text(n, f), n
                    ),
                    info_url=linux_hardware_url("usb", hub.get("chip_id", "")),
                    open_url=self.open_url,
                )
            )
        expander = Gtk.Expander(label=_("USB Hubs & Controllers") + f" ({len(hubs)})")
        expander.add_css_class("card")
        expander.set_margin_top(16)
        expander.set_child(rows)
        self.container.append(expander)

    def _render_lsusb(self, devices: list[dict]) -> None:
        regular = [device for device in devices if not is_system_usb(device)]
        system = [device for device in devices if is_system_usb(device)]
        if regular:
            self.section_title(_("Connected Devices"))
        for device in regular:
            self.container.append(self._lsusb_card(device))
        if system:
            cards = ui.box(vertical=True, spacing=8)
            cards.set_margin_top(8)
            for device in system:
                cards.append(self._lsusb_card(device))
            expander = Gtk.Expander(
                label=ngettext(
                    "System USB Controllers ({count} device)",
                    "System USB Controllers ({count} devices)",
                    len(system),
                ).format(count=len(system))
            )
            expander.add_css_class("card")
            expander.set_margin_top(16)
            expander.set_child(cards)
            self.container.append(expander)

    def _lsusb_card(self, device: dict) -> Gtk.Box:
        name, left, right = lsusb_device(device)
        chip_id = device.get("id") or device.get("chip_id", "")
        return self.device_card(
            name, left, right, "usb", chip_id, title_class="hero-title"
        )
