"""Graphics section: one card per GPU, the monitors and the graphics stack."""

from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.linux_hardware import linux_hardware_url
from big_hardware_info.section_fields import (
    copy_text,
    gpu_device,
    graphics_stack,
    monitor,
)
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.views.base import HardwareSectionView
from big_hardware_info.utils.i18n import _


class GpuSectionView(HardwareSectionView):
    def __init__(self, open_url_callback=None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._open_url_callback = open_url_callback

    def render(self, data: dict[str, Any]) -> None:
        self.clear()
        if not data:
            self.show_no_data(_("No GPU information available"))
            return

        devices = data.get("devices", [])
        if not devices:
            self.show_no_data(_("No GPU devices found"))
        for device in devices:
            self.append(self._gpu_card(device, data))

        monitors = data.get("monitors", [])
        if monitors:
            self.append(self.create_section_title(_("Monitors")))
            for monitor_data in monitors:
                self.append(self._monitor_card(monitor_data))

        sections = graphics_stack(data)
        if sections:
            self.append(self._graphics_stack_expander(sections))

    def _gpu_card(self, device: dict[str, Any], data: dict[str, Any]) -> Gtk.Box:
        card = self.create_hero_card()
        name = device.get("name", _("Unknown GPU"))
        left, right = gpu_device(device, data)
        buttons = [self._copy_button(name, left + right)]
        info_url = linux_hardware_url("pci", device.get("chip_id", ""))
        if info_url and self._open_url_callback:
            buttons.append(ui.info_button(info_url, self._open_url_callback))
        card.append(ui.card_title(name, *buttons))
        card.append(ui.columns(left, right))
        return card

    def _monitor_card(self, monitor_data: dict[str, Any]) -> Gtk.Box:
        name, fields = monitor(monitor_data)
        card = ui.box(vertical=True, spacing=0)
        card.add_css_class("card")
        card.add_css_class("device-card")
        title = ui.card_title(
            name, self._copy_button(name, fields), css_class="device-title"
        )
        title.set_margin_bottom(8)
        card.append(title)
        for label, value in fields:
            card.append(self.create_info_row(label, value))
        return card

    def _graphics_stack_expander(self, sections: list) -> Gtk.Expander:
        content = ui.box(vertical=True, spacing=16)
        content.set_margin_top(8)
        for title, fields in sections:
            section = ui.box(vertical=True, spacing=8)
            section.append(ui.heading(title, selectable=False))
            for label, value in fields:
                section.append(self.create_info_row(label, value))
            content.append(section)
        expander = Gtk.Expander(label=_("Advanced Information"))
        expander.add_css_class("card")
        expander.set_child(content)
        return expander

    def _copy_button(self, name: str, fields: list) -> Gtk.Button:
        return ui.copy_button(
            tooltip=_("Copy device info"),
            on_click=lambda _button: self._copy_text_callback(
                copy_text(name, fields), ""
            ),
        )
