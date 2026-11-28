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
    "cpu",
    "gpu",
    "memory",
    "audio",
    "network",
    "disk",
    "machine",
    "system",
    "battery",
    "sensors",
    "bluetooth",
}


def test_parse_full_empty_list() -> None:
    result = InxiParser().parse_full([])
    assert BASELINE_KEYS.issubset(result.keys())
    for key in BASELINE_KEYS:
        assert isinstance(result[key], dict), (
            f"{key} should be dict, got {type(result[key])}"
        )


def test_parse_full_rejects_non_list() -> None:
    result = InxiParser().parse_full(None)  # type: ignore[arg-type]
    assert BASELINE_KEYS.issubset(result.keys())


def test_parse_full_ignores_unknown_sections() -> None:
    result = InxiParser().parse_full([{"999#9#9#Unknown": [{"foo": "bar"}]}])
    # Unknown sections don't crash and don't overwrite baseline keys.
    assert BASELINE_KEYS.issubset(result.keys())
    assert result["cpu"] == {}


def test_parse_full_populates_cpu_section() -> None:
    data = [
        {
            "000#1#0#CPU": [
                {
                    "001#1#1#Info": "quad core Intel Core i7",
                    "002#1#2#model": "Intel Core i7-9700K",
                    "003#1#2#bits": 64,
                }
            ],
        }
    ]
    result = InxiParser().parse_full(data)
    assert result["cpu"]["model"] == "Intel Core i7-9700K"
    assert result["cpu"]["bits"] == 64
    assert result["cpu"]["cores"] == 4


def test_parse_full_returns_pci_inxi_even_without_devices() -> None:
    result = InxiParser().parse_full([])
    assert "pci_inxi" in result
    assert result["pci_inxi"]["count"] == 0


NETWORK_FILTERED_BY_INXI = [
    {
        "000#1#0#Network": [
            {"001#1#1#Device": "Example Ethernet", "003#1#2#driver": "e1000e"},
            {"000#1#2#IF": "eth0", "001#0#3#state": "up", "004#0#3#mac": "<filter>"},
            {"001#1#3#IP v4": "<filter>", "003#0#4#scope": "global"},
        ],
    }
]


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
    network = parser.parse_full(NETWORK_FILTERED_BY_INXI, filter_sensitive=True)[
        "network"
    ]
    text = repr(network)
    for address in ("192.0.2.10", "2001:db8::10", "192.0.2.1", "192.0.2.53"):
        assert address not in text
    assert network["devices"][0]["IF"] == "eth0"


@pytest.mark.parametrize(
    ("charge", "percent"),
    [
        ("38.2 Wh (93.1%)", 93.1),
        ("87%", 87.0),
        ("38.2 Wh", 0),
    ],
)
def test_battery_charge_is_percentage(charge: str, percent: float) -> None:
    # Forms from inxi's battery output (energy_now Wh, then energy_capacity %).
    parsed = InxiParser()._parse_battery_section(
        [{"001#1#0#ID": "BAT0", "002#1#0#charge": charge}]
    )
    assert parsed["charge"] == percent


# Items from inxi 3.3.41 -v8 JSON; keys in a shuffled order, as Perl's hash
# order gives them. Expected values are what inxi's own text output prints.
OPENGL = {
    "001#0#2#v": "4.6.0",
    "000#1#1#API": "OpenGL",
    "004#0#3#v": "26.2.7-arch1.1",
    "003#1#2#vendor": "mesa",
    "002#0#2#compat-v": "4.6",
}
VULKAN = {
    "001#0#2#v": "1.4.363",
    "000#1#1#API": "Vulkan",
    "002#0#2#layers": "14",
    "007#0#4#v": "620.70.06",
    "003#1#2#device": "0",
}
REPOS = {
    "004#1#3#pkgs": 0,
    "007#1#2#pm": "pacman",
    "008#1#3#pkgs": 3326,
    "000#1#1#Packages": 3365,
    "002#1#3#pkgs": 0,
    "015#1#3#pkgs": 33,
    "014#1#2#pm": "flatpak",
    "001#1#2#pm": "nix-default",
    "003#1#2#pm": "nix-sys",
}


def test_api_versions_follow_print_order() -> None:
    gpu = InxiParser()._parse_gpu_section([OPENGL, VULKAN])
    assert gpu["opengl"]["version"] == "4.6.0"
    assert gpu["vulkan"]["version"] == "1.4.363"


def test_package_counts_per_manager() -> None:
    packages = InxiParser()._parse_repos_section([REPOS])["packages"]
    assert packages == {
        "total": "3365",
        "nix-default": 0,
        "nix-sys": 0,
        "pacman": 3326,
        "flatpak": 33,
    }


def test_hybrid_cpu_max_speed() -> None:
    cpu = InxiParser()._parse_cpu_section(
        [{"033#0#2#min/max": "800/4600:3300", "032#0#2#avg": 2461}]
    )
    assert (cpu["speed_min"], cpu["speed_max"]) == (800, 4600)


def test_memory_percent_from_inxi() -> None:
    memory = InxiParser()._parse_memory_section(
        [
            {
                "001#1#2#total": "8 GiB",
                "003#0#2#used": "812.5 MiB (10.4%)",
                "000#1#1#System RAM": "",
            },
        ]
    )
    assert memory["used_percent"] == 10.4


def test_sensor_strings_and_fans(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        inxi_parser.subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 1, "", ""),
    )
    sensors = InxiParser()._parse_sensors_section(
        [
            {
                "001#0#2#cpu": "32.0 C",
                "000#1#1#System Temperatures": "",
                "002#0#2#mobo": "37.0 C",
            },
            {"005#0#2#fan-2": 864, "003#1#1#Fan Speeds (rpm)": "", "004#0#2#fan-1": 0},
        ]
    )
    assert sensors["temps"] == [
        {"name": "CPU", "temp": 32.0},
        {"name": "Motherboard", "temp": 37.0},
    ]
    assert sensors["fans"] == [{"name": "Fan 2", "speed": 864}]


def test_compilers_from_info_item() -> None:
    info = InxiParser()._parse_info_section(
        [
            {
                "019#1#1#Shell": "Bash",
                "015#1#1#Compilers": "",
                "017#0#2#gcc": "16.2.1",
                "016#0#2#clang": "23.1.5",
            },
        ]
    )
    assert (info["gcc_version"], info["clang_version"]) == ("16.2.1", "23.1.5")


def test_vulkan_device_driver_version() -> None:
    item = {
        "001#0#2#v": "1.4.363",
        "000#1#1#API": "Vulkan",
        "003#1#2#device": "0",
        "005#0#3#name": "NVIDIA GeForce GTX 1660 Ti",
        "004#0#3#type": "discrete-gpu",
        "006#1#3#driver": "nvidia",
        "007#0#4#v": "620.70.06",
        "008#0#3#device-ID": "10de:2182",
    }
    devices = InxiParser()._parse_gpu_section([item])["vulkan"]["devices"]
    assert devices == [
        {
            "device": "0",
            "type": "discrete-gpu",
            "name": "NVIDIA GeForce GTX 1660 Ti",
            "driver": "nvidia",
            "driver_version": "620.70.06",
            "device_id": "10de:2182",
        }
    ]


def test_machine_serials_by_owner() -> None:
    # Rows as inxi -Mxxx prints them; the chassis row repeats "serial".
    machine = InxiParser()._parse_machine_section(
        [
            {
                "001#1#1#System": "LENOVO",
                "002#1#2#product": "20XW",
                "004#0#3#serial": "PF2ABCDE",
                "005#1#1#Chassis": "LENOVO",
                "006#0#2#type": "10",
                "008#0#3#serial": "CHASSIS1",
            },
            {
                "009#1#1#Mobo": "LENOVO",
                "010#1#2#model": "20XW",
                "011#0#3#serial": "L1HF1",
                "012#0#3#uuid": "<superuser required>",
                "013#1#1#Firmware": "UEFI",
            },
        ]
    )
    assert (machine["serial"], machine["mobo_serial"], machine["uuid"]) == (
        "PF2ABCDE",
        "L1HF1",
        "<superuser required>",
    )


def test_nix_channel_owner_not_repo_name() -> None:
    repos = InxiParser()._parse_repos_section(
        [
            {"000#1#1#Active nix channels for user": "bruno"},
            ["https://nixos.org/channels/nixpkgs-unstable"],
        ]
    )["repos"]
    assert repos == [
        {
            "name": "Active nix channels for user",
            "url": "https://nixos.org/channels/nixpkgs-unstable",
        }
    ]
