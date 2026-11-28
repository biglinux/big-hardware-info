"""The application stylesheet answers its @media rules as the system does."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gtk


def test_media_follows_contrast_setting() -> None:
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gtk

    from big_hardware_info.stylesheet import load_app_stylesheet

    Gtk.init()
    settings = Gtk.Settings.get_for_display(Gdk.Display.get_default())
    before = settings.props.gtk_interface_contrast
    try:
        settings.props.gtk_interface_contrast = Gtk.InterfaceContrast.MORE
        provider = load_app_stylesheet()
        assert provider is not None
        assert provider.props.prefers_contrast == Gtk.InterfaceContrast.MORE
        settings.props.gtk_interface_contrast = Gtk.InterfaceContrast.NO_PREFERENCE
        assert provider.props.prefers_contrast == Gtk.InterfaceContrast.NO_PREFERENCE
    finally:
        settings.props.gtk_interface_contrast = before
