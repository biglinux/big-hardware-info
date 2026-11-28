"""Temperature styling on the Sensors page, from sensors(1) readings."""

import pytest

from big_hardware_info.ui.renderers.sensors import _temperature_level


@pytest.mark.parametrize(
    ("reading", "level"),
    [
        ("+45.2°C  (low  = -40.0°C, high = +55.0°C)", "success"),
        ("+56.0°C  (low  = -40.0°C, high = +55.0°C)", "warning"),
        ("+90.0°C  (high = +100.0°C, crit = +110.0°C)", "success"),
        ("+86.0°C  (high = +80.0°C, crit = +85.0°C)", "error"),
        ("+65.0°C", "warning"),
        ("+81.0°C", "error"),
        # sensors(1) under LC_ALL=C, as the collectors run it (this host's output).
        ("+43.2 C  (low  =  +0.0 C, high = +55.0 C)", "success"),
        ("+56.0 C  (low  =  +0.0 C, high = +55.0 C)", "warning"),
        ("+46.0 C  (high = +120.0 C)", "success"),
        ("864 RPM  (min =    0 RPM)", ""),
        ("12.13 V", ""),
    ],
)
def test_level_follows_chip_limits(reading: str, level: str) -> None:
    assert _temperature_level(reading) == level
