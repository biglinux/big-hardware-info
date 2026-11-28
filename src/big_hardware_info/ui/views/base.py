"""Base class and shared widget factories for hardware section views."""

import re
from collections.abc import Callable
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.linux_hardware import linux_hardware_url
from big_hardware_info.section_fields import copy_text, database_kind
from big_hardware_info.ui import builders as ui
from big_hardware_info.utils.i18n import _


class HardwareSectionView(Gtk.Box):
    """Base class for hardware section views (subclasses override ``render``)."""

    def __init__(
        self, copy_text_callback: Callable[[str, str], None], **kwargs: Any
    ) -> None:
        """copy_text_callback(text, title) copies and confirms, as MainWindow does."""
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
        buttons = list(badges)
        info_url = linux_hardware_url(database_kind(device), device.get("chip_id", ""))
        if info_url and open_url:
            buttons.append(ui.info_button(info_url, open_url))
        buttons.append(
            ui.copy_button(
                tooltip=_("Copy device info"),
                on_click=lambda _button: self._copy_text_callback(
                    copy_text(name, left + right), ""
                ),
            )
        )
        card = ui.card()
        card.append(ui.card_title(name, *buttons, css_class="title-4"))
        card.append(ui.columns(left, right))
        return card

    def create_section_title(self, title: str) -> Gtk.Label:
        label = Gtk.Label(label=title)
        label.add_css_class("section-title")
        label.set_halign(Gtk.Align.START)
        return label

    def create_hero_card(self) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        card.add_css_class("card")
        card.add_css_class("hero-card")
        return card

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

    def create_flow_box(
        self,
        homogeneous: bool = True,
        max_per_line: int = 4,
        min_per_line: int = 2,
        row_spacing: int = 12,
        column_spacing: int = 12,
    ) -> Gtk.FlowBox:
        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_homogeneous(homogeneous)
        flow.set_max_children_per_line(max_per_line)
        flow.set_min_children_per_line(min_per_line)
        flow.set_row_spacing(row_spacing)
        flow.set_column_spacing(column_spacing)
        return flow

    def _create_spec_item(self, label: str, value: str) -> Gtk.Box:
        """Spec item: small dim caption above bold heading value."""
        item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

        label_w = Gtk.Label(label=label)
        label_w.add_css_class("dim-label")
        label_w.add_css_class("caption")
        label_w.set_halign(Gtk.Align.START)
        item.append(label_w)

        value_w = Gtk.Label(label=str(value))
        value_w.add_css_class("heading")
        value_w.set_halign(Gtk.Align.START)
        value_w.set_selectable(True)
        item.append(value_w)

        return item

    def show_no_data(self, message: str | None = None) -> None:
        if message is None:
            message = _("No data available")
        label = Gtk.Label(label=message)
        label.add_css_class("dim-label")
        label.set_margin_top(32)
        label.set_margin_bottom(32)
        self.append(label)

    def clean_percentage_string(self, value: str) -> str:
        if isinstance(value, str) and "(" in value:
            return re.sub(r"\s*\([0-9.]+%\)", "", value).strip()
        return value
