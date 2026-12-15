"""The fields the window and the HTML report show for each device."""

from __future__ import annotations

from big_hardware_info.i18n import _, pgettext
from big_hardware_info.section_fields import (
    battery_charge,
    battery_status,
    charge_level,
    copy_text,
    is_pci_infrastructure,
    memory_module,
    memory_usage,
    mounted_partitions,
    pci_device,
    pcie_link,
    root_partition_usage,
    shown,
    system_summary,
    uptime,
    usage_level,
)

GPU_LSPCI = {
    "slot": "01:00.0",
    "name": "NVIDIA TU116 [GeForce GTX 1660 Ti]",
    "category": "VGA compatible controller",
    "class_id": "0300",
    "vendor_id": "10de",
    "device_id": "2182",
    "revision": "a1",
}
# Shape of InxiParser._extract_pci_devices.
GPU_INXI = {
    "bus_id": "01:00.0",
    "driver": "nvidia",
    "pcie_gen": 3,
    "pcie_lanes": 16,
}


def test_pci_device_merges_lspci_and_inxi() -> None:
    fields = pci_device(GPU_LSPCI, GPU_INXI)
    assert fields.name == "NVIDIA TU116 [GeForce GTX 1660 Ti]"
    assert fields.chip_id == "10de:2182"
    assert fields.left == [
        (_("Category"), "VGA compatible controller"),
        (_("Driver"), "nvidia"),
        (_("Class ID"), "0300"),
    ]
    assert fields.right == [
        (_("Bus ID"), "01:00.0"),
        (_("Chip ID"), "10de:2182"),
        ("PCIe", "Gen 3 x16"),
        (_("Rev"), "a1"),
    ]


def test_pci_infrastructure_split() -> None:
    assert is_pci_infrastructure({"name": "Intel PCH SMBus", "category": "SMBus"})
    assert is_pci_infrastructure({"name": "X", "category": "PCI bridge"})
    assert not is_pci_infrastructure(GPU_LSPCI)


def test_pcie_link_forms() -> None:
    assert pcie_link({"pcie_gen": 4, "pcie_lanes": 4}) == "Gen 4 x4"
    assert pcie_link({"pcie_speed": "16 GT/s", "pcie_lanes": 4}) == "16 GT/s x4"
    assert pcie_link({"pcie_gen": 4}) == ""


def test_shown_drops_unread_values() -> None:
    assert shown(
        [("A", "x"), ("B", ""), ("C", "N/A"), ("D", None), ("E", 0), ("F", 2)]
    ) == [
        ("A", "x"),
        ("F", "2"),
    ]


def test_partitions_merge_subvolume_mounts() -> None:
    parts = mounted_partitions(
        [
            {
                "dev": "/dev/nvme0n1p2",
                "id": "/",
                "fs": "btrfs",
                "size": "476 GiB",
                "used": "425 GiB (91.0%)",
            },
            {"dev": "/dev/nvme0n1p2", "id": "/home", "fs": "btrfs"},
            {"dev": "/dev/nvme0n1p1", "id": "/boot/efi", "fs": "vfat", "label": "N/A"},
            {"id": "/run/no-device"},
        ]
    )
    assert [p["dev"] for p in parts] == ["/dev/nvme0n1p2", "/dev/nvme0n1p1"]
    assert parts[0]["mount_points"] == ["/", "/home"]
    assert parts[0]["used"] == "425 GiB"
    assert parts[0]["used_percent"] == 91.0
    assert parts[1]["label"] == ""


def test_usage_levels() -> None:
    assert [usage_level(p) for p in (10, 70, 71, 90, 91)] == [
        "success",
        "success",
        "warning",
        "warning",
        "error",
    ]


def test_memory_module_speed_note() -> None:
    title, fields = memory_module(
        {
            "size": "16 GiB",
            "type": "DDR5",
            "speed": "4800 MT/s",
            "actual_speed": "5200 MT/s",
        }
    )
    assert title == "16 GiB DDR5"
    assert (
        _("Speed"),
        _("%(actual)s (Spec: %(spec)s)") % {"actual": "5200 MT/s", "spec": "4800 MT/s"},
    ) in fields


def test_battery_charge_and_status() -> None:
    assert battery_charge({"charge": "87%"}) == 87.0
    assert battery_status("Discharging") == (_("Discharging"), "warning")
    assert battery_status("N/A") == ("", None)
    assert charge_level(15) == "error"


def test_numeric_inxi_values_become_text() -> None:
    from big_hardware_info.export.html_generator import HtmlGenerator
    from big_hardware_info.models.hardware_info import HardwareInfo
    from big_hardware_info.section_fields import machine

    data = {"machine": {"product": 20351, "mobo_model": 8846, "system": "LENOVO"}}
    assert machine(data["machine"])[0] == "8846"
    assert "LENOVO 20351" in HtmlGenerator(HardwareInfo.from_dict(data)).generate()


def test_summary_usage_and_system() -> None:
    # Shapes of inxi's Memory line and SystemCollector's df of /.
    memory = memory_usage({"total": "32 GiB", "used": "25.85 GiB (83.4%)"})
    assert (memory.name, memory.fields, memory.percent) == (
        "32 GiB",
        [(_("Used"), "25.85 GiB")],
        83.4,
    )
    partition = root_partition_usage(
        {
            "device": "/dev/nvme1n1p2",
            "size": "477G",
            "used": "438G",
            "use_percent": "94%",
        }
    )
    assert (partition.name, partition.percent) == ("/dev/nvme1n1p2", 94.0)
    assert [label for label, _value in partition.fields] == [_("Size"), _("Used")]
    assert system_summary(
        {
            "system": {"distro": "BigLinux", "kernel": "6.1"},
            "kernel": {"version": "7.2.15-5-big"},
            "gpu": {"devices": [{"name": "TU116"}]},
        }
    ) == [
        (_("Distro"), "BigLinux"),
        (_("Video"), "TU116"),
        (_("Kernel"), "7.2.15-5-big"),
    ]
    # The summary cards' copy buttons put these fields on the clipboard.
    usage_text = copy_text(_("Usage Overview"), [("RAM", memory.name), *memory.fields])
    system_text = copy_text(
        _("System Info"), system_summary({"system": {"distro": "Ubuntu"}})
    )
    assert "{" not in usage_text + system_text
    assert "32 GiB" in usage_text and "25.85 GiB" in usage_text
    assert "Ubuntu" in system_text


def test_uptime_text() -> None:
    text = uptime(3 * 86400 + 7 * 3600 + 55 * 60)
    assert "3" in text and "7" in text and "55" in text and "{" not in text
    assert uptime(None) == ""


def test_machine_shows_secure_boot_only_when_known() -> None:
    from big_hardware_info.section_fields import machine

    def secure_boot_values(secure_boot: str) -> list:
        _title, left, _right = machine({"secure_boot": secure_boot})
        return [field for field in left if field[0] == _("Secure Boot")]

    enabled = pgettext("Secure Boot state", "Enabled")
    disabled = pgettext("Secure Boot state", "Disabled")
    assert [field[1] for field in secure_boot_values("enabled")] == [enabled]
    assert [field[1] for field in secure_boot_values("disabled")] == [disabled]
    assert secure_boot_values("") == []
