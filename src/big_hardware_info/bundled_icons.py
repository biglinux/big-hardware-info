"""The SVG icons shipped in the package, which look the same under any icon theme."""

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gio", "2.0")
from gi.repository import Gio, Gtk

ICONS = Path(__file__).parent / "icons"


def create_icon_image(icon_name: str, size: int = 16) -> Gtk.Image:
    """The bundled icon icon_name ("cpu-symbolic"), or the theme's when none is bundled."""
    icon_name = icon_name.removesuffix(".svg")
    path = ICONS / f"{icon_name}.svg"
    if path.is_file():
        image = Gtk.Image.new_from_gicon(
            Gio.FileIcon.new(Gio.File.new_for_path(str(path)))
        )
    else:
        image = Gtk.Image.new_from_icon_name(icon_name)
    image.set_pixel_size(size)
    return image
