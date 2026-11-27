"""Tests for the identifier redaction shared by exports and the AI context."""

from collections.abc import Iterator
from unittest.mock import patch

import pytest

from big_hardware_info.utils import ai_context
from big_hardware_info.utils.ai_context import build_ai_support_context_text, redact_identifiers
from big_hardware_info.utils.ai_prompts import build_prompts


@pytest.fixture(autouse=True)
def _hostname() -> Iterator[None]:
    ai_context._login_re.cache_clear()
    with patch("socket.gethostname", return_value="desk-7"):
        yield
    ai_context._login_re.cache_clear()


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
    ("r8152 enx00e04c680123: renamed from eth0", "r8152 enx<mac>: renamed from eth0"),
    ("Nov 27 14:16:00 desk-7 systemd[1]: Failed", "Nov 27 14:16:00 <hostname> systemd[1]: Failed"),
    ("client.name = bruno@desk-7", "client.name = <user>@<hostname>"),
])
def test_redact_identifiers_replaces_value(text: str, expected: str) -> None:
    assert redact_identifiers(text) == expected


@pytest.mark.parametrize("text", [
    "  iSerial                 0 ",
    "00:1f.5 Serial bus controller [0c80]: Intel Corporation SPI",
    "pcieport 0000:00:1c.0: AER: Corrected error received: 0000:00:1c.0",
    "#7 std::thread::local::LocalKey<T>::with",
    "Started at 12:34:56, kernel 6.12.4",
    "Started user@1000.service",
    "13th Gen Intel Core desk-7 edition",
])
def test_redact_identifiers_keeps_diagnostic_text(text: str) -> None:
    assert redact_identifiers(text) == text


def test_redact_identifiers_walks_nested_data() -> None:
    data = {"usb": {"raw": "iSerial 3 ABC123", "count": 2}, "logs": ["at 10.0.0.2"]}
    assert redact_identifiers(data) == {
        "usb": {"raw": "iSerial 3 <serial>", "count": 2},
        "logs": ["at <ipv4>"],
    }


def test_hostname_field_filtered() -> None:
    assert redact_identifiers({"system": {"hostname": "desk-7"}}) == {"system": {"hostname": "<filter>"}}


def test_prompts_hold_no_hostname() -> None:
    journal = "Nov 27 14:16:00 desk-7 pipewire[9]: client bruno@desk-7 failed"
    data = {"ai_diag": {"journal_err": ai_context.redact_sensitive(journal)}}
    assert not any("desk-7" in prompt.body for prompt in build_prompts(data))


def test_cut_error_lines_keep_no_partial_mac() -> None:
    line = "r8169 eth0: link down " + "x" * 362 + " peer 9c:6b:00:3b:a0:ca"
    data = {"logs": {"dmesg_errors": {"errors": [line]}}}
    assert "9c:6b" not in build_ai_support_context_text(data)


def test_context_lists_cpu_speed_and_disks() -> None:
    # Keys as InxiParser writes them (_parse_cpu_section, _parse_disk_section).
    data = {
        "cpu": {"model": "Core i5-13400", "cores": 10, "threads": 16, "speed_max": 4600},
        "disk": {"drives": [{"model": "SSD 980", "size": "931.51 GiB"}]},
    }
    text = build_ai_support_context_text(data)
    assert "Core i5-13400 10c/16t @ 4600 MHz" in text
    assert "SSD 980 931.51 GiB" in text
