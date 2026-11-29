"""Info cards built from empty or missing values.

These tests build widgets, so the gtk marker skips them without a display.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gtk


def test_create_info_card_handles_empty_value() -> None:
    from big_hardware_info.ui.cards import create_info_card

    card = create_info_card(
        title="Title",
        subtitle="sub",
        icon_name="computer-symbolic",
        properties=[("Label", "")],  # empty value must not raise NameError
    )
    assert card is not None


def test_network_address_copies_alone() -> None:
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    from big_hardware_info.i18n import _
    from big_hardware_info.ui.views.network import NetworkSectionView

    copied: list[str] = []
    view = NetworkSectionView(copy_text_callback=copied.append)
    view.render(
        {
            "devices": [
                {
                    "name": "Ethernet Controller",
                    "IF": "enp3s0",
                    "ip": "192.0.2.10",
                    "ipv6": "2001:db8::10",
                }
            ]
        }
    )

    def buttons(widget: Gtk.Widget):
        if isinstance(widget, Gtk.Button):
            yield widget
        child = widget.get_first_child()
        while child:
            yield from buttons(child)
            child = child.get_next_sibling()

    by_tooltip = {button.get_tooltip_text(): button for button in buttons(view)}
    for protocol, address in (("IPv4", "192.0.2.10"), ("IPv6", "2001:db8::10")):
        copied.clear()
        by_tooltip[_("Copy {protocol} address").format(protocol=protocol)].emit(
            "clicked"
        )
        assert copied == [address]
