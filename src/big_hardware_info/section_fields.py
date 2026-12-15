"""The labeled fields each hardware section shows.

The window (ui/) and the HTML report (export/) render the same lists, so a
field added or renamed here changes both. Nothing here imports GTK.
"""

from __future__ import annotations

import re
from typing import Any, NamedTuple

from big_hardware_info.i18n import _, labeled, ngettext, pgettext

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


def copy_text(title: str, fields: list[tuple[str, Any]]) -> str:
    """The plain text a copy button puts on the clipboard."""
    lines = [f"=== {title} ===", ""]
    lines += [f"{labeled(label)} {value}" for label, value in shown(fields)]
    return "\n".join(lines)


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
                (_("Class ID"), device.get("class_id", "")),
            ]
        ),
        right=shown(
            [
                (_("Bus ID"), device.get("slot", "")),
                (_("Chip ID"), chip_id),
                ("PCIe", pcie_link(inxi_device)),
                (_("Rev"), device.get("revision", "")),
            ]
        ),
    )


def cpu_cores(data: dict[str, Any]) -> str:
    cores, threads = data.get("cores"), data.get("threads")
    if cores and threads:
        return _("%(cores)s cores, %(threads)s threads") % {
            "cores": cores,
            "threads": threads,
        }
    return str(cores or "")


def cpu_speed(data: dict[str, Any]) -> str:
    base, boost = data.get("speed_base"), data.get("speed_boost")
    low, high = data.get("speed_min"), data.get("speed_max")
    if base and boost:
        return _("%(base)s/%(boost)s MHz (base/boost)") % {"base": base, "boost": boost}
    if low and high:
        return f"{low}-{high} MHz"
    if high:
        return _("Max: %s MHz") % high
    return ""


def cpu_overview(data: dict[str, Any]) -> tuple[list[Field], list[Field]]:
    """The processor card's two columns."""
    scaling = data.get("scaling_driver", "")
    if scaling and data.get("scaling_governor"):
        scaling = f"{scaling} / {data['scaling_governor']}"
    bits = data.get("bits")
    left = shown(
        [
            (_("Cores"), cpu_cores(data)),
            (_("Architecture"), data.get("arch", "")),
            (_("Bits"), _("{bits} bit").format(bits=bits) if bits else ""),
            (_("Speed"), cpu_speed(data)),
        ]
    )
    right = shown(
        [
            (_("Generation"), data.get("gen", "")),
            (_("Process"), data.get("process", "")),
            (_("Built"), data.get("built", "")),
            (_("Scaling"), scaling),
        ]
    )
    return left, right


def cpu_technical(data: dict[str, Any]) -> list[Field]:
    return shown(
        [
            (_("Type"), data.get("type", "")),
            (_("Family"), data.get("family", "")),
            (_("Model ID"), data.get("model_id", "")),
            (_("Stepping"), data.get("stepping", "")),
            (_("Microcode"), data.get("microcode", "")),
            ("Bogomips", data.get("bogomips", "")),
        ]
    )


# Integrated GPUs report the system RAM they may borrow as video memory.
_SHARED_MEMORY_MIB = 8192


def _is_integrated_gpu(device: dict[str, Any]) -> bool:
    name = device.get("name", "").lower()
    driver = device.get("driver", "").lower()
    if "i915" in driver or "intel" in name or "iris" in name:
        return True
    return "amdgpu" in driver and ("radeon vega" in name or "graphics" in name)


def gpu_video_memory(device: dict[str, Any], opengl: dict[str, Any]) -> str:
    memory = opengl.get("memory", "")
    match = re.search(r"([\d.]+)\s*(GiB|GB|MiB|MB)", str(memory), re.IGNORECASE)
    if _is_integrated_gpu(device) and match:
        mebibytes = float(match.group(1)) * (
            1024 if match.group(2).upper() in ("GIB", "GB") else 1
        )
        if mebibytes > _SHARED_MEMORY_MIB:
            return _("Shared")
    return str(memory)


def gpu_device(
    device: dict[str, Any], gpu_data: dict[str, Any]
) -> tuple[list[Field], list[Field]]:
    """A graphics card's two columns, with the API versions the system offers."""
    opengl = gpu_data.get("opengl", {})
    left = shown(
        [
            (_("Vendor"), device.get("vendor", "")),
            (_("Driver"), device.get("driver", "")),
            (_("Driver Version"), device.get("driver_version", "")),
            (_("Video Memory"), gpu_video_memory(device, opengl)),
            (_("Architecture"), device.get("arch", "")),
            ("OpenGL", opengl.get("compat_version", "")),
        ]
    )
    right = shown(
        [
            (_("Bus ID"), device.get("bus_id", "")),
            (_("Chip ID"), device.get("chip_id", "")),
            ("PCIe", pcie_link(device)),
            (_("Active Ports"), device.get("ports_active", "")),
            (_("Empty Ports"), device.get("ports_empty", "")),
            ("Vulkan", gpu_data.get("vulkan", {}).get("version", "")),
            ("EGL", gpu_data.get("egl", {}).get("version", "")),
        ]
    )
    return left, right


def monitor(monitor_data: dict[str, Any]) -> tuple[str, list[Field]]:
    """A monitor's name and fields."""
    name = str(monitor_data.get("name") or monitor_data.get("model") or _("Monitor"))
    model = monitor_data.get("model", "")
    hertz = monitor_data.get("hz")
    serial = monitor_data.get("serial", "")
    return name, shown(
        [
            (_("Model"), model if model != name else ""),
            (_("Resolution"), monitor_data.get("resolution", "")),
            (_("Refresh Rate"), f"{hertz} Hz" if hertz else ""),
            (_("Size"), monitor_data.get("size", "")),
            (_("Diagonal"), monitor_data.get("diagonal", "")),
            (_("Aspect Ratio"), monitor_data.get("ratio", "")),
            ("DPI", monitor_data.get("dpi", "")),
            (_("Gamma"), monitor_data.get("gamma", "")),
            (_("Built Year"), monitor_data.get("built", "")),
            (_("Max Resolution"), monitor_data.get("modes_max", "")),
            (_("Min Resolution"), monitor_data.get("modes_min", "")),
            # EDID leaves an unset serial as zeros.
            (_("Serial"), "" if serial == "0000000000000" else serial),
            (_("Mapped"), monitor_data.get("mapped", "")),
        ]
    )


def graphics_stack(gpu_data: dict[str, Any]) -> list[tuple[str, list[Field]]]:
    """Display server, OpenGL, Vulkan and EGL details, each a titled field list."""
    display = gpu_data.get("display_info", {})
    opengl = gpu_data.get("opengl", {})
    vulkan = gpu_data.get("vulkan", {})
    egl = gpu_data.get("egl", {})
    vulkan_fields = [
        (_("Version"), vulkan.get("version", "")),
        (_("Layers"), vulkan.get("layers", "")),
    ]
    for vulkan_device in vulkan.get("devices", []):
        vulkan_fields += [
            (_("Device"), vulkan_device.get("name", "")),
            (_("Device Type"), vulkan_device.get("type", "")),
            (_("Driver Version"), vulkan_device.get("driver_version", "")),
        ]
    sections = [
        (
            _("Display Server"),
            [
                (_("Display"), display.get("display", "")),
                (_("With"), display.get("with", "")),
                (_("Compositor"), display.get("compositor", "")),
                (_("Driver Loaded"), display.get("driver_loaded", "")),
                ("GPU", display.get("gpu", "")),
            ],
        ),
        (
            "OpenGL",
            [
                (_("Version"), opengl.get("version", "")),
                (_("Compatibility"), opengl.get("compat_version", "")),
                (_("Vendor"), opengl.get("vendor", "")),
                (_("GLX Version"), opengl.get("glx_version", "")),
                (_("Direct Render"), opengl.get("direct_render", "")),
                (_("Renderer"), opengl.get("renderer", "")),
                (_("Video Memory"), opengl.get("memory", "")),
            ],
        ),
        ("Vulkan", vulkan_fields if vulkan.get("version") else []),
        (
            "EGL",
            [
                (_("Version"), egl.get("version", "")),
                (_("Hardware"), egl.get("hw", "")),
                (_("Platforms"), egl.get("platforms", "")),
            ],
        ),
    ]
    return [(title, shown(fields)) for title, fields in sections if shown(fields)]


def memory_array(data: dict[str, Any]) -> list[Field]:
    """The memory array: capacity, slots and module limits."""
    max_size = data.get("max_module_size", "")
    if max_size and data.get("note"):
        max_size = f"{max_size} ({data['note']})"
    return shown(
        [
            (_("Capacity"), data.get("capacity", "")),
            (_("Modules"), data.get("modules_count") or len(data.get("modules", []))),
            (_("Slots"), data.get("slots", "")),
            (_("Max Module Size"), max_size),
            ("ECC", data.get("ec", "")),
        ]
    )


def memory_module(module: dict[str, Any]) -> tuple[str, list[Field]]:
    """A memory module's title ("16 GiB DDR5") and fields."""
    spec, actual = module.get("speed", ""), module.get("actual_speed", "")
    if spec and actual and spec != actual:
        speed = _("%(actual)s (Spec: %(spec)s)") % {"actual": actual, "spec": spec}
    else:
        speed = actual or spec
    title = f"{module.get('size', '')} {module.get('type', '')}".strip()
    return title or _("Unknown"), shown(
        [
            (_("Slot"), module.get("slot", "")),
            (_("Speed"), speed),
            (_("Volts"), module.get("volts", "")),
            (_("Manufacturer"), module.get("manufacturer", "")),
            (_("Part Number"), module.get("part_no", "")),
            (_("Serial"), module.get("serial", "")),
        ]
    )


def swap_settings(swap_kernel: dict[str, Any]) -> list[Field]:
    """The kernel's swap settings."""
    return shown(
        [
            (_("Swappiness"), swap_kernel.get("swappiness", "")),
            (_("Cache Pressure"), swap_kernel.get("cache_pressure", "")),
            (_("ZSwap"), swap_kernel.get("zswap", "")),
            (_("Compressor"), swap_kernel.get("compressor", "")),
        ]
    )


def swap_area(swap: dict[str, Any]) -> tuple[str, list[Field]]:
    """A swap area's title ("zram0 (ZRAM)") and details."""
    title = f"{swap.get('id') or _('Swap')} ({swap.get('type', '').upper()})"
    return title, shown(
        [
            (_("Priority"), swap.get("priority", "")),
            (_("Compression"), swap.get("comp", "")),
            (_("Device"), swap.get("dev", "")),
        ]
    )


_PERCENT_IN_TEXT = re.compile(r"\s*\(([0-9.]+)%\)")


def without_percent(text: Any) -> str:
    """Drop inxi's "(41.1%)" suffix: "1.12 TiB (41.1%)" -> "1.12 TiB"."""
    return _PERCENT_IN_TEXT.sub("", str(text or "")).strip()


def usage_level(percent: float) -> str:
    """The style of a usage bar: "error" when nearly full, "warning", else "success"."""
    if percent > 90:
        return "error"
    if percent > 70:
        return "warning"
    return "success"


class Usage(NamedTuple):
    """A usage bar's subject: what it measures, its fields and the percent used."""

    name: str
    fields: list[Field]
    percent: float


def _percent(value: Any) -> float:
    """A percent from 83.4, "93%" or inxi's "25.85 GiB (83.4%)"; 0 when there is none."""
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value or "")
    match = _PERCENT_IN_TEXT.search(text)
    number = match.group(1) if match else text.replace("%", "").strip()
    try:
        return float(number)
    except ValueError:
        return 0.0


def memory_usage(memory: dict[str, Any]) -> Usage:
    """The installed RAM, how much is used and the percent used."""
    return Usage(
        str(memory.get("total") or ""),
        shown([(_("Used"), without_percent(memory.get("used", "")))]),
        _percent(memory.get("used_percent") or memory.get("used")),
    )


def root_partition_usage(disk_usage: dict[str, Any]) -> Usage:
    """The root partition's device, its size, used and free space, and the percent used."""
    return Usage(
        str(disk_usage.get("device") or disk_usage.get("mount_point") or "/"),
        shown(
            [
                (_("Size"), disk_usage.get("size", "")),
                (_("Used"), disk_usage.get("used", "")),
                (_("Free"), disk_usage.get("available", "")),
            ]
        ),
        _percent(disk_usage.get("use_percent")),
    )


def system_summary(hardware_data: dict[str, Any]) -> list[Field]:
    """The summary's system card: distribution, video, install date and kernel."""
    system = hardware_data.get("system", {})
    gpus = hardware_data.get("gpu", {}).get("devices", [])
    gpu = gpus[0] if gpus else {}
    kernel = hardware_data.get("kernel", {})
    return shown(
        [
            (_("Distro"), system.get("distro", "")),
            (_("Video"), gpu.get("name", "")),
            (_("Install Date"), system.get("install_date", "")),
            (_("Kernel"), kernel.get("version") or system.get("kernel", "")),
        ]
    )


def drive(drive_data: dict[str, Any]) -> tuple[list[Field], list[Field]]:
    """A storage drive's two columns."""
    left = shown(
        [
            (_("Size"), drive_data.get("size", "")),
            (_("Vendor"), drive_data.get("vendor", "")),
            (_("Speed"), drive_data.get("speed", "")),
            (_("Device"), drive_data.get("id", "")),
        ]
    )
    right = shown(
        [
            (_("Lanes"), drive_data.get("lanes", "")),
            (_("Temp"), drive_data.get("temp", "")),
            (_("Firmware"), drive_data.get("firmware", "")),
            (_("Serial"), drive_data.get("serial", "")),
        ]
    )
    return left, right


def mounted_partitions(partitions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One entry per partition device, with every place it is mounted.

    inxi lists a btrfs device once per mounted subvolume.
    """
    by_device: dict[str, dict[str, Any]] = {}
    for partition in partitions:
        device = partition.get("dev", "")
        if not device:
            continue
        used = partition.get("used", "")
        percent = partition.get("used_percent") or 0
        match = _PERCENT_IN_TEXT.search(str(used))
        if not percent and match:
            percent = float(match.group(1))
        entry = by_device.setdefault(
            device,
            {
                "dev": device,
                "fs": partition.get("fs", ""),
                "size": without_percent(
                    partition.get("size") or partition.get("raw_size", "")
                ),
                "used": without_percent(used),
                "used_percent": percent,
                "label": ""
                if partition.get("label") == "N/A"
                else str(partition.get("label", "")),
                "mount_points": [],
            },
        )
        mount_point = partition.get("mount") or partition.get("id", "")
        if mount_point and mount_point not in entry["mount_points"]:
            entry["mount_points"].append(mount_point)
    return list(by_device.values())


def printer_state(state: str) -> tuple[str, str | None]:
    """A print queue's state label and its style: "warning", "success" or none."""
    if state == "printing":
        return _("Printing"), "warning"
    if state == "disabled":
        return _("Disabled"), None
    return _("Idle"), "success"


def temperature_level(celsius: float) -> str:
    """The style of a temperature inxi reports: "error" above 80 °C, "warning" above 60."""
    if celsius > 80:
        return "error"
    if celsius > 60:
        return "warning"
    return "accent"


def fan_name(fan: dict[str, Any]) -> str:
    """A fan's label by the number inxi gives it: "Fan 2"."""
    return _("Fan {number}").format(number=fan.get("number", ""))


def uptime(seconds: int | None) -> str:
    """Time since boot: "3 days, 7 h 55 min"."""
    if seconds is None:
        return ""
    days, rest = divmod(seconds, 86400)
    hours, minutes = divmod(rest // 60, 60)
    if days:
        return ngettext(
            "{days} day, {hours} h {minutes} min",
            "{days} days, {hours} h {minutes} min",
            days,
        ).format(days=days, hours=hours, minutes=minutes)
    return _("{hours} h {minutes} min").format(hours=hours, minutes=minutes)


def system_overview(
    data: dict[str, Any], kernel_data: dict[str, Any]
) -> tuple[list[Field], list[Field]]:
    """The operating system card's two columns."""
    shell = data.get("shell", "")
    if data.get("shell_version"):
        shell = f"{shell} v{data['shell_version']}"
    kernel = data.get("kernel", "") or kernel_data.get("version", "")
    if data.get("kernel_arch"):
        bits = data.get("kernel_bits")
        details = (
            f"{data['kernel_arch']}, {_('{bits} bit').format(bits=bits)}"
            if bits
            else data["kernel_arch"]
        )
        kernel = f"{kernel} ({details})"
    desktop = f"{data.get('desktop', '')} {data.get('desktop_version', '')}".strip()
    left = shown(
        [
            (_("Hostname"), data.get("hostname", "")),
            (_("Kernel"), kernel),
            (_("Desktop"), desktop),
            (_("Window Manager"), data.get("wm", "")),
            (_("Shell"), shell),
        ]
    )
    right = shown(
        [
            (_("Init System"), data.get("init", "")),
            (_("Session Type"), data.get("session_type", "")),
            (_("Display Manager"), data.get("dm", "")),
            (_("Uptime"), uptime(data.get("uptime_seconds"))),
            (_("Processes"), data.get("processes", "")),
            (_("Packages"), data.get("packages", "")),
        ]
    )
    return left, right


def compilers(data: dict[str, Any]) -> str:
    """The installed compilers: "gcc: 15.2.1, clang: 21.1.6"."""
    return ", ".join(
        f"{name}: {data[key]}"
        for name, key in (("gcc", "gcc_version"), ("clang", "clang_version"))
        if data.get(key)
    )


def top_processes(processes_data: dict[str, Any]) -> list[tuple[str, list[Field]]]:
    """The five processes using the most CPU and memory, as (command, share) under a title."""
    return [
        (
            title,
            [
                (process.get("command", ""), str(process.get(key, "")))
                for process in processes[:5]
            ],
        )
        for title, processes, key in (
            (_("CPU Usage"), processes_data.get("cpu_top", []), "cpu"),
            (_("Memory Usage"), processes_data.get("memory_top", []), "mem"),
        )
        if processes
    ]


def package_counts(repos_data: dict[str, Any]) -> list[Field]:
    """Installed packages per package manager that has any."""
    return [
        (name, str(count))
        for name, count in repos_data.get("packages", {}).items()
        if count and str(count) != "0"
    ]


def repository_urls(repos_data: dict[str, Any]) -> list[str]:
    """The first ten active repositories' addresses."""
    return [repo["url"] for repo in repos_data.get("repos", [])[:10] if repo.get("url")]


def machine(data: dict[str, Any]) -> tuple[str, list[Field], list[Field]]:
    """The motherboard card: title and two columns."""
    title = str(data.get("mobo_model") or data.get("product") or _("Motherboard"))
    secure_boot_text = {
        "enabled": pgettext("Secure Boot state", "Enabled"),
        "disabled": pgettext("Secure Boot state", "Disabled"),
    }
    left = shown(
        [
            (_("Manufacturer"), data.get("mobo", "")),
            (_("Model"), data.get("product", "")),
            (_("Type"), data.get("type", "")),
            (_("System"), data.get("system", "")),
            (_("Firmware"), data.get("firmware_type", "")),
            (_("Secure Boot"), secure_boot_text.get(data.get("secure_boot", ""), "")),
        ]
    )
    right = shown(
        [
            (_("Version"), data.get("mobo_version", "")),
            (_("BIOS Vendor"), data.get("firmware_vendor", "")),
            (_("BIOS Version"), data.get("firmware_version", "")),
            (_("BIOS Date"), data.get("firmware_date", "")),
            (_("Serial"), data.get("serial", "")),
            (_("Board Serial"), data.get("mobo_serial", "")),
            ("UUID", data.get("uuid", "")),
        ]
    )
    return title, left, right


def battery_charge(battery_data: dict[str, Any]) -> float:
    charge = battery_data.get("charge", 0)
    try:
        return float(str(charge).replace("%", "").strip() or 0)
    except ValueError:
        return 0.0


def charge_level(charge: float) -> str:
    """The style of a charge bar: the reverse of usage, low is bad."""
    if charge > 50:
        return "success"
    if charge > 20:
        return "warning"
    return "error"


def battery_status(status: str) -> tuple[str, str | None]:
    """The badge text and style for inxi's battery status."""
    status = status.lower()
    if status == "charging":
        return _("Charging"), "success"
    if status == "discharging":
        return _("Discharging"), "warning"
    if status == "full":
        return _("Full"), "success"
    if status == "not charging":
        return _("Not charging"), None
    if status in ("", "n/a", "unknown"):
        return "", None
    return status, None


def battery(battery_data: dict[str, Any]) -> tuple[str, list[Field], list[Field]]:
    """A battery card: title and two columns."""
    title = str(battery_data.get("model") or battery_data.get("id") or _("Battery"))
    left = shown(
        [
            (_("Condition"), battery_data.get("condition", "")),
            (_("Type"), battery_data.get("type", "")),
            (_("Cycles"), battery_data.get("cycles", "")),
        ]
    )
    right = shown(
        [
            (_("Voltage"), battery_data.get("volts", "")),
            (_("Min Voltage"), battery_data.get("volts_min", "")),
            (_("Serial"), battery_data.get("serial", "")),
        ]
    )
    return title, left, right


def device_link(device: dict[str, Any]) -> Field:
    """How a device attaches: ("USB", "2.0 480 Mb/s") or ("PCIe", "Gen 3 x1")."""
    if str(device.get("type", "")).upper() == "USB":
        return "USB", " ".join(
            str(part)
            for part in (device.get("usb_rev"), device.get("usb_speed"))
            if part
        )
    return "PCIe", pcie_link(device)


def database_kind(device: dict[str, Any]) -> str:
    """The Linux Hardware Database's bus for a device: "usb" or "pci"."""
    return "usb" if str(device.get("type", "")).upper() == "USB" else "pci"


def audio_device(device: dict[str, Any]) -> tuple[str, list[Field], list[Field]]:
    name = device.get("name") or _("Unknown Audio Device")
    left = shown(
        [
            (_("Vendor"), device.get("vendor", "")),
            (_("Driver"), device.get("driver", "")),
            (_("Class ID"), device.get("class_id", "")),
        ]
    )
    right = shown(
        [
            (_("Bus ID"), device.get("bus_id", "")),
            (_("Chip ID"), device.get("chip_id", "")),
            device_link(device),
        ]
    )
    return name, left, right


def network_device(device: dict[str, Any]) -> tuple[str, list[Field], list[Field]]:
    name = device.get("name") or device.get("IF") or _("Unknown Network Device")
    left = shown(
        [
            (_("Vendor"), device.get("vendor", "")),
            (_("Driver"), device.get("driver", "")),
            (
                _("Type"),
                device.get("type", "")
                if device.get("type") not in ("USB", "PCI")
                else "",
            ),
            (_("Interface"), device.get("IF", "")),
            (_("Speed"), device.get("speed", "")),
            ("IPv4", device.get("ip", "")),
            ("IPv6", device.get("ipv6", "")),
        ]
    )
    right = shown(
        [
            (_("Bus ID"), device.get("bus_id", "")),
            (_("Chip ID"), device.get("chip_id", "")),
            ("MAC", device.get("mac", "")),
            device_link(device),
        ]
    )
    return name, left, right


_VIRTUAL_NAMES = ("virtual", "loopback")
_VIRTUAL_INTERFACES = ("veth", "docker", "br-")


def network_groups(data: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    """Physical adapters, and virtual ones (bridges, containers, loopback)."""
    physical, virtual = [], []
    for device in data.get("devices", []):
        name = device.get("name", "").lower()
        interface = device.get("IF", "").lower()
        if any(word in name for word in _VIRTUAL_NAMES) or any(
            prefix in interface for prefix in _VIRTUAL_INTERFACES
        ):
            virtual.append(device)
        else:
            physical.append(device)
    return physical, virtual + list(data.get("virtual_devices", []))


def bluetooth_device(device: dict[str, Any]) -> tuple[str, list[Field], list[Field]]:
    name = device.get("name") or _("Unknown Bluetooth Device")
    left = shown(
        [
            (_("Vendor"), device.get("vendor", "")),
            (_("Chip ID"), device.get("chip_id", "")),
        ]
    )
    right = shown(
        [
            (_("Bus ID"), device.get("bus_id", "")),
            (_("Driver"), device.get("driver", "")),
        ]
    )
    return name, left, right


def usb_device(device: dict[str, Any]) -> tuple[str, list[Field], list[Field]]:
    """A USB device or hub as inxi lists it."""
    name = device.get("info") or _("Unknown Device")
    left = shown(
        [
            (_("Chip ID"), device.get("chip_id", "")),
            (_("Bus ID"), device.get("bus_id", "")),
            (_("Class"), device.get("class_id", "")),
            (_("Type"), device.get("type", "")),
        ]
    )
    right = shown(
        [
            (_("Driver"), device.get("driver", "")),
            (_("Speed"), device.get("speed", "")),
            (_("Mode"), device.get("mode", "")),
            (_("Ports"), device.get("ports", "")),
            (_("Power"), device.get("power", "")),
            (_("Serial"), device.get("serial", "")),
        ]
    )
    return name, left, right


def lsusb_chip_id(device: dict[str, Any]) -> str:
    return device.get("full_id", "")


def lsusb_device(device: dict[str, Any]) -> tuple[str, list[Field], list[Field]]:
    """A USB device as lsusb lists it, when inxi found none."""
    name = device.get("name") or _("Unknown Device")
    left = shown(
        [
            (_("Device ID"), lsusb_chip_id(device)),
            (_("Bus"), device.get("bus", "")),
        ]
    )
    return name, left, shown([(_("Device"), device.get("device", ""))])


_SYSTEM_USB_NAMES = (
    "root hub",
    "linux foundation",
    "rate matching hub",
    "host controller",
    "usb controller",
)


def is_system_usb(device: dict[str, Any]) -> bool:
    """Root hubs and host controllers every machine has."""
    name = device.get("name", "").lower()
    return any(keyword in name for keyword in _SYSTEM_USB_NAMES)


def webcams(hardware_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Cameras as v4l2-ctl lists them, with the IDs inxi knows (or inxi's list alone)."""
    from_v4l2 = hardware_data.get("webcam", {}).get("devices", [])
    from_inxi = hardware_data.get("gpu", {}).get("webcams", [])
    if not from_v4l2:
        return list(from_inxi)
    merged = []
    for camera in from_v4l2:
        combined = dict(camera)
        name = camera.get("name", "").lower()
        for inxi_camera in from_inxi:
            inxi_name = inxi_camera.get("name", "").lower()
            if name and inxi_name and (inxi_name in name or name in inxi_name):
                for key in ("chip_id", "bus_id", "type", "speed"):
                    combined[key] = inxi_camera.get(key, "")
                break
        merged.append(combined)
    return merged


def webcam(camera: dict[str, Any]) -> tuple[str, list[Field], list[Field]]:
    name = camera.get("name") or _("Unknown Device")
    left = shown(
        [
            (_("Resolution"), camera.get("resolution", "")),
            (_("Format"), camera.get("pixel_format", "")),
            (_("Chip ID"), camera.get("chip_id", "")),
            (_("Driver"), camera.get("driver", "")),
        ]
    )
    right = shown(
        [
            (_("Colorspace"), camera.get("colorspace", "")),
            (_("Max FPS"), camera.get("max_fps", "")),
            (_("Driver Version"), camera.get("driver_version", "")),
            (_("Device"), camera.get("device_path", "")),
        ]
    )
    return name, left, right


def _raw_lines(section: Any) -> str:
    """The raw lines of a lspci or lsusb device list."""
    devices = section.get("devices", []) if isinstance(section, dict) else []
    return "\n".join(
        device["raw"]
        for device in devices
        if isinstance(device, dict) and device.get("raw")
    )


def _sdio_text(section: Any) -> str:
    devices = section.get("devices", []) if isinstance(section, dict) else []
    if not devices:
        return _("No SDIO devices detected")
    blocks = []
    for device in devices:
        lines = [
            f"Device: {device.get('name', '')}",
            f"  Vendor: {device.get('vendor', '')}",
            f"  Device ID: {device.get('device', '')}",
        ]
        if device.get("uevent"):
            lines.append(f"  Uevent: {device['uevent']}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def command_outputs(hardware_data: dict[str, Any]) -> list[tuple[str, str, bool]]:
    """The More Info blocks: (title, command output, whether it is a log)."""

    def section(key: str) -> dict[str, Any]:
        value = hardware_data.get(key, {})
        return value if isinstance(value, dict) else {}

    pci, usb, mhwd, efi = (
        section("pci"),
        section("usb"),
        section("mhwd"),
        section("efi"),
    )
    logs = section("logs")
    webcam_raw = "\n\n".join(
        camera["raw"]
        for camera in section("webcam").get("devices", [])
        if camera.get("raw")
    )
    interrupts = "\n".join(
        f"{line.get('name', '')}: {line.get('value', '')}"
        for line in section("acpi").get("interrupts", [])
    )
    blocks = [
        ("lspci -nn", _raw_lines(pci), False),
        ("lsusb", _raw_lines(usb), False),
        ("v4l2-ctl --all", webcam_raw, False),
        (_("SDIO"), _sdio_text(section("sdio")), False),
        ("lspci -nvv", pci.get("detailed", ""), False),
        ("lsusb -v", usb.get("detailed", ""), False),
        ("rfkill", section("rfkill").get("raw", ""), False),
        ("/etc/fstab", section("fstab").get("raw", ""), False),
        ("lsmod", section("modules").get("raw", ""), False),
        (
            mhwd.get("drivers_title") or _("Mhwd driver"),
            mhwd.get("installed_drivers", ""),
            False,
        ),
        (
            mhwd.get("kernels_title") or _("Mhwd kernel"),
            mhwd.get("installed_kernels", ""),
            False,
        ),
        (_("Cmdline"), section("cmdline").get("raw", ""), False),
        (
            "efibootmgr",
            efi.get("verbose", efi.get("basic", "")) if efi.get("available") else "",
            False,
        ),
        (_("ACPI Interrupts"), interrupts, False),
        (_("dmesg (errors)"), logs.get("dmesg_errors", {}).get("raw", ""), True),
        (_("journalctl (errors)"), logs.get("journal_errors", {}).get("raw", ""), True),
    ]
    return [(title, str(text), is_log) for title, text, is_log in blocks if text]
