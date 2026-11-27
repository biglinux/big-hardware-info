"""Tests for the identifier redaction shared by exports and the AI context."""

import pytest

from big_hardware_info.utils.ai_context import redact_identifiers


@pytest.mark.parametrize(("text", "expected"), [
    ("  iSerial                 3 408D5CBF949DE850F91019B3",
     "  iSerial                 3 <serial>"),
    ("\tSerial           : SN0001", "\tSerial           : <serial>"),
    ("usb 1-2: SerialNumber: 408D5CBF", "usb 1-2: SerialNumber: <serial>"),
    ("Capabilities: [140] Device Serial Number 9c-6b-00-ff-ff-3b-a0-ca",
     "Capabilities: [140] Device Serial Number <serial>"),
    ("E: ID_SERIAL_SHORT=408D5CBF", "E: ID_SERIAL_SHORT=<serial>"),
    ("link/ether 9c:6b:00:3b:a0:ca brd", "link/ether <mac> brd"),
    ("Boot0003* PXE MAC(9c6b003ba0ca,0)", "Boot0003* PXE MAC(<mac>,0)"),
    ("inet 192.168.1.41/24", "inet <ipv4>/24"),
    ("inet6 2804:7f74:be8:5200:436c:35b9:c74d:b023/64", "inet6 <ipv6>/64"),
    ("inet6 fe80::539:40f2:324c:26ca/64", "inet6 <ipv6>/64"),
    ("tailscale fd7a:115c:a1e0::6 up", "tailscale <ipv6> up"),
])
def test_redact_identifiers_replaces_value(text: str, expected: str) -> None:
    assert redact_identifiers(text) == expected


@pytest.mark.parametrize("text", [
    "  iSerial                 0 ",
    "00:1f.5 Serial bus controller [0c80]: Intel Corporation SPI",
    "pcieport 0000:00:1c.0: AER: Corrected error received: 0000:00:1c.0",
    "#7 std::thread::local::LocalKey<T>::with",
    "Started at 12:34:56, kernel 6.12.4",
])
def test_redact_identifiers_keeps_diagnostic_text(text: str) -> None:
    assert redact_identifiers(text) == text


def test_redact_identifiers_walks_nested_data() -> None:
    data = {"usb": {"raw": "iSerial 3 ABC123", "count": 2}, "logs": ["at 10.0.0.2"]}
    assert redact_identifiers(data) == {
        "usb": {"raw": "iSerial 3 <serial>", "count": 2},
        "logs": ["at <ipv4>"],
    }
