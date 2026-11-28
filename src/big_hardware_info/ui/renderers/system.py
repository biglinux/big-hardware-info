"""
System information section renderer.
"""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from big_hardware_info.i18n import _
from big_hardware_info.section_fields import (
    compilers,
    copy_text,
    package_counts,
    repository_urls,
    system_overview,
    top_processes,
)
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer


class SystemRenderer(SectionRenderer):
    """Renderer for system information section."""

    def render(self) -> None:
        """Render system information."""
        system_data = self.data.get("system", {})

        if not system_data:
            self.show_no_data(_("No system information available"))
            return

        self._render_os_card(system_data)
        compilers_text = compilers(system_data)
        if compilers_text:
            item = ui.spec_item(_("Compilers"), compilers_text)
            item.add_css_class("card")
            self.container.append(item)
        self._render_processes_section()
        self._render_repos_section()

    def _render_os_card(self, data: dict) -> None:
        """Render the main OS info card."""
        distro = data.get("distro") or "Linux"
        left, right = system_overview(data, self.data.get("kernel", {}))
        clipboard_text = copy_text(distro, left + right)
        card = ui.card()
        card.append(
            ui.card_title(
                distro,
                ui.copy_button(
                    on_click=lambda b: self.copy_to_clipboard(clipboard_text)
                ),
                css_class="title-4",
            )
        )
        card.append(ui.columns(left, right))
        self.container.append(card)

    def _render_processes_section(self) -> None:
        lists = top_processes(self.data.get("processes", {}))
        if not lists:
            return
        expander = Gtk.Expander(label=_("Top Processes"))
        expander.add_css_class("card")
        expander.set_margin_top(12)
        box = ui.box(vertical=True, spacing=12)
        box.set_margin_top(8)
        for index, (title, processes) in enumerate(lists):
            if index:
                box.append(ui.separator(margins=(8, 8)))
            box.append(ui.heading(title))
            for command, share in processes:
                row = ui.row(spacing=12)
                row.append(
                    ui.label(
                        command,
                        css_classes=["info-value"],
                        halign=Gtk.Align.START,
                        hexpand=True,
                    )
                )
                row.append(ui.label(share, css_classes=["info-label"]))
                box.append(row)
        expander.set_child(box)
        self.container.append(expander)

    def _render_repos_section(self) -> None:
        repos_data = self.data.get("repos", {})
        packages = package_counts(repos_data)
        urls = repository_urls(repos_data)
        if not packages and not urls:
            return
        expander = Gtk.Expander(label=_("Packages & Repositories"))
        expander.add_css_class("card")
        expander.set_margin_top(12)
        box = ui.box(vertical=True, spacing=8)
        box.set_margin_top(8)
        if packages:
            grid = ui.grid(row_spacing=4, col_spacing=24)
            for index, (manager, count) in enumerate(packages):
                row, column = divmod(index, 3)
                grid.attach(
                    ui.label(
                        manager, css_classes=["info-label"], halign=Gtk.Align.START
                    ),
                    column * 2,
                    row,
                    1,
                    1,
                )
                grid.attach(
                    ui.label(count, css_classes=["info-value"], halign=Gtk.Align.START),
                    column * 2 + 1,
                    row,
                    1,
                    1,
                )
            box.append(grid)
        if urls:
            if packages:
                box.append(ui.separator(margins=(8, 8)))
            box.append(ui.heading(_("Active Repositories")))
            for url in urls:
                box.append(
                    ui.label(
                        url,
                        css_classes=["dim-label", "caption"],
                        halign=Gtk.Align.START,
                        wrap=True,
                        selectable=True,
                    )
                )
        expander.set_child(box)
        self.container.append(expander)
