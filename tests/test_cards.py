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
