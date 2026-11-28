"""Base class and shared widget factories for hardware section views."""

from collections.abc import Callable
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.linux_hardware import linux_hardware_url
from big_hardware_info.section_fields import copy_text, database_kind
from big_hardware_info.ui import builders as ui


class HardwareSectionView(Gtk.Box):
    """Base class for hardware section views (subclasses override ``render``)."""

    def __init__(
        self, copy_text_callback: Callable[[str], None], **kwargs: Any
    ) -> None:
        """copy_text_callback(text) puts text on the clipboard."""
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, **kwargs)
        self._copy_text_callback = copy_text_callback

    def render(self, data: dict[str, Any]) -> None:
        raise NotImplementedError("Subclasses must implement render() method")

    def clear(self) -> None:
        child = self.get_first_child()
        while child:
            next_child = child.get_next_sibling()
            self.remove(child)
            child = next_child

    def device_card(
        self,
        name: str,
        left: list[tuple[str, str]],
        right: list[tuple[str, str]],
        device: dict[str, Any],
        open_url: Callable[[str], None] | None,
        *badges: Gtk.Widget,
    ) -> Gtk.Box:
        """A device card: title, badges, info and copy buttons, two columns."""
        return ui.device_card(
            name,
            left,
            right,
            on_copy=lambda: self._copy_text_callback(copy_text(name, left + right)),
            info_url=linux_hardware_url(
                database_kind(device), device.get("chip_id", "")
            ),
            open_url=open_url,
            badges=badges,
        )

    def create_section_title(self, title: str) -> Gtk.Label:
        label = Gtk.Label(label=title)
        label.add_css_class("section-title")
        label.set_halign(Gtk.Align.START)
        return label

    def create_info_row(self, label: str, value: str) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.add_css_class("info-row")

        label_widget = Gtk.Label(label=label)
        label_widget.add_css_class("dim-label")
        label_widget.set_halign(Gtk.Align.START)
        label_widget.set_width_chars(15)
        label_widget.set_xalign(0)
        row.append(label_widget)

        value_widget = Gtk.Label(label=value)
        value_widget.set_halign(Gtk.Align.END)
        value_widget.set_hexpand(True)
        value_widget.set_wrap(True)
        value_widget.set_xalign(1)
        value_widget.set_selectable(True)
        row.append(value_widget)

        return row

    def create_info_grid(
        self,
        items: list[tuple[str, Any]],
        columns: int = 2,
        row_spacing: int = 6,
        column_spacing: int = 48,
    ) -> Gtk.Grid:
        grid = Gtk.Grid()
        grid.set_row_spacing(row_spacing)
        grid.set_column_spacing(column_spacing)

        row = 0
        col = 0

        for label, value in items:
            if not value or value in ("N/A", "Unknown", "?", ""):
                continue

            label_widget = Gtk.Label(label=label)
            label_widget.add_css_class("info-label")
            label_widget.set_halign(Gtk.Align.START)
            label_widget.set_width_chars(14)
            label_widget.set_xalign(0)
            grid.attach(label_widget, col * 2, row, 1, 1)

            value_widget = Gtk.Label(label=str(value))
            value_widget.add_css_class("info-value")
            value_widget.set_halign(Gtk.Align.START)
            value_widget.set_selectable(True)
            value_widget.set_wrap(True)
            value_widget.set_xalign(0)
            value_widget.set_margin_end(16)
            grid.attach(value_widget, col * 2 + 1, row, 1, 1)

            col += 1
            if col >= columns:
                col = 0
                row += 1

        return grid

    def show_no_data(self, message: str) -> None:
        self.append(ui.no_data_label(message))
