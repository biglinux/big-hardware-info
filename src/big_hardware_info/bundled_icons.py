"""
Icon management module for Big Hardware Info.

This module provides utilities to load bundled SVG icons for the application,
ensuring consistent visual appearance regardless of the system's installed icon themes.

Icons are loaded from multiple possible locations:
1. Installed location: /usr/share/big-hardware-info/icons/
2. Development location: src/big_hardware_info/icons/
3. Fallback: System icon theme (via Gtk.Image.new_from_icon_name)
"""

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gio", "2.0")
from gi.repository import Gio, Gtk

# Possible icon directory paths (checked in order)
_ICON_PATHS = [
    Path("/usr/share/big-hardware-info/icons"),
    Path(__file__).parent / "icons",
]


def get_icon_path(icon_name: str) -> Path | None:
    """
    Get the absolute path to a bundled icon file.

    Args:
        icon_name: Icon name (e.g., "cpu-symbolic" or "cpu-symbolic.svg")

    Returns:
        Path object if icon found, None otherwise
    """
    # Ensure .svg extension
    if not icon_name.endswith(".svg"):
        icon_name = f"{icon_name}.svg"

    # Search in all known icon directories
    for icon_dir in _ICON_PATHS:
        icon_path = icon_dir / icon_name
        if icon_path.exists() and icon_path.is_file():
            return icon_path

    return None


def icon_from_file(icon_path: Path, size: int = 16) -> Gtk.Image:
    """
    Create a Gtk.Image widget from an icon file path.

    Args:
        icon_path: Absolute path to the icon file
        size: Pixel size for the icon (default: 16)

    Returns:
        Gtk.Image widget displaying the icon
    """
    # Create a Gio.File from the path
    gfile = Gio.File.new_for_path(str(icon_path))

    # Create a FileIcon from the Gio.File
    file_icon = Gio.FileIcon.new(gfile)

    # Create Gtk.Image from the FileIcon
    image = Gtk.Image.new_from_gicon(file_icon)
    image.set_pixel_size(size)

    return image


def create_icon_image(icon_name: str, size: int = 16) -> Gtk.Image:
    """The bundled icon icon_name ("cpu-symbolic"), or the theme's when none is bundled."""
    icon_name_clean = icon_name.replace(".svg", "")
    icon_path = get_icon_path(icon_name_clean)
    if icon_path is not None:
        return icon_from_file(icon_path, size)
    image = Gtk.Image.new_from_icon_name(icon_name_clean)
    image.set_pixel_size(size)
    return image
