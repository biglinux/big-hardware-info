"""
Hardware information data model.

Main data structure for storing all collected hardware information.
"""

from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Dict, Any


@dataclass
class HardwareInfo:
    """
    Main container for all hardware information.
    
    Stores data from all collectors in a unified structure.
    """
    
    # Metadata
    collection_date: str = field(default_factory=lambda: datetime.now().isoformat())
    hostname: str = ""
    
    # Inxi data (main hardware info)
    cpu: Dict[str, Any] = field(default_factory=dict)
    gpu: Dict[str, Any] = field(default_factory=dict)
    machine: Dict[str, Any] = field(default_factory=dict)
    memory: Dict[str, Any] = field(default_factory=dict)
    swap: Dict[str, Any] = field(default_factory=dict)
    audio: Dict[str, Any] = field(default_factory=dict)
    network: Dict[str, Any] = field(default_factory=dict)
    battery: Dict[str, Any] = field(default_factory=dict)
    sensors: Dict[str, Any] = field(default_factory=dict)
    bluetooth: Dict[str, Any] = field(default_factory=dict)
    webcam: Dict[str, Any] = field(default_factory=dict)
    
    # Bus/Port Headers (Inxi data)
    usb: Dict[str, Any] = field(default_factory=dict)
    pci: Dict[str, Any] = field(default_factory=dict)
    
    # USB and PCI Inxi data (with driver info)
    usb_inxi: Dict[str, Any] = field(default_factory=dict)
    pci_inxi: Dict[str, Any] = field(default_factory=dict)
    
    # Storage
    disk: Dict[str, Any] = field(default_factory=dict)
    partitions: Dict[str, Any] = field(default_factory=dict)
    unmounted: Dict[str, Any] = field(default_factory=dict)
    logical: Dict[str, Any] = field(default_factory=dict)
    raid: Dict[str, Any] = field(default_factory=dict)
    
    # System
    system: Dict[str, Any] = field(default_factory=dict)
    info: Dict[str, Any] = field(default_factory=dict)
    repos: Dict[str, Any] = field(default_factory=dict)
    
    # Devices
    sdio: Dict[str, Any] = field(default_factory=dict)
    
    # Configuration
    kernel: Dict[str, Any] = field(default_factory=dict)
    fstab: Dict[str, Any] = field(default_factory=dict)
    cmdline: Dict[str, Any] = field(default_factory=dict)
    modules: Dict[str, Any] = field(default_factory=dict)
    mhwd: Dict[str, Any] = field(default_factory=dict)
    efi: Dict[str, Any] = field(default_factory=dict)
    acpi: Dict[str, Any] = field(default_factory=dict)
    rfkill: Dict[str, Any] = field(default_factory=dict)
    
    # Root/Admin Data (Collected via pkexec)
    smart_data: Dict[str, Any] = field(default_factory=dict)
    advanced_sensors: Dict[str, Any] = field(default_factory=dict)
    advanced_gpu: Dict[str, Any] = field(default_factory=dict)
    root_collected: bool = False
    
    # Other
    printer: Dict[str, Any] = field(default_factory=dict)
    disk_usage: Dict[str, Any] = field(default_factory=dict)
    install_date: Dict[str, Any] = field(default_factory=dict)
    
    # Logs
    logs: Dict[str, Any] = field(default_factory=dict)
    more_info: Dict[str, Any] = field(default_factory=dict)

    # AI diagnostic command outputs (collected by AiDiagnosticsCollector)
    ai_diag: Dict[str, Any] = field(default_factory=dict)
    
    # Raw inxi output (for display)
    raw_inxi: Dict[str, str] = field(default_factory=dict)
    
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
