"""The labeled fields each hardware section shows.

The window (ui/) and the HTML report (export/) render the same lists, so a
field added or renamed here changes both. Nothing here imports GTK.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from big_hardware_info.utils.i18n import _

Field = tuple[str, str]

# Names and categories of PCI devices every machine has (bridges, bus and
# platform controllers): listed apart from the cards people look for.
PCI_INFRASTRUCTURE_KEYWORDS = frozenset(
    {
        "bridge",
        "bus",
        "usb controller",
        "hub",
        "host bridge",
        "isa bridge",
        "pci bridge",
        "pcie",
        "smbus",
        "communication controller",
        "signal processing",
        "serial bus",
        "system peripheral",
        "pic",
        "dma",
        "rtc",
        "timer",
        "watchdog",
        "sd host",
        "sd/mmc",
        "sata controller",
        "ahci",
        "sata ahci",
    }
)

# Placeholders the collectors write for a value they could not read.
_UNKNOWN_VALUES = frozenset({"N/A", "Unknown", "?"})


def shown(fields: list[tuple[str, Any]]) -> list[Field]:
    """Keep the fields that hold a value, as text."""
    return [
        (label, str(value))
        for label, value in fields
        if value and str(value) not in _UNKNOWN_VALUES
    ]


def pcie_link(device: dict[str, Any]) -> str:
    """Return the PCIe link as "Gen 4 x16" (or "16 GT/s x16"), or ""."""
    lanes = device.get("pcie_lanes")
    if not lanes:
        return ""
    if device.get("pcie_gen"):
        return f"Gen {device['pcie_gen']} x{lanes}"
    if device.get("pcie_speed"):
        return f"{device['pcie_speed']} x{lanes}"
    return ""


def is_pci_infrastructure(device: dict[str, Any]) -> bool:
    name = device.get("name", "").lower()
    category = device.get("category", "").lower()
    return any(
        keyword in name or keyword in category
        for keyword in PCI_INFRASTRUCTURE_KEYWORDS
    )


def pci_inxi_lookup(hardware_data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """inxi's PCI devices by bus ID, to enrich lspci's list."""
    return {
        device["bus_id"]: device
        for device in hardware_data.get("pci_inxi", {}).get("devices", [])
        if device.get("bus_id")
    }


class PciDevice(NamedTuple):
    name: str
    chip_id: str
    left: list[Field]
    right: list[Field]


def pci_device(device: dict[str, Any], inxi_device: dict[str, Any]) -> PciDevice:
    """One lspci device with what inxi adds (driver, module, PCIe link)."""
    vendor_id = device.get("vendor_id", "")
    device_id = device.get("device_id", "")
    if vendor_id and device_id:
        chip_id = f"{vendor_id}:{device_id}"
    else:
        chip_id = device.get("full_id", "") or inxi_device.get("chip_id", "")
    return PciDevice(
        name=device.get("name", "")
        or inxi_device.get("name", "")
        or _("Unknown Device"),
        chip_id=chip_id,
        left=shown(
            [
                (_("Category"), device.get("category", "")),
                (_("Driver"), inxi_device.get("driver", device.get("driver", ""))),
                (_("Kernel Module"), inxi_device.get("kernel", "")),
                (_("Class ID"), device.get("class_id", "")),
            ]
        ),
        right=shown(
            [
                (_("Bus ID"), device.get("slot", "")),
                (_("Chip ID"), chip_id),
                ("PCIe", pcie_link(inxi_device)),
                (_("Rev"), device.get("revision", inxi_device.get("rev", ""))),
            ]
        ),
    )
