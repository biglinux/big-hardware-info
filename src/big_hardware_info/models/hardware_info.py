"""
Hardware information data model.

Main data structure for storing all collected hardware information.
"""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class HardwareInfo:
    """
    Main container for all hardware information.

    Stores data from all collectors in a unified structure.
    """

    # Inxi data (main hardware info)
    cpu: dict[str, Any] = field(default_factory=dict)
    gpu: dict[str, Any] = field(default_factory=dict)
    machine: dict[str, Any] = field(default_factory=dict)
    memory: dict[str, Any] = field(default_factory=dict)
    audio: dict[str, Any] = field(default_factory=dict)
    network: dict[str, Any] = field(default_factory=dict)
    battery: dict[str, Any] = field(default_factory=dict)
    sensors: dict[str, Any] = field(default_factory=dict)
    bluetooth: dict[str, Any] = field(default_factory=dict)
    webcam: dict[str, Any] = field(default_factory=dict)

    # Bus/Port Headers (Inxi data)
    usb: dict[str, Any] = field(default_factory=dict)
    pci: dict[str, Any] = field(default_factory=dict)

    # USB and PCI Inxi data (with driver info)
    usb_inxi: dict[str, Any] = field(default_factory=dict)
    pci_inxi: dict[str, Any] = field(default_factory=dict)

    # Storage
    disk: dict[str, Any] = field(default_factory=dict)

    # System
    system: dict[str, Any] = field(default_factory=dict)
    repos: dict[str, Any] = field(default_factory=dict)
    processes: dict[str, Any] = field(default_factory=dict)

    # Devices
    sdio: dict[str, Any] = field(default_factory=dict)

    # Configuration
    kernel: dict[str, Any] = field(default_factory=dict)
    fstab: dict[str, Any] = field(default_factory=dict)
    cmdline: dict[str, Any] = field(default_factory=dict)
    modules: dict[str, Any] = field(default_factory=dict)
    mhwd: dict[str, Any] = field(default_factory=dict)
    efi: dict[str, Any] = field(default_factory=dict)
    acpi: dict[str, Any] = field(default_factory=dict)
    rfkill: dict[str, Any] = field(default_factory=dict)

    # Other
    printer: dict[str, Any] = field(default_factory=dict)
    disk_usage: dict[str, Any] = field(default_factory=dict)
    install_date: dict[str, Any] = field(default_factory=dict)

    # Logs
    logs: dict[str, Any] = field(default_factory=dict)

    # AI diagnostic command outputs (collected by AiDiagnosticsCollector)
    ai_diag: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "HardwareInfo":
        """Create instance from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


def _(message: str) -> str:
    """Mark a source string for xgettext; each call site translates it where shown."""
    return message


# Category metadata for UI display. ``name`` holds the
# English source strings: the local ``_`` only marks them for extraction, and
# each call site translates them when it renders, in the active locale.
CATEGORIES = {
    "summary": {
        "name": _("Summary"),
        "icon": "view-grid-symbolic",
    },
    "ai_help": {
        "name": _("AI Help"),
        "icon": "system-help-symbolic",
    },
    "cpu": {
        "name": _("Processor"),
        "icon": "cpu-symbolic",
    },
    "gpu": {
        "name": _("Graphics"),
        "icon": "video-display-symbolic",
    },
    "webcam": {
        "name": _("Webcams"),
        "icon": "camera-web-symbolic",
    },
    "machine": {
        "name": _("Motherboard"),
        "icon": "computer-symbolic",
    },
    "memory": {
        "name": _("Memory"),
        "icon": "memory-symbolic",
    },
    "audio": {
        "name": _("Audio"),
        "icon": "audio-card-symbolic",
    },
    "network": {
        "name": _("Network"),
        "icon": "network-wired-symbolic",
    },
    "disk": {
        "name": _("Storage"),
        "icon": "drive-harddisk-symbolic",
    },
    "battery": {
        "name": _("Battery"),
        "icon": "battery-symbolic",
    },
    "bluetooth": {
        "name": _("Bluetooth"),
        "icon": "bluetooth-symbolic",
    },
    "usb": {
        "name": _("USB Components"),
        "icon": "media-removable-symbolic",
    },
    "pci": {
        "name": _("PCI Devices"),
        "icon": "drive-multidisk-symbolic",
    },
    "system": {
        "name": _("System"),
        "icon": "system-run-symbolic",
    },
    "printer": {
        "name": _("Printers"),
        "icon": "printer-symbolic",
    },
    "sensors": {
        "name": _("Sensors"),
        "icon": "temperature-symbolic",
    },
    "more_info": {
        "name": _("More Info"),
        "icon": "dialog-information-symbolic",
    },
}
