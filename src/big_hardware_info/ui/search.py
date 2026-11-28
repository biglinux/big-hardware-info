"""Search functionality for the hardware info application.

This module handles global search across all hardware categories
and displays unified search results.
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import GLib, Gtk

from big_hardware_info.i18n import _, labeled
from big_hardware_info.models.hardware_info import CATEGORIES
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.cards import create_info_card


def _matches(search_text: str, *values) -> bool:
    """Whether search_text occurs in any of the values a result card shows."""
    return any(search_text in str(value).lower() for value in values if value)


def _driver_text(device: dict) -> str:
    driver = device.get("driver", "")
    return _("Driver: %s") % driver if driver else ""


class SearchHandler:
    """Handles search functionality for the main window."""

    def __init__(self, window):
        """Initialize with a reference to the main window.

        Args:
            window: MainWindow instance
        """
        self.window = window
        self._search_timeout_id = None

    @property
    def hardware_data(self):
        return self.window.hardware_data

    @property
    def content_container(self):
        return self.window.content_container

    def on_search_changed(self, entry):
        """Handle search entry changes with debouncing."""
        if self._search_timeout_id:
            GLib.source_remove(self._search_timeout_id)
            self._search_timeout_id = None

        # Schedule debounced search (200ms delay)
        self._search_timeout_id = GLib.timeout_add(
            200, lambda: self._perform_search(entry)
        )

    def _perform_search(self, entry):
        """Perform the actual search after debounce delay."""
        self._search_timeout_id = None
        search_text = entry.get_text().lower().strip()

        if search_text:
            self.show_global_results(search_text)
        else:
            self.window._update_content()

        return False

    def show_global_results(self, search_text: str):
        """Search across all hardware data and show unified results."""
        if not self.hardware_data:
            return

        self.window._clear_content()
        self._append_results_header(_('Search Results for "%s"') % search_text)

        results_found = False
        for cat_id, find_cards in (
            ("cpu", self._cpu_cards),
            ("gpu", self._gpu_cards),
            ("memory", self._memory_cards),
            ("machine", self._machine_cards),
            ("audio", self._audio_cards),
            ("network", self._network_cards),
            ("disk", self._disk_cards),
            ("pci", self._pci_cards),
            ("usb", self._usb_cards),
            ("system", self._system_cards),
        ):
            cards = find_cards(search_text)
            if not cards:
                continue
            category = CATEGORIES[cat_id]
            self._add_section_header(_(category["name"]), category["icon"])
            for card in cards:
                self.content_container.append(card)
            results_found = True

        if not results_found:
            self._show_no_results()

    def _section(self, key: str) -> dict:
        section = self.hardware_data.get(key)
        return section if isinstance(section, dict) else {}

    def _append_results_header(self, title: str) -> None:
        """Append a title header above the search results list."""
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        header.set_margin_bottom(6)

        icon = ui.icon("edit-find-symbolic", 24)
        icon.add_css_class("accent")
        header.append(icon)

        label = Gtk.Label(label=title)
        label.add_css_class("title-3")
        header.append(label)

        self.content_container.append(header)

    def _add_section_header(self, title: str, icon_name: str):
        """Add a section header for search results."""
        section_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        section_box.set_margin_top(16)
        section_box.set_margin_bottom(8)

        icon = ui.icon(icon_name, 20)
        icon.add_css_class("accent")
        section_box.append(icon)

        label = Gtk.Label(label=title)
        label.add_css_class("title-4")
        label.set_halign(Gtk.Align.START)
        section_box.append(label)

        self.content_container.append(section_box)

    # Each finder matches only the fields its cards show, so a section
    # header never stands over an empty list.

    def _cpu_cards(self, search_text: str) -> list:
        cpu = self._section("cpu")
        model = str(cpu.get("model", ""))
        if not _matches(search_text, model):
            return []
        subtitle = _("%(cores)s cores, %(threads)s threads") % {
            "cores": cpu.get("cores", "?"),
            "threads": cpu.get("threads", "?"),
        }
        return [create_info_card(model, subtitle, "cpu-symbolic")]

    def _gpu_cards(self, search_text: str) -> list:
        return [
            create_info_card(
                device.get("name", ""), _driver_text(device), "video-display-symbolic"
            )
            for device in self._section("gpu").get("devices", [])
            if _matches(
                search_text,
                device.get("name"),
                device.get("vendor"),
                device.get("driver"),
            )
        ]

    def _memory_cards(self, search_text: str) -> list:
        memory = self._section("memory")
        cards = []
        total = memory.get("total", "")
        if _matches(search_text, total):
            cards.append(
                create_info_card(
                    f"{labeled(_('System Memory'))} {total}",
                    f"{labeled(_('Used'))} {memory.get('used', '')}",
                    "memory-symbolic",
                )
            )
        for module in memory.get("modules", []):
            size, speed = module.get("size", ""), module.get("speed", "")
            manufacturer, part_no = (
                module.get("manufacturer", ""),
                module.get("part_no", ""),
            )
            module_type, slot = module.get("type", ""), module.get("slot", "")
            if not _matches(
                search_text, size, speed, manufacturer, part_no, module_type, slot
            ):
                continue
            props = [
                (label, value)
                for label, value in (
                    (_("Slot"), slot),
                    (_("Type"), module_type),
                    (_("Manufacturer"), manufacturer),
                    (_("Part Number"), part_no),
                )
                if value
            ]
            cards.append(
                create_info_card(
                    f"{manufacturer} {part_no}".strip() or f"{size} {module_type}",
                    f"{size} @ {speed}" if speed else size,
                    "memory-symbolic",
                    props,
                )
            )
        return cards

    def _machine_cards(self, search_text: str) -> list:
        machine = self._section("machine")
        cards = []
        system = f"{machine.get('system', '')} {machine.get('product', '')}".strip()
        if _matches(search_text, system):
            cards.append(
                create_info_card(system, _("System Information"), "computer-symbolic")
            )
        board = f"{machine.get('mobo', '')} {machine.get('mobo_model', '')}".strip()
        if _matches(search_text, board):
            cards.append(create_info_card(board, _("Motherboard"), "computer-symbolic"))
        return cards

    def _audio_cards(self, search_text: str) -> list:
        return [
            create_info_card(
                device.get("name", ""), _driver_text(device), "audio-card-symbolic"
            )
            for device in self._section("audio").get("devices", [])
            if _matches(
                search_text,
                device.get("name"),
                device.get("vendor"),
                device.get("driver"),
            )
        ]

    def _network_cards(self, search_text: str) -> list:
        cards = []
        for device in self._section("network").get("devices", []):
            interface = device.get("IF", "")
            if _matches(
                search_text, device.get("name"), device.get("driver"), interface
            ):
                subtitle = (
                    _("Interface: %s") % interface
                    if interface
                    else _driver_text(device)
                )
                cards.append(
                    create_info_card(
                        device.get("name") or interface,
                        subtitle,
                        "network-wired-symbolic",
                    )
                )
        return cards

    def _disk_cards(self, search_text: str) -> list:
        return [
            create_info_card(
                drive.get("model", ""),
                _("Size: %s") % drive.get("size", ""),
                "drive-harddisk-symbolic",
            )
            for drive in self._section("disk").get("drives", [])
            if _matches(search_text, drive.get("model"), drive.get("vendor"))
        ]

    def _pci_cards(self, search_text: str) -> list:
        return [
            create_info_card(
                device.get("name", ""),
                device.get("category", ""),
                CATEGORIES["pci"]["icon"],
            )
            for device in self._section("pci").get("devices", [])
            if _matches(
                search_text,
                device.get("name"),
                device.get("category"),
                device.get("full_id"),
            )
        ]

    def _usb_cards(self, search_text: str) -> list:
        return [
            create_info_card(
                device.get("name", ""),
                device.get("full_id", ""),
                CATEGORIES["usb"]["icon"],
            )
            for device in self._section("usb").get("devices", [])
            if _matches(search_text, device.get("name"), device.get("full_id"))
        ]

    def _system_cards(self, search_text: str) -> list:
        system = self._section("system")
        distro = system.get("distro", "")
        kernel = self._section("kernel").get("version", "") or system.get("kernel", "")
        if not _matches(search_text, distro, kernel):
            return []
        props = [
            (label, value)
            for label, value in ((_("Distribution"), distro), (_("Kernel"), kernel))
            if value
        ]
        return [
            create_info_card(
                distro or _("System Information"),
                _("Kernel: %s") % kernel,
                "computer-symbolic",
                props,
            )
        ]

    def _show_no_results(self):
        """Show a message when no search results are found."""
        no_results = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        no_results.set_halign(Gtk.Align.CENTER)
        no_results.set_valign(Gtk.Align.CENTER)
        no_results.set_vexpand(True)

        icon = ui.icon("edit-find-symbolic", 64)
        icon.add_css_class("dim-label")
        no_results.append(icon)

        label = Gtk.Label(label=_("No results found"))
        label.add_css_class("title-2")
        no_results.append(label)

        sublabel = Gtk.Label(label=_("Try a different search term"))
        sublabel.add_css_class("dim-label")
        no_results.append(sublabel)

        self.content_container.append(no_results)
