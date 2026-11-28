"""The fields the window and the HTML report show for each device."""

from __future__ import annotations

from big_hardware_info.section_fields import (
    is_pci_infrastructure,
    pci_device,
    pcie_link,
    shown,
)
from big_hardware_info.utils.i18n import _

GPU_LSPCI = {
    "slot": "01:00.0",
    "name": "NVIDIA TU116 [GeForce GTX 1660 Ti]",
    "category": "VGA compatible controller",
    "class_id": "0300",
    "vendor_id": "10de",
    "device_id": "2182",
    "revision": "a1",
}
GPU_INXI = {
    "bus_id": "01:00.0",
    "driver": "nvidia",
    "kernel": "nvidia",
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
        (_("Kernel Module"), "nvidia"),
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
