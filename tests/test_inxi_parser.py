"""Tests for InxiParser.parse_full.

These tests pin the shape of the parser's output so renderers can rely on
stable keys. The parser must always return a dict with baseline category
keys even when the input is malformed or empty — that invariant is what
keeps the section renderers from seeing ``None`` values.
"""

import subprocess

import pytest

from big_hardware_info.collectors import inxi_parser
from big_hardware_info.collectors.inxi_parser import InxiParser


BASELINE_KEYS = {
    "cpu", "gpu", "memory", "audio", "network",
    "disk", "machine", "system", "battery", "sensors", "bluetooth",
}


def test_parse_full_empty_list() -> None:
    result = InxiParser().parse_full([])
    assert BASELINE_KEYS.issubset(result.keys())
    for key in BASELINE_KEYS:
        assert isinstance(result[key], dict), f"{key} should be dict, got {type(result[key])}"


def test_parse_full_rejects_non_list() -> None:
    result = InxiParser().parse_full(None)  # type: ignore[arg-type]
    assert BASELINE_KEYS.issubset(result.keys())


def test_parse_full_ignores_unknown_sections() -> None:
    result = InxiParser().parse_full([{"999#9#9#Unknown": [{"foo": "bar"}]}])
    # Unknown sections don't crash and don't overwrite baseline keys.
    assert BASELINE_KEYS.issubset(result.keys())
    assert result["cpu"] == {}


def test_parse_full_populates_cpu_section() -> None:
    data = [{
        "000#1#0#CPU": [{
            "001#1#1#Info": "quad core Intel Core i7",
            "002#1#2#model": "Intel Core i7-9700K",
            "003#1#2#bits": 64,
        }],
    }]
    result = InxiParser().parse_full(data)
    assert result["cpu"]["model"] == "Intel Core i7-9700K"
    assert result["cpu"]["bits"] == 64
    assert result["cpu"]["cores"] == 4


def test_parse_full_returns_pci_inxi_even_without_devices() -> None:
    result = InxiParser().parse_full([])
    assert "pci_inxi" in result
    assert result["pci_inxi"]["count"] == 0


NETWORK_FILTERED_BY_INXI = [{
    "000#1#0#Network": [
        {"001#1#1#Device": "Example Ethernet", "003#1#2#driver": "e1000e"},
        {"000#1#2#IF": "eth0", "001#0#3#state": "up", "004#0#3#mac": "<filter>"},
        {"001#1#3#IP v4": "<filter>", "003#0#4#scope": "global"},
    ],
}]


def _fake_system_network(monkeypatch) -> None:
    outputs = {
        "ip -j addr": '[{"ifname": "eth0", "addr_info": ['
                      '{"family": "inet", "local": "192.0.2.10"},'
                      '{"family": "inet6", "local": "2001:db8::10"}]}]',
        "ip route show default": "default via 192.0.2.1 dev eth0",
        "resolvectl dns": "Link 2 (eth0): 192.0.2.53",
    }

    def fake_run(argv, **_kwargs):
        return subprocess.CompletedProcess(argv, 0, outputs.get(" ".join(argv), ""), "")

    monkeypatch.setattr(inxi_parser.subprocess, "run", fake_run)


def test_parse_full_adds_system_addresses_to_network(monkeypatch) -> None:
    _fake_system_network(monkeypatch)
    network = InxiParser().parse_full(NETWORK_FILTERED_BY_INXI)["network"]
    assert network["devices"][0]["ip"] == "192.0.2.10"
    assert network["gateway"] == "192.0.2.1"


def test_parse_full_filter_sensitive_keeps_system_addresses_out(monkeypatch) -> None:
    _fake_system_network(monkeypatch)
    parser = InxiParser()
    network = parser.parse_full(NETWORK_FILTERED_BY_INXI, filter_sensitive=True)["network"]
    text = repr(network)
    for address in ("192.0.2.10", "2001:db8::10", "192.0.2.1", "192.0.2.53"):
        assert address not in text
    assert network["devices"][0]["IF"] == "eth0"


@pytest.mark.parametrize(("charge", "percent"), [
    ("38.2 Wh (93.1%)", 93.1),
    ("87%", 87.0),
    ("38.2 Wh", 0),
])
def test_battery_charge_is_percentage(charge: str, percent: float) -> None:
    # Forms from inxi's battery output (energy_now Wh, then energy_capacity %).
    parsed = InxiParser()._parse_battery_section([{"001#1#0#ID": "BAT0", "002#1#0#charge": charge}])
    assert parsed["charge"] == percent
