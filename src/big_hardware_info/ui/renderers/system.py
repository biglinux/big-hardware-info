"""
System information section renderer.
"""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.section_fields import copy_text, system_overview
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer
from big_hardware_info.utils.i18n import _


class SystemRenderer(SectionRenderer):
    """Renderer for system information section."""

    def render(self) -> None:
        """Render system information."""
        system_data = self.data.get("system", {})

        if not system_data:
            self.show_no_data(_("No system information available"))
            return

        compilers_display = self._build_compilers_display(system_data)
        self._render_os_card(system_data)

        # Compilers if available
        if compilers_display:
            item = ui.spec_item(_("Compilers"), compilers_display)
            item.add_css_class("card")
            self.container.append(item)

        # Flatpaks if available
        flatpaks = system_data.get("flatpaks", "")
        if flatpaks and flatpaks not in ("N/A", "Unknown", "?", ""):
            item = ui.spec_item(_("Flatpak Packages"), flatpaks)
            item.add_css_class("card")
            self.container.append(item)

        # Top processes
        self._render_processes_section()

        # Repositories
        self._render_repos_section()

    def _build_compilers_display(self, data: dict) -> str:
        """Build compilers display string."""
        compilers = []
        if data.get("gcc_version"):
            compilers.append(f"gcc: {data['gcc_version']}")
        if data.get("clang_version"):
            compilers.append(f"clang: {data['clang_version']}")
        return ", ".join(compilers) if compilers else ""

    def _render_os_card(self, data: dict) -> None:
        """Render the main OS info card."""
        distro = data.get("distro", _("Linux"))
        left, right = system_overview(data, self.data.get("kernel", {}))
        clipboard_text = copy_text(distro, left + right)
        card = ui.card()
        card.append(
            ui.card_title(
                distro,
                ui.copy_button(
                    on_click=lambda b: self.copy_to_clipboard(clipboard_text, distro)
                ),
                css_class="title-4",
            )
        )
        card.append(ui.columns(left, right))
        self.container.append(card)

    def _render_processes_section(self) -> None:
        """Render top processes section."""
        processes_data = self.data.get("processes", {})
        cpu_top = processes_data.get("cpu_top", [])
        memory_top = processes_data.get("memory_top", [])

        if not cpu_top and not memory_top:
            return

        expander = Gtk.Expander(label=_("Top Processes"))
        expander.add_css_class("card")
        expander.set_margin_top(12)

        box = ui.box(vertical=True, spacing=12)
        box.set_margin_top(8)

        # CPU top processes
        if cpu_top:
            self._render_process_list(box, _("CPU Usage"), cpu_top[:5], "cpu")

        # Memory top processes
        if memory_top:
            if cpu_top:
                sep = ui.separator(margins=(8, 8))
                box.append(sep)
            self._render_process_list(box, _("Memory Usage"), memory_top[:5], "mem")

        expander.set_child(box)
        self.container.append(expander)

    def _render_process_list(
        self, container: Gtk.Box, title: str, processes: list[dict], value_key: str
    ) -> None:
        """Render a list of processes."""
        title_lbl = ui.heading(title)
        title_lbl.set_halign(Gtk.Align.START)
        container.append(title_lbl)

        for proc in processes:
            row = ui.row(spacing=12)

            cmd_lbl = ui.label(
                proc.get("command", ""),
                css_classes=["info-value"],
                halign=Gtk.Align.START,
                hexpand=True,
            )
            row.append(cmd_lbl)

            val_lbl = ui.label(proc.get(value_key, ""), css_classes=["info-label"])
            row.append(val_lbl)

            container.append(row)

    def _render_repos_section(self) -> None:
        """Render packages & repositories section."""
        repos_data = self.data.get("repos", {})
        packages = repos_data.get("packages", {})
        repos = repos_data.get("repos", [])

        if not packages and not repos:
            return

        expander = Gtk.Expander(label=_("Packages & Repositories"))
        expander.add_css_class("card")
        expander.set_margin_top(12)

        box = ui.box(vertical=True, spacing=8)
        box.set_margin_top(8)

        # Package managers
        if packages:
            grid = ui.grid(row_spacing=4, col_spacing=24)
            row, col = 0, 0

            for pm_name, count in packages.items():
                if count and str(count) != "0":
                    pm_lbl = ui.label(
                        pm_name, css_classes=["info-label"], halign=Gtk.Align.START
                    )
                    grid.attach(pm_lbl, col * 2, row, 1, 1)

                    count_lbl = ui.label(
                        str(count), css_classes=["info-value"], halign=Gtk.Align.START
                    )
                    grid.attach(count_lbl, col * 2 + 1, row, 1, 1)

                    col += 1
                    if col >= 3:
                        col = 0
                        row += 1

            box.append(grid)

        # Repository URLs
        if repos:
            if packages:
                box.append(ui.separator(margins=(8, 8)))

            repos_title = ui.heading(_("Active Repositories"))
            repos_title.set_halign(Gtk.Align.START)
            box.append(repos_title)

            for repo in repos[:10]:
                url = repo.get("url", "")
                if url:
                    url_lbl = ui.label(
                        url,
                        css_classes=["dim-label", "caption"],
                        halign=Gtk.Align.START,
                        wrap=True,
                        selectable=True,
                    )
                    box.append(url_lbl)

        expander.set_child(box)
        self.container.append(expander)
