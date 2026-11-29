"""Action cards in one row keep their buttons on one line."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gtk


def test_buttons_share_bottom_edge() -> None:
    import gi

    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib, Graphene

    from big_hardware_info.ui import builders as ui

    tops: list[float] = []

    class _App(Adw.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id="test.biglinux.bhi.cards",
                flags=Gio.ApplicationFlags.FLAGS_NONE,
            )

        def do_activate(self) -> None:
            window = Adw.ApplicationWindow(application=self, default_width=700)
            row = ui.row(spacing=16)
            row.set_homogeneous(True)
            buttons = []
            for description in ("Short.", "A much longer description " * 8):
                card = ui.action_card(
                    "document-save-symbolic",
                    "Title",
                    description,
                    "Go",
                    lambda _b: None,
                )
                row.append(card)
                buttons.append(card.get_last_child().get_first_child())
            window.set_content(row)
            window.present()

            def measure() -> bool:
                for button in buttons:
                    found, point = button.compute_point(window, Graphene.Point())
                    assert found
                    tops.append(point.y)
                self.quit()
                return False

            GLib.timeout_add(500, measure)

    _App().run([])
    assert len(tops) == 2
    assert tops[0] == pytest.approx(tops[1])
