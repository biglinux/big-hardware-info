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


def test_long_output_packed_losslessly() -> None:
    import base64
    import gzip
    import json

    journal = "\n".join(f"Nov 27 14:16:{n % 60:02} host app[{n}]: line {n}" for n in range(400))
    page = HtmlGenerator(HardwareInfo.from_dict({"logs": {"journal_errors": {"raw": journal}}})).generate()
    payload = re.search(r'id="packedOutput">([^<]*)<', page).group(1)
    blocks = json.loads(gzip.decompress(base64.b64decode(payload)))
    packed_text = re.sub(r"<[^>]+>", "", "".join(blocks))
    assert "line 399" in packed_text
    assert "line 399" not in page
    assert len(payload) < len(journal) / 2


def test_page_landmarks_for_assistive_tech() -> None:
    page = HtmlGenerator(HardwareInfo.from_dict({"pci": {"detailed": "00:00.0 Host bridge"}})).generate()
    assert re.search(r'<a class="skip-link" href="#contentScroll">', page)
    assert "<h1" in page
    assert 'role="menuitem"' not in page
    # Scrollable command output is reachable from the keyboard.
    assert re.search(r'class="terminal-text" tabindex="0" role="region" aria-label="lspci -nvv"', page)
