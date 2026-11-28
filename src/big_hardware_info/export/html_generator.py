"""HTML report generator that mirrors the GTK UI as a self-contained file."""

import functools
import html as html_utils
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from gi.repository import Gio

from big_hardware_info.ai_prompts import detect_reply_language
from big_hardware_info.export.report_markup import no_data
from big_hardware_info.export.report_sections import SECTION_BODIES
from big_hardware_info.i18n import _, labeled
from big_hardware_info.models.hardware_info import CATEGORIES, HardwareInfo

logger = logging.getLogger(__name__)


class HtmlGenerator:
    """Render a HardwareInfo into a single HTML document."""

    SECTION_ORDER = (
        "summary",
        "cpu",
        "gpu",
        "memory",
        "disk",
        "system",
        "machine",
        "audio",
        "network",
        "battery",
        "bluetooth",
        "usb",
        "pci",
        "webcam",
        "printer",
        "sensors",
        "more_info",
    )

    def __init__(self, hardware_info: HardwareInfo) -> None:
        # Collected text (USB product strings, printer messages, logs) is
        # markup-escaped once here and every section renders from this copy.
        self.data: dict[str, Any] = _escape_markup(hardware_info.to_dict())

    def generate(self) -> str:
        """Return the full HTML document as a string."""
        css = self._get_css()
        js = self._get_js()
        sidebar = self._render_sidebar()
        content = self._render_content()
        skip_text = _("Skip to content")
        machine = self.data.get("machine", {})
        subject_parts = [
            " ".join(
                str(part)
                for part in (machine.get("system", ""), machine.get("product", ""))
                if part
            ),
            str(self.data.get("system", {}).get("distro", "")),
        ]
        subject = " — ".join(part for part in subject_parts if part)
        subject = f'<p class="report-subject">{subject}</p>' if subject else ""

        timestamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
        title = _("Hardware Report")

        # Translatable strings for HTML
        search_placeholder = _("Search sections...")
        generated_text = labeled(_("Generated"))
        visit_website = _("Visit BigLinux website")

        lang_code = detect_reply_language()

        document = f"""<!DOCTYPE html>
<html lang="{lang_code}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="description" content="{title}">
    <title>{title}</title>
    <style>
        {css}
    </style>
</head>
<body>
    <a class="skip-link" href="#contentScroll">{skip_text}</a>
    <div class="app-window">
        <!-- Sidebar -->
        <aside class="sidebar" aria-label="{_("Main Navigation")}">
            <div class="sidebar-header">
                <a href="https://www.biglinux.com.br" target="_blank" rel="noopener noreferrer" class="sidebar-title-link" title="{visit_website}">
                    <div class="app-icon" aria-hidden="true">{_icon("monitor")}</div>
                    <div class="app-title">Big Hardware Info</div>
                </a>
            </div>
            
            <nav class="sidebar-content">
                {sidebar}
            </nav>
        </aside>
        
        <!-- Main Content -->
        <main class="main-content">
            <header class="content-header">
                <div class="header-spacer"></div>
                <div class="header-search">
                    <span class="search-icon" aria-hidden="true">{_icon("search")}</span>
                    <input type="text" id="searchInput" placeholder="{search_placeholder}" aria-label="{search_placeholder}" oninput="filterContent()">
                </div>
                <div class="header-actions">
                    <span class="timestamp">{_icon("clock", "timestamp-icon")} {generated_text} {timestamp}</span>
                </div>
            </header>
            
            <div class="content-scroll" id="contentScroll" tabindex="-1">
                <div class="content-container">
                    <header class="report-intro">
                        <h1>{title}</h1>
                        {subject}
                    </header>
                    {content}
                </div>
            </div>
        </main>
    </div>
    
    <script>
        {js}
    </script>
</body>
</html>"""
        return _TEMPLATE_INDENT_RE.sub("\n", document)

    def _get_css(self) -> str:
        """Return the report's stylesheet."""
        return _REPORT_CSS.read_text(encoding="utf-8")

    def _get_js(self) -> str:
        """The report's script: scroll spy and section search."""
        return _REPORT_JS.read_text(encoding="utf-8")

    def _render_sidebar(self) -> str:
        """Render sidebar navigation items with Lucide icons."""
        html = []

        # Helper to render a single item
        def render_item(cid: str, cinfo: dict[str, Any]) -> str:
            lucide_icon = _LUCIDE_ICONS[cinfo["icon"]]
            # Translate the category name for the sidebar so exported HTML is localized
            name = _(cinfo.get("name", cid.title()))
            return f"""
            <a class="nav-item" href="#{cid}" onclick="scrollToSection('{cid}'); return false;" data-target="{cid}">
                <span class="nav-icon" aria-hidden="true">{_icon(lucide_icon)}</span>
                <span class="nav-label">{name}</span>
            </a>
            """

        # AI Help lives in the app only: its prompts repeat the output
        # More Info already shows.
        for cat_id in self.SECTION_ORDER:
            html.append(render_item(cat_id, CATEGORIES[cat_id]))
        return "\n".join(html)

    def _render_content(self) -> str:
        """Render all content sections."""
        html = []

        for cat_id in self.SECTION_ORDER:
            header = self._render_section_header(cat_id)
            # A section that fails says so; the rest of the report still renders.
            try:
                content = SECTION_BODIES[cat_id](self.data.get(cat_id, {}), self.data)
            except Exception:
                logger.exception("Report section %s failed", cat_id)
                content = no_data(_("This section could not be shown."))
            html.append(f"""
            <section id="{cat_id}" class="section-anchor" aria-labelledby="{cat_id}-header">
                {header}
                {content}
            </section>
            """)

        return "\n".join(html)

    def _render_section_header(self, cat_id: str) -> str:
        """Render section header."""
        info = CATEGORIES[cat_id]
        icon = _icon(_LUCIDE_ICONS[info["icon"]])
        return f"""
        <h2 id="{cat_id}-header" class="title-3"><span class="section-icon" aria-hidden="true">{icon}</span>{_(info["name"])}</h2>
        """


# Template indentation before a tag; command output arrives escaped, so a
# line of it never starts with "<" other than a highlight <span>.
_TEMPLATE_INDENT_RE = re.compile(r"\n[ \t]+(?=<(?!span))")

# The Lucide icon drawing each category's GTK icon.
_LUCIDE_ICONS = {
    "view-grid-symbolic": "layout-grid",
    "cpu-symbolic": "cpu",
    "video-display-symbolic": "monitor",
    "camera-web-symbolic": "camera",
    "computer-symbolic": "laptop",
    "memory-symbolic": "memory-stick",
    "audio-card-symbolic": "volume-2",
    "network-wired-symbolic": "network",
    "drive-harddisk-symbolic": "hard-drive",
    "battery-symbolic": "battery-full",
    "bluetooth-symbolic": "bluetooth",
    "media-removable-symbolic": "usb",
    "drive-multidisk-symbolic": "database",
    "system-run-symbolic": "settings",
    "printer-symbolic": "printer",
    "temperature-symbolic": "thermometer",
    "dialog-information-symbolic": "info",
    "system-help-symbolic": "help-circle",
}


# Lucide 1.82.0 icons (ISC, LICENSE beside them), inlined so a shared report
# loads nothing from another server and draws its icons offline too.
_RESOURCES = Path(__file__).resolve().parent.parent / "resources"
_ICON_DIR = _RESOURCES / "report-icons"
_REPORT_CSS = _RESOURCES / "report.css"
_REPORT_JS = _RESOURCES / "report.js"


@functools.cache
def _icon(name: str, css_class: str = "") -> str:
    """Return the icon as one line of inline SVG, marked as Lucide draws it."""
    svg = (_ICON_DIR / f"{name}.svg").read_text(encoding="utf-8")
    svg = " ".join(svg.split("-->", 1)[1].split())
    if css_class:
        svg = svg.replace('class="lucide ', f'class="lucide {css_class} ', 1)
    return svg.replace("<svg ", f'<svg data-lucide="{name}" aria-hidden="true" ', 1)


def _escape_markup(value: Any) -> Any:
    """Return value with every string, keys included, HTML-escaped."""
    if isinstance(value, str):
        return html_utils.escape(value)
    if isinstance(value, dict):
        return {
            _escape_markup(key): _escape_markup(item) for key, item in value.items()
        }
    if isinstance(value, list):
        return [_escape_markup(item) for item in value]
    return value


def write_html_report(hardware_data: dict[str, Any], destination: Gio.File) -> None:
    """Render collected hardware data as the HTML report at destination.

    GIO replaces the file whole, local or on a remote location the file dialog
    returned; raises GLib.Error when it cannot.
    """
    html_content = HtmlGenerator(HardwareInfo.from_dict(hardware_data)).generate()
    destination.replace_contents(
        html_content.encode(),
        None,
        False,
        Gio.FileCreateFlags.REPLACE_DESTINATION,
        None,
    )
