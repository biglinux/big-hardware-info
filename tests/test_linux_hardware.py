"""Links to linux-hardware.org device pages."""

import pytest

from big_hardware_info.linux_hardware import linux_hardware_url


@pytest.mark.parametrize(
    ("bus", "chip_id", "url"),
    [
        ("pci", "10DE:2182", "https://linux-hardware.org/?id=pci:10de-2182"),
        ("usb", "17ef:4831", "https://linux-hardware.org/?id=usb:17ef-4831"),
        ("usb", "", ""),
        ("pci", "10de", ""),
        ("pci", "10de:", ""),
    ],
)
def test_device_page_url(bus: str, chip_id: str, url: str) -> None:
    assert linux_hardware_url(bus, chip_id) == url
