"""
Battery section renderer.
"""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.i18n import _
from big_hardware_info.section_fields import (
    battery,
    battery_charge,
    battery_status,
    charge_level,
)
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer


class BatteryRenderer(SectionRenderer):
    """Renderer for battery section."""

    def render(self) -> None:
        """Render battery information."""
        found = self.data.get("battery", {}).get("batteries", [])
        if not found:
            self.show_no_data(_("No battery detected (Desktop system)"))
            return
        for battery_data in found:
            self._render_battery_card(battery_data)

    def _render_battery_card(self, battery_data: dict) -> None:
        """Render a single battery card."""
        title, left, right = battery(battery_data)
        status_text, status_style = battery_status(battery_data.get("status", ""))
        widgets = [ui.badge(status_text, status_style)] if status_text else []
        card = ui.card()
        card.append(ui.card_title(title, *widgets))

        charge = battery_charge(battery_data)
        if charge > 0:
            bar_row = ui.row(spacing=8)
            bar_row.set_margin_top(4)
            bar_row.set_margin_bottom(4)
            bar = Gtk.ProgressBar()
            bar.set_fraction(charge / 100.0)
            bar.add_css_class("usage-bar")
            bar.add_css_class(charge_level(charge))
            bar.set_hexpand(True)
            bar_row.append(bar)
            bar_row.append(
                ui.label(f"{charge:.0f}%", css_classes=["title-2", "numeric"])
            )
            card.append(bar_row)

        if left or right:
            card.append(ui.columns(left, right, self.spec_widget))
        self.container.append(card)
