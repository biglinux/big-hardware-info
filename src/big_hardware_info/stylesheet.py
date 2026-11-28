"""The application's own CSS, applied to the display at startup."""

import logging
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GObject, Gtk

logger = logging.getLogger(__name__)

_STYLESHEET = Path(__file__).parent / "resources" / "style.css"


def load_app_stylesheet() -> Gtk.CssProvider | None:
    """Apply style.css to the default display; None when it cannot be applied."""
    display = Gdk.Display.get_default()
    if not _STYLESHEET.exists() or display is None:
        logger.error("Cannot apply %s (display: %s)", _STYLESHEET, display)
        return None
    provider = Gtk.CssProvider()
    # A provider answers its @media rules from these properties, not from the system.
    settings = Gtk.Settings.get_for_display(display)
    for setting, preference in (
        ("gtk-interface-color-scheme", "prefers-color-scheme"),
        ("gtk-interface-contrast", "prefers-contrast"),
        ("gtk-interface-reduced-motion", "prefers-reduced-motion"),
    ):
        settings.bind_property(
            setting, provider, preference, GObject.BindingFlags.SYNC_CREATE
        )
    provider.load_from_path(str(_STYLESHEET))
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    return provider
