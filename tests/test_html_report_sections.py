"""What the HTML report shows from collector data."""

from __future__ import annotations

import re

from big_hardware_info.export.html_generator import HtmlGenerator
from big_hardware_info.models.hardware_info import HardwareInfo


def _report(data: dict) -> str:
    """Return the report's text with the highlighting markup removed."""
    return re.sub(r"<[^>]+>", "", HtmlGenerator(HardwareInfo.from_dict(data)).generate())


def test_sdio_devices_listed() -> None:
    # Shape of SystemCollector.collect_sdio.
    report = _report({"sdio": {"available": True, "devices": [
        {"name": "mmc1:0001:1", "vendor": "02d0", "device": "a9a6", "uevent": ""},
    ]}})
    assert "mmc1:0001:1" in report


def test_acpi_interrupt_values_listed() -> None:
    # Shape of SystemCollector.collect_acpi: the sysfs file's text as value.
    report = _report({"acpi": {"interrupts": [
        {"name": "gpe6F", "value": "      12  EN     enabled      unmasked"},
    ]}})
    assert "gpe6F:       12  EN     enabled      unmasked" in report


def test_report_loads_nothing_remote() -> None:
    from big_hardware_info.models.hardware_info import CATEGORIES

    report = HtmlGenerator(HardwareInfo()).generate()
    assert not re.search(r"<(?:script|link|img)\b[^>]*(?:src|href)=\"https?:", report)
    # One inline icon per sidebar entry, plus the header's three.
    assert report.count("<svg data-lucide=") == len(CATEGORIES) + 3
