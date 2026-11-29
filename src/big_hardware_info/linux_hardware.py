"""Links to device pages of the Linux Hardware database (linux-hardware.org)."""


def linux_hardware_url(bus: str, chip_id: str) -> str:
    """Return the page of a "vendor:device" id on bus "pci" or "usb"; empty without one."""
    vendor, separator, device = chip_id.partition(":")
    if not (separator and vendor and device):
        return ""
    return f"https://linux-hardware.org/?id={bus}:{vendor.lower()}-{device.lower()}"
