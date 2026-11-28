"""What the HTML report shows from collector data."""

from __future__ import annotations

import re

import pytest

from big_hardware_info.export.html_generator import HtmlGenerator
from big_hardware_info.models.hardware_info import HardwareInfo


def _report(data: dict) -> str:
    """Return the report's text with the highlighting markup removed."""
    return re.sub(
        r"<[^>]+>", "", HtmlGenerator(HardwareInfo.from_dict(data)).generate()
    )


def test_sdio_devices_listed() -> None:
    # Shape of SystemCollector.collect_sdio.
    report = _report(
        {
            "sdio": {
                "available": True,
                "devices": [
                    {
                        "name": "mmc1:0001:1",
                        "vendor": "02d0",
                        "device": "a9a6",
                        "uevent": "",
                    },
                ],
            }
        }
    )
    assert "mmc1:0001:1" in report


def test_acpi_interrupt_values_listed() -> None:
    # Shape of SystemCollector.collect_acpi: the sysfs file's text as value.
    report = _report(
        {
            "acpi": {
                "interrupts": [
                    {
                        "name": "gpe6F",
                        "value": "      12  EN     enabled      unmasked",
                    },
                ]
            }
        }
    )
    assert "gpe6F:       12  EN     enabled      unmasked" in report


def test_report_loads_nothing_remote() -> None:
    from big_hardware_info.models.hardware_info import CATEGORIES

    report = HtmlGenerator(HardwareInfo()).generate()
    assert not re.search(r"<(?:script|link|img)\b[^>]*(?:src|href)=\"https?:", report)
    # One inline icon per sidebar entry and section heading (AI Help is the
    # app's only), plus the header's three.
    assert report.count("<svg data-lucide=") == 2 * (len(CATEGORIES) - 1) + 3


def test_page_landmarks_for_assistive_tech() -> None:
    page = HtmlGenerator(
        HardwareInfo.from_dict({"pci": {"detailed": "00:00.0 Host bridge"}})
    ).generate()
    assert re.search(r'<a class="skip-link" href="#contentScroll">', page)
    assert "<h1" in page
    assert 'role="menuitem"' not in page
    # Scrollable command output is reachable from the keyboard.
    assert re.search(
        r'class="terminal-text" tabindex="0" role="region" aria-label="lspci -nvv"',
        page,
    )


def test_repeated_log_messages_collapse() -> None:
    journal = (
        "Nov 27 14:16:00 host pipewire[10]: spa.bluez5: no device\n"
        "Nov 27 14:16:01 host kernel: usb 1-2: reset\n"
        "Nov 27 14:16:05 host pipewire[11]: spa.bluez5: no device\n"
        "Nov 27 14:16:09 host pipewire[12]: spa.bluez5: no device"
    )
    report = _report({"logs": {"journal_errors": {"raw": journal}}})
    assert "14:16:00 host pipewire[10]" not in report
    assert "14:16:09 host pipewire[12]: spa.bluez5: no device  (×3)" in report
    assert "usb 1-2: reset" in report


@pytest.mark.parametrize(
    ("data", "shown"),
    [
        # Shape of InxiParser._parse_processes_section.
        (
            {
                "system": {"distro": "BigLinux"},
                "processes": {
                    "cpu_top": [{"command": "rustc", "cpu": "150%", "mem": ""}],
                    "memory_top": [],
                },
            },
            "rustc",
        ),
        # Shape of the parser's disk "swap" entries, which the window shows under Memory.
        (
            {
                "memory": {"total": "32 GiB"},
                "disk": {
                    "swap": [
                        {
                            "id": "swap-1",
                            "type": "zram",
                            "size": "31.3 GiB",
                            "used": "2 GiB (6.4%)",
                            "used_percent": 6.4,
                        }
                    ]
                },
            },
            "swap-1 (ZRAM)",
        ),
        # A machine whose drives inxi could not list still has mounted partitions.
        (
            {"disk": {"partitions": [{"dev": "/dev/vda2", "mount": "/"}]}},
            "/dev/vda2",
        ),
    ],
)
def test_window_sections_in_report(data: dict, shown: str) -> None:
    assert shown in _report(data)
