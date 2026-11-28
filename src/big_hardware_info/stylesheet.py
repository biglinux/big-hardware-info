"""The application's own CSS, applied to the display at startup."""

import logging
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk

logger = logging.getLogger(__name__)

_STYLESHEET = Path(__file__).parent / "resources" / "style.css"


def load_app_stylesheet() -> bool:
    """Apply style.css to the default display; False when it cannot be applied."""
    display = Gdk.Display.get_default()
    if not _STYLESHEET.exists() or display is None:
        logger.error("Cannot apply %s (display: %s)", _STYLESHEET, display)
        return False
    provider = Gtk.CssProvider()
    provider.load_from_path(str(_STYLESHEET))
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    return True
