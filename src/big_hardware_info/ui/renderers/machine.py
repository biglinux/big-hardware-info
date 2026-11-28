"""Machine/Motherboard section renderer."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.section_fields import machine
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer
from big_hardware_info.utils.i18n import _


class MachineRenderer(SectionRenderer):
    def render(self) -> None:
        machine_data = self.data.get("machine", {})
        if not machine_data:
            self.show_no_data(_("No motherboard information available"))
            return
        title, left, right = machine(machine_data)
        card = ui.hero_card()
        card.append(ui.label(title, css_classes=["hero-title"], halign=Gtk.Align.START))
        card.append(ui.columns(left, right, self.spec_widget))
        self.container.append(card)
