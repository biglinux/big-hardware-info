"""Tests for ``ui.cards`` — verifies the i18n import fix doesn't regress.

Before the fix, ``cards.py`` referenced ``_()`` without importing it, so
calling ``create_info_card`` with a falsy value raised ``NameError``.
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
    assert hasattr(card, "searchable_text")


def test_create_info_card_populates_searchable_text() -> None:
    from big_hardware_info.ui.cards import create_info_card
    card = create_info_card(
        title="My Card",
        subtitle="Subtitle",
        icon_name="",
        properties=[("Vendor", "Intel")],
    )
    text = card.searchable_text
    assert "My Card" in text
    assert "Intel" in text
