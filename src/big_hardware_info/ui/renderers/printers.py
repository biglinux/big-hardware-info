"""
Printers section renderer.
"""

from typing import Dict

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer
from big_hardware_info.utils.i18n import _


def _state_badge(state: str) -> tuple[str, str | None]:
    """Return the badge text and style for a queue state from the collector."""
    if state == "printing":
        return _("Printing"), "warning"
    if state == "disabled":
        return _("Disabled"), None
    return _("Idle"), "success"


class PrintersRenderer(SectionRenderer):
    """Renderer for printers section."""
    
    def render(self) -> None:
        """Render printer information."""
        printer_data = self.data.get("printer", {})
        queues = printer_data.get("queues", [])
        raw = "\n".join(
            text for text in (printer_data.get("printers", ""), printer_data.get("status", "")) if text
        )

        if not queues and not raw:
            self._render_empty_state()
            return

        for printer in queues:
            self._render_printer_card(printer, printer_data.get("default", ""))

        if raw:
            self.window._add_terminal_block(_("Printer Details"), raw)

    def _render_empty_state(self) -> None:
        """Render empty state when no printers found."""
        card = ui.box(vertical=True, spacing=16)
        card.add_css_class("card")
        card.set_valign(Gtk.Align.CENTER)
        card.set_halign(Gtk.Align.CENTER)
        card.set_margin_top(48)
        card.set_margin_bottom(48)
        
        icon = ui.icon("printer-symbolic", 64)
        icon.add_css_class("dim-label")
        card.append(icon)

        msg = ui.title(_("No printers configured"), level=3)
        msg.add_css_class("dim-label")
        card.append(msg)

        hint = ui.label(
            _("Configure printers in System Settings"),
            css_classes=["body", "dim-label"],
        )
        card.append(hint)
        
        self.container.append(card)
    
    def _render_printer_card(self, printer: Dict, default_printer: str) -> None:
        """Render a single printer card."""
        card = ui.row(spacing=16)
        card.add_css_class("card")
        card.add_css_class("device-card")
        
        # Printer icon
        icon = ui.icon("printer-symbolic", 40)
        if printer.get("enabled"):
            icon.add_css_class("accent")
        else:
            icon.add_css_class("dim-label")
        icon.set_valign(Gtk.Align.START)
        card.append(icon)
        
        # Content
        content = ui.box(vertical=True, spacing=8)
        content.set_hexpand(True)
        
        # Header with name and badges
        header = ui.row(spacing=12)
        
        name_lbl = Gtk.Label(label=printer["name"])
        name_lbl.add_css_class("device-title")
        name_lbl.set_halign(Gtk.Align.START)
        name_lbl.set_wrap(True)
        name_lbl.set_xalign(0)
        header.append(name_lbl)
        
        # Default badge
        if printer["name"] == default_printer:
            header.append(ui.badge(_("Default"), "success"))

        header.append(ui.badge(*_state_badge(printer["state"])))
        
        content.append(header)
        card.append(content)
        
        self.container.append(card)
