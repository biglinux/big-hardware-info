"""Adwaita-themed syntax highlighting for terminal/log output in TextBuffers."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gtk

from big_hardware_info.terminal_syntax import TAGS, highlight_spans

# GNOME palette shades: the light set keeps 4.5:1 contrast on the light
# terminal background (libadwaita's shade over a card, #ededee), the dark set
# on the dark one.
DARK_COLORS = {
    "path": "#3584e4",
    "number": "#26a269",
    "keyword": "#ff7800",
    "comment": "#8d93a8",
    "success": "#33d17a",
    "warning": "#e5a50a",
    "error": "#e01b24",
    "osname": "#62a0ea",
}
LIGHT_COLORS = {
    "path": "#1a5fb4",
    "number": "#1c6b44",
    "keyword": "#b03c00",
    "comment": "#5e5c64",
    "success": "#1b7445",
    "warning": "#8a5a00",
    "error": "#c01c28",
    "osname": "#1a5fb4",
}
_WEIGHTS = {"keyword": 600, "error": 600, "osname": 700}


def setup_tags(buffer: Gtk.TextBuffer) -> None:
    """Create the highlight tags once per buffer, in the current theme's colors.

    A theme switch recolors new blocks only; the text of the open page keeps
    the colors it was rendered with until the next refresh.
    """
    tag_table = buffer.get_tag_table()
    if tag_table.lookup("path") is not None:
        return
    palette = DARK_COLORS if Adw.StyleManager.get_default().get_dark() else LIGHT_COLORS
    # Created in TAGS order: a later tag has the higher priority where ranges overlap.
    for name in TAGS:
        tag = Gtk.TextTag(name=name, foreground=palette[name])
        if name in _WEIGHTS:
            tag.set_property("weight", _WEIGHTS[name])
        tag_table.add(tag)


def apply_highlighting(buffer: Gtk.TextBuffer, text: str) -> None:
    """Show text in buffer with terminal_syntax's highlighting."""
    setup_tags(buffer)
    buffer.set_text(text)
    for start, end, tag in highlight_spans(text):
        buffer.apply_tag_by_name(
            tag, buffer.get_iter_at_offset(start), buffer.get_iter_at_offset(end)
        )
