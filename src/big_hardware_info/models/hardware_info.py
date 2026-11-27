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


# Category metadata for UI display. ``name`` and ``description`` hold the
# English source strings: the local ``_`` only marks them for extraction, and
# each call site translates them when it renders, in the active locale.
CATEGORIES = {
    "summary": {
        "name": _("Summary"),
        "icon": "view-grid-symbolic",
        "description": _("Overview of main hardware"),
    },
    "ai_help": {
        "name": _("AI Help"),
        "icon": "system-help-symbolic",
        "description": _("Pre-built prompts to ask an AI chatbot for help"),
    },
    "cpu": {
        "name": _("Processor"),
        "icon": "cpu-symbolic",
        "description": _("CPU information"),
    },
    "gpu": {
        "name": _("Graphics"),
        "icon": "video-display-symbolic",
        "description": _("Video card information"),
    },
    "webcam": {
        "name": _("Webcams"),
        "icon": "camera-web-symbolic",
        "description": _("Camera devices"),
    },
    "machine": {
        "name": _("Motherboard"),
        "icon": "computer-symbolic",
        "description": _("Motherboard and BIOS information"),
    },
    "memory": {
        "name": _("Memory"),
        "icon": "memory-symbolic",
        "description": _("RAM information"),
    },
    "audio": {
        "name": _("Audio"),
        "icon": "audio-card-symbolic",
        "description": _("Sound devices"),
    },
    "network": {
        "name": _("Network"),
        "icon": "network-wired-symbolic",
        "description": _("Network devices and connections"),
    },
    "disk": {
        "name": _("Storage"),
        "icon": "drive-harddisk-symbolic",
        "description": _("Storage devices"),
    },
    "battery": {
        "name": _("Battery"),
        "icon": "battery-symbolic",
        "description": _("Battery status"),
    },
    "bluetooth": {
        "name": _("Bluetooth"),
        "icon": "bluetooth-symbolic",
        "description": _("Bluetooth devices"),
    },
    "usb": {
        "name": _("USB Components"),
        "icon": "media-removable-symbolic",
        "description": _("USB devices"),
    },
    "pci": {
        "name": _("PCI Devices"),
        "icon": "drive-multidisk-symbolic",
        "description": _("PCI devices"),
    },
    "system": {
        "name": _("System"),
        "icon": "system-run-symbolic",
        "description": _("System information"),
    },
    "printer": {
        "name": _("Printers"),
        "icon": "printer-symbolic",
        "description": _("Printer devices"),
    },
    "sensors": {
        "name": _("Sensors"),
        "icon": "temperature-symbolic",
        "description": _("Temperature and fan sensors"),
    },
    "more_info": {
        "name": _("More Info"),
        "icon": "dialog-information-symbolic",
        "description": _("Raw system data and logs"),
    },
}
