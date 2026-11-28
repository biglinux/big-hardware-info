"""
Memory Section View for Hardware Reporter.

Renders detailed memory/RAM information following GNOME HIG guidelines.
"""

from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.section_fields import copy_text, memory_array, memory_module
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.views.base import HardwareSectionView
from big_hardware_info.utils.i18n import _


class MemorySectionView(HardwareSectionView):
    """
    View component for displaying memory information.

    Displays:
    - Usage hero card with total memory and usage bar
    - Memory modules (RAM sticks) details
    - Swap/ZRAM section with usage
    - Raw output (collapsible)
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._disk_data: dict[str, Any] = {}

    def set_disk_data(self, disk_data: dict[str, Any]) -> None:
        """
        Set disk data for swap information.

        Args:
            disk_data: Disk hardware data containing swap entries.
        """
        self._disk_data = disk_data or {}

    def render(self, data: dict[str, Any]) -> None:
        """
        Render memory information.

        Args:
            data: Memory hardware data dictionary.
        """
        self.clear()

        if not data:
            self.show_no_data(_("No memory information available"))
            return

        # Render sections
        self._render_hero_card(data)
        self._render_modules(data)
        self._render_swap_section()

    def _render_hero_card(self, data: dict[str, Any]) -> None:
        """Render the main memory usage hero card."""
        hero_card = self.create_hero_card()

        # Header with icon
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        icon = ui.icon("memory-symbolic", 32)
        icon.add_css_class("accent")
        header.append(icon)

        total = data.get("total", "Unknown")
        title = Gtk.Label(label=_("Total Memory:") + " " + str(total))
        title.add_css_class("hero-title")
        title.set_hexpand(True)
        title.set_halign(Gtk.Align.START)
        header.append(title)

        # Copy button for memory info
        copy_btn = Gtk.Button()
        copy_btn.set_icon_name("edit-copy-symbolic")
        copy_btn.add_css_class("flat")
        copy_btn.set_tooltip_text(_("Copy memory info"))
        copy_btn.set_valign(Gtk.Align.CENTER)
        copy_btn.connect("clicked", lambda b, d=data: self._copy_memory_data(d))
        header.append(copy_btn)

        hero_card.append(header)

        # Usage bar
        used_percent = data.get("used_percent", 0)
        if isinstance(used_percent, (int, float)) and used_percent > 0:
            bar_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

            # Labels row
            usage_labels = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            usage_labels.set_hexpand(True)

            used = data.get("used", "")
            used_clean = self.clean_percentage_string(used)

            used_label = Gtk.Label(label=_("Used:") + " " + str(used_clean))
            used_label.add_css_class("info-value")
            used_label.set_halign(Gtk.Align.START)
            usage_labels.append(used_label)

            bar_container.append(usage_labels)

            # Progress bar
            bar = Gtk.ProgressBar()
            bar.set_fraction(used_percent / 100.0)
            bar.add_css_class("usage-bar")
            if used_percent > 90:
                bar.add_css_class("error")
            elif used_percent > 70:
                bar.add_css_class("warning")
            else:
                bar.add_css_class("success")
            bar_container.append(bar)

            # Percentage label
            percent_label = Gtk.Label(label=f"{used_percent:.1f}% " + _("used"))
            percent_label.add_css_class("info-label")
            percent_label.set_halign(Gtk.Align.END)
            bar_container.append(percent_label)

            hero_card.append(bar_container)

        array = memory_array(data)
        if array:
            sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            sep.set_margin_top(12)
            sep.set_margin_bottom(12)
            hero_card.append(sep)
            middle = (len(array) + 1) // 2
            hero_card.append(ui.columns(array[:middle], array[middle:]))

        self.append(hero_card)

    def _render_modules(self, data: dict[str, Any]) -> None:
        """Render memory modules (RAM sticks) section in a collapsible expander."""
        modules = data.get("modules", [])

        if not modules:
            return

        # Create expander for modules
        modules_count = len(modules)
        expander = Gtk.Expander(label=_("Memory Modules") + f" ({modules_count})")
        expander.add_css_class("card")

        # Content container
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        content.set_margin_top(8)

        # Each module in a card inside the expander
        for module in modules:
            slot_card = self._create_module_card(module)
            content.append(slot_card)

        expander.set_child(content)
        self.append(expander)

    def _create_module_card(self, module: dict[str, Any]) -> Gtk.Box:
        """
        Create a card for a memory module.

        Args:
            module: Memory module data dictionary.

        Returns:
            Styled Gtk.Box card.
        """
        slot_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        slot_card.set_hexpand(True)

        # Slot header with chip icon
        slot_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        slot_header.set_margin_bottom(4)

        slot_icon = ui.icon("application-x-firmware-symbolic", 20)
        slot_icon.add_css_class("accent")
        slot_header.append(slot_icon)

        title, fields = memory_module(module)
        slot_header.append(ui.heading(title, selectable=False))
        slot_card.append(slot_header)
        for label, value in fields:
            slot_card.append(self.create_info_row(label, value))

        # Add separator between modules
        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep.set_margin_top(8)
        slot_card.append(sep)

        return slot_card

    def _render_swap_section(self) -> None:
        """Render Swap/ZRAM section from disk data."""
        swap_entries = self._disk_data.get("swap", [])
        swap_kernel = self._disk_data.get("swap_kernel", {})

        if not swap_entries and not swap_kernel:
            return

        # Section title
        title = self.create_section_title(_("Swap / ZRAM"))
        self.append(title)

        # Kernel settings card
        if swap_kernel and any(swap_kernel.values()):
            self._render_swap_kernel_settings(swap_kernel)

        # Swap entries
        for swap in swap_entries:
            self._render_swap_entry(swap)

    def _render_swap_kernel_settings(self, swap_kernel: dict[str, Any]) -> None:
        """Render swap kernel settings card."""
        settings_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        settings_card.add_css_class("card")

        settings_header = Gtk.Label(label=_("Kernel Settings"))
        settings_header.add_css_class("device-title")
        settings_header.set_halign(Gtk.Align.START)
        settings_card.append(settings_header)

        settings_items = [
            (_("Swappiness"), swap_kernel.get("swappiness", "")),
            (_("Cache Pressure"), swap_kernel.get("cache_pressure", "")),
            (_("ZSwap"), swap_kernel.get("zswap", "")),
            (_("Compressor"), swap_kernel.get("compressor", "")),
        ]

        settings_grid = self.create_info_grid(
            settings_items, columns=2, column_spacing=32
        )
        settings_card.append(settings_grid)

        self.append(settings_card)

    def _render_swap_entry(self, swap: dict[str, Any]) -> None:
        """Render a single swap entry card."""
        swap_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        swap_card.add_css_class("card")

        # Header
        swap_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)

        # Icon based on type
        swap_type = swap.get("type", "").lower()
        icon_name = (
            "drive-harddisk-solidstate-symbolic"
            if "zram" in swap_type
            else "drive-harddisk-symbolic"
        )

        swap_icon = ui.icon(icon_name, 24)
        swap_icon.add_css_class("accent")
        swap_header.append(swap_icon)

        # Title
        swap_id = swap.get("id", "Swap")
        swap_type_display = swap.get("type", "").upper()
        swap_title = Gtk.Label(label=f"{swap_id} ({swap_type_display})")
        swap_title.add_css_class("device-title")
        swap_header.append(swap_title)

        # Size badge
        swap_size = swap.get("size", "")
        if swap_size:
            size_badge = Gtk.Label(label=swap_size)
            size_badge.add_css_class("device-badge")
            size_badge.set_halign(Gtk.Align.END)
            size_badge.set_hexpand(True)
            swap_header.append(size_badge)

        swap_card.append(swap_header)

        # Usage bar
        used_percent = swap.get("used_percent", 0)
        if isinstance(used_percent, (int, float)):
            bar_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

            bar = Gtk.ProgressBar()
            bar.set_fraction(used_percent / 100.0 if used_percent > 0 else 0)
            bar.add_css_class("usage-bar")
            if used_percent > 80:
                bar.add_css_class("error")
            elif used_percent > 50:
                bar.add_css_class("warning")
            else:
                bar.add_css_class("success")
            bar_container.append(bar)

            # Usage info - clean percentage
            used_str = swap.get("used", "")
            used_clean = self.clean_percentage_string(used_str)
            usage_label = Gtk.Label(
                label=_("Used:") + " " + used_clean + f" ({used_percent:.1f}%)"
            )
            usage_label.add_css_class("info-label")
            usage_label.set_halign(Gtk.Align.END)
            bar_container.append(usage_label)

            swap_card.append(bar_container)

        # Details
        details = []
        if swap.get("priority"):
            details.append(_("Priority:") + " " + str(swap["priority"]))
        if swap.get("comp"):
            details.append(_("Compression:") + " " + str(swap["comp"]))
        if swap.get("dev"):
            details.append(_("Device:") + " " + str(swap["dev"]))

        if details:
            detail_label = Gtk.Label(label=" | ".join(details))
            detail_label.add_css_class("device-subtitle")
            detail_label.set_halign(Gtk.Align.START)
            swap_card.append(detail_label)

        self.append(swap_card)

    def _copy_memory_data(self, data: dict[str, Any]) -> None:
        """Copy memory data to clipboard as readable text."""
        percent = data.get("used_percent")
        fields = [
            (_("Total"), data.get("total", "")),
            (_("Used"), self.clean_percentage_string(data.get("used", ""))),
            (
                _("Usage"),
                f"{percent:.1f}%" if isinstance(percent, (int, float)) else "",
            ),
        ] + memory_array(data)
        self._copy_text_callback(copy_text(_("Memory"), fields), "")
