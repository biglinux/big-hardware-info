"""
Network section of the window: network device information.
"""

from collections.abc import Callable
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.i18n import _
from big_hardware_info.section_fields import network_device, network_groups
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.views.base import HardwareSectionView


class NetworkSectionView(HardwareSectionView):
    """
    View component for displaying network device information.

    Displays:
    - Network device cards with two-column layout
    - Virtual networks in collapsible section
    - Status badges for connection state
    """

    def __init__(
        self, open_url_callback: Callable[[str], None] | None = None, **kwargs
    ) -> None:
        """Initialize the network section view.

        Args:
            open_url_callback: Callback for opening URLs.
        """
        super().__init__(**kwargs)
        self._open_url_callback = open_url_callback

    def render(self, data: dict[str, Any]) -> None:
        self.clear()
        if not data:
            self.show_no_data(_("No network information available"))
            return
        physical, virtual = network_groups(data)
        if not physical and not virtual:
            self.show_no_data(_("No network devices found"))
            return
        for device in physical:
            self.append(self._network_card(device))
        if virtual:
            content = ui.box(vertical=True, spacing=16)
            content.set_margin_top(12)
            for device in virtual:
                content.append(self._network_card(device))
            expander = ui.expander(
                _("Virtual Networks ({count})").format(count=len(virtual))
            )
            expander.set_child(content)
            self.append(expander)

    def _network_card(self, device: dict[str, Any]) -> Gtk.Box:
        name, left, right = network_device(device)
        badges = []
        state = device.get("state", "")
        if state:
            badges.append(ui.badge(state, "success" if "up" in state.lower() else None))
        return self.device_card(
            name,
            left,
            right,
            device,
            self._open_url_callback,
            *badges,
            item=self._network_field,
        )

    def _network_field(self, label: str, value: str) -> Gtk.Widget:
        """A field; an address gets its own copy button, to paste it alone."""
        field = ui.spec_item(label, value)
        if label not in ("IPv4", "IPv6"):
            return field
        field.set_hexpand(True)
        address = ui.row(spacing=8)
        address.append(field)
        copy = ui.copy_button(
            tooltip=_("Copy {protocol} address").format(protocol=label),
            on_click=lambda _button: self._copy_text_callback(value),
        )
        copy.set_valign(Gtk.Align.CENTER)
        address.append(copy)
        return address
