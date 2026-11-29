"""Build a compact, redacted text block to paste into an AI chatbot.

Goal: small (<50 KB), dedup-friendly, no PII/serials/UUIDs/MACs/IPs. Enough
context for the model to triage hardware/system issues when the user pastes
their problem description plus this report.
"""

from __future__ import annotations

import functools
import getpass
import glob
import os
import re
import shutil
import socket
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from big_hardware_info.i18n import _, labeled
from big_hardware_info.section_fields import uptime as uptime_text

MAX_BYTES = 50_000
MAX_ERROR_LINES = 30
# The line the diagnostics collector puts where it cut an output.
TRUNCATED_MARK = "…[truncated]"
MAX_LINE_LEN = 400

_PKG_MANAGERS: tuple[tuple[str, str], ...] = (
    ("pacman", "pacman (Arch/Manjaro)"),
    ("apt", "apt (Debian/Ubuntu)"),
    ("dnf", "dnf (Fedora/RHEL)"),
    ("zypper", "zypper (openSUSE)"),
    ("xbps-install", "xbps (Void)"),
    ("emerge", "portage (Gentoo)"),
    ("apk", "apk (Alpine)"),
    ("nix-env", "nix"),
)

# One separator throughout: 9c:6b:..., BlueZ object paths and PipeWire names
# write 9C_6B_..., some tools 9C-6B-.... The EFI form is efibootmgr's PXE
# device path, MAC(9c6b003ba0ca,0).
_MAC_RE = re.compile(
    r"(?<![0-9a-f])[0-9a-f]{2}([:_-])[0-9a-f]{2}(?:\1[0-9a-f]{2}){4}(?![0-9a-f])"
    r"|(?<=MAC\()[0-9a-f]{12}\b",
    re.IGNORECASE,
)
# A four-part version reads like an address; inxi writes versions after
# "v: " (X.org v: 21.1.16.1), tools after "version" or "firmware:", and the
# support context after "v".
_OCTET = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
_IPV4_RE = re.compile(
    r"(?<!\b(?i:v): )(?<!\b(?i:version) )(?<!\b(?i:version): )(?<!\b(?i:firmware): )"
    rf"\b(?:{_OCTET}\.){{3}}{_OCTET}\b"
)
# inxi's Repos line names the login: "No nix channels found for user: <login>".
_NIX_USER_RE = re.compile(r"(nix channels (?:found )?for user:?[ \t]*)[^\s,]+")
# Eight groups, or "::" between groups: PCI addresses (0000:00:1f.3) and
# C++ or Rust paths (std::thread) in logs stay readable.
_IPV6_RE = re.compile(
    r"(?<![\w:])(?:(?:[0-9a-f]{1,4}:){7}[0-9a-f]{1,4}"
    r"|(?:[0-9a-f]{1,4}:){1,7}:(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4}){0,6})?)(?![\w:])",
    re.IGNORECASE,
)
# Keeps the label: "iSerial 3 <serial>", "Serial Number: <serial>",
# "ID_SERIAL=<serial>"; "Serial bus controller" has no value to match.
_SERIAL_RE = re.compile(
    r"(\b(?:i|ID_)?serial(?:[ _]?number|_short)?"
    r"(?:[ \t]*[:=][ \t]*|[ \t]+\d+[ \t]+|(?<=number)[ \t]+))(\S[^\n]*)",
    re.IGNORECASE,
)
# A labeled serial can repeat unlabeled in the same output: wlroots names an
# output "make model serial (connector)" above its "Serial:" line. Shorter
# values ("0", "N/A") and words ("Unknown", "Not Specified") would also hit
# ordinary text, so only values with a digit echo; a "<filter>" marker stays.
_SERIAL_ECHO_MIN_LEN = 6
# Also in systemd's escaped unit names: systemd-cryptsetup@luks\x2d3b006b9c\x2d....
_UUID_RE = re.compile(
    r"(?:(?<![0-9a-z])|(?<=\\x2d))"
    r"[0-9a-f]{8}(?:(?:-|\\x2d)[0-9a-f]{4}){3}(?:-|\\x2d)[0-9a-f]{12}\b",
    re.IGNORECASE,
)
# USB network adapters are named after their MAC: enx00e04c680123.
_MAC_IFNAME_RE = re.compile(r"\b(en|wl|ww)x[0-9a-f]{12}\b", re.IGNORECASE)
# /dev/disk/by-id names carry the drive serial after the bus and model, also
# in systemd's escaped unit form dev-disk-by\x2did-ata\x2dWDC_....
_DISK_ID_RE = re.compile(
    r"((?:by-id/|by\\x2did-)(?:ata|nvme|usb|scsi|mmc|memstick|ieee1394|virtio|wwn"
    r"|dm-uuid|dm-name|lvm-pv-uuid|md-uuid|md-name)(?:-|\\x2d))"
    r"[^\s/,]+",
)
# fstab, the kernel command line and blkid name ids no RFC 4122 pattern covers:
# FAT's UUID=94F0-AA39, NTFS's 16 digits, an MBR PARTUUID=0a1b2c3d-02.
_UUID_ASSIGNMENT_RE = re.compile(r'\b((?:PART)?UUID="?)[0-9a-f-]+', re.IGNORECASE)
# /dev/disk/by-uuid and by-partuuid names, also in systemd's escaped unit form
# dev-disk-by\x2duuid-94F0\x2dAA39.device, and efibootmgr's MBR disk
# signature HD(1,MBR,0x1a2b3c4d,...).
_UUID_PATH_RE = re.compile(
    r"((?<![a-z0-9])by(?:-|\\x2d)(?:part)?uuid(?:/|-))(?:[0-9a-f]|\\x2d|-)+(?!\w)",
    re.IGNORECASE,
)
# udisks mounts a volume without a label at its id: /run/media/<user>/94F0-AA39,
# run-media-<user>-94F0\x2dAA39.mount; RFC 4122 ids are _UUID_RE's.
_MEDIA_VOLUME_RE = re.compile(
    r"(/run/media/[^/\s]+/|run-media-[^-\s]+-)"
    r"([0-9a-f]{4}(?:-|\\x2d)[0-9a-f]{4}|[0-9a-f]{16})(?!\w)",
    re.IGNORECASE,
)
_MBR_SIGNATURE_RE = re.compile(r"(HD\(\d+,MBR,)0x[0-9a-f]+", re.IGNORECASE)
# The host column of journal lines: "Nov 27 14:16:00 <host> unit[pid]: ...".
_JOURNAL_HOST_RE = re.compile(
    r"^([A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+)\S+",
    re.MULTILINE,
)
# Parsed fields hold bare values ("S4EWNX0R123456") no label pattern can
# recognize; inxi -z writes the same marker for what it filters.
_IDENTIFIER_KEYS = frozenset(
    {
        "serial",
        "mobo_serial",
        "uuid",
        "mac",
        "ip",
        "ipv6",
        "hostname",
        "host",
    }
)
_FILTERED = "<filter>"
_HOMEDIR_RE = re.compile(r"/home/[^/\s]+")
_HEX_ADDR_RE = re.compile(r"\b0x[0-9a-f]{4,}\b", re.IGNORECASE)
_PID_RE = re.compile(r"\[\d+\]")
_JOURNAL_PREFIX_RE = re.compile(
    r"^[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+\S+\s+"
)


def build_ai_support_context_text(
    hardware_data: dict[str, Any] | None,
    max_bytes: int = MAX_BYTES,
) -> str:
    """Return a compact, redacted snapshot suitable for pasting into a chatbot."""
    data = hardware_data or {}
    lines: list[str] = []

    lines.append(_("=== AI Support Context ==="))
    lines.append(
        f"{labeled(_('Generated'))} {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M')}"
    )
    lines.append(_("Paste this below your problem description."))
    lines.append("")

    _system_block(lines, data)
    _hardware_block(lines, data)
    _network_bt_block(lines, data)
    _drivers_block(lines, data)
    _bus_block(lines, data)
    _errors_block(lines, data, "dmesg")
    _errors_block(lines, data, "journal")

    text = redact_identifiers("\n".join(lines).strip()) + "\n"
    return _truncate(text, max_bytes)


def _system_block(lines: list[str], data: dict[str, Any]) -> None:
    system = data.get("system") or {}
    kernel = data.get("kernel") or {}

    distro = _str(system.get("distro"))
    kernel_version = _str(kernel.get("version")) or _str(system.get("kernel"))
    desktop = _str(system.get("desktop")) or _str(system.get("de"))
    session = _str(system.get("session_type"))
    install_date = _str(system.get("install_date"))
    uptime = uptime_text(system.get("uptime_seconds"))
    pkg_mgr = _detect_pkg_manager()

    lines.append("[" + _("System") + "]")
    if distro:
        lines.append(f"{labeled(_('Distro'))} {distro}")
    if kernel_version:
        lines.append(f"{labeled(_('Kernel'))} {kernel_version}")
    if desktop:
        de_line = desktop + (f" ({session})" if session else "")
        lines.append(f"{labeled(_('Desktop'))} {de_line}")
    if pkg_mgr:
        lines.append(f"{labeled(_('Package Manager'))} {pkg_mgr}")
    if install_date:
        lines.append(f"{labeled(_('Install Date'))} {install_date}")
    if uptime:
        lines.append(f"{labeled(_('Uptime'))} {uptime}")
    lines.append("")


def _hardware_block(lines: list[str], data: dict[str, Any]) -> None:
    cpu = data.get("cpu") or {}
    memory = data.get("memory") or {}
    gpu = data.get("gpu") or {}
    disk_usage = data.get("disk_usage") or {}
    disk = data.get("disk") or {}
    audio = data.get("audio") or {}
    battery = ((data.get("battery") or {}).get("batteries") or [{}])[0]
    machine = data.get("machine") or {}

    lines.append("[" + _("Hardware") + "]")

    cpu_model = _str(cpu.get("model"))
    cores = cpu.get("cores")
    threads = cpu.get("threads")
    speed_max = cpu.get("speed_max")
    speed = f"{speed_max} MHz" if speed_max else ""
    if cpu_model or cores:
        bits = [cpu_model or "?"]
        if cores or threads:
            bits.append(f"{cores or '?'}c/{threads or '?'}t")
        if speed:
            bits.append(f"@ {speed}")
        lines.append(f"{labeled(_('CPU'))} {' '.join(bits)}")

    mem_total = _str(memory.get("total"))
    mem_used_pct = memory.get("used_percent")
    if mem_total:
        usage = (
            f" ({mem_used_pct:.0f}% used)"
            if isinstance(mem_used_pct, (int, float))
            else ""
        )
        lines.append(f"{labeled(_('RAM'))} {mem_total}{usage}")

    gpu_devices = list(_iter_devices(gpu, "devices"))
    for idx, dev in enumerate(gpu_devices, 1):
        rendered = _format_device_line(dev)
        if not rendered:
            continue
        label = labeled(_("GPU")) if len(gpu_devices) == 1 else labeled(f"GPU#{idx}")
        lines.append(f"{label} {rendered}")

    display_info = gpu.get("display_info") or {}
    server = _str(display_info.get("server"))
    server_v = _str(display_info.get("server_version"))
    compositor = _str(display_info.get("compositor"))
    active_gpu = _str(display_info.get("gpu"))
    driver_loaded = _str(display_info.get("driver_loaded"))
    if server or active_gpu:
        bits = []
        if server:
            bits.append(f"{server} v{server_v}" if server_v else server)
        if compositor:
            bits.append(f"compositor={compositor}")
        if driver_loaded:
            bits.append(f"loaded={driver_loaded}")
        if active_gpu:
            bits.append(f"active={active_gpu}")
        lines.append(f"{labeled(_('Display'))} {', '.join(bits)}")

    opengl = gpu.get("opengl") or {}
    renderer = _str(opengl.get("renderer"))
    if renderer:
        gl_v = _str(opengl.get("version"))
        lines.append(
            f"{labeled(_('OpenGL'))} {', '.join(v for v in (gl_v, renderer) if v)}"
        )

    disk_devices = list(_iter_devices(disk, "drives"))[:4]
    for dev in disk_devices:
        name = _str(dev.get("model")) or _str(dev.get("name"))
        size = _str(dev.get("size"))
        if not name and not size:
            continue
        lines.append(f"{labeled(_('Disk'))} {name} {size}".rstrip())

    if disk_usage.get("size"):
        device = _str(disk_usage.get("mount_point") or "/")
        lines.append(
            f"{labeled(_('Root Partition'))} {device} "
            f"{_str(disk_usage.get('size'))} "
            f"({_str(disk_usage.get('use_percent'))} used)"
        )

    audio_servers = _str(audio.get("server")) or _str(audio.get("api"))
    if audio_servers:
        lines.append(f"{labeled(_('Audio Server'))} {audio_servers}")
    for dev in _iter_devices(audio, "devices"):
        rendered = _format_device_line(dev)
        if rendered:
            lines.append(f"  - {rendered}")

    bat_status = _str(battery.get("status"))
    bat_charge = _str(battery.get("charge"))
    if bat_status or bat_charge:
        bits = [b for b in (bat_charge, bat_status) if b]
        lines.append(f"{labeled(_('Battery'))} {' '.join(bits)}")

    product = _str(machine.get("product"))
    vendor = _str(machine.get("system"))
    if product or vendor:
        lines.append(
            f"{labeled(_('Machine'))} {' '.join(b for b in (vendor, product) if b)}"
        )

    lines.append("")


def _network_bt_block(lines: list[str], data: dict[str, Any]) -> None:
    network = data.get("network") or {}
    bluetooth = data.get("bluetooth") or {}

    net_devices = list(_iter_devices(network, "devices"))
    bt_devices = list(_iter_devices(bluetooth, "devices"))
    if not net_devices and not bt_devices:
        return

    lines.append("[" + _("Network & Bluetooth") + "]")
    for dev in net_devices:
        rendered = _format_device_line(dev)
        if not rendered:
            continue
        kind = _network_kind(dev)
        iface = _str(dev.get("IF")) or _str(dev.get("name"))
        state = _str(dev.get("state"))
        suffix_bits = [b for b in (iface, state) if b]
        suffix = f" ({' '.join(suffix_bits)})" if suffix_bits else ""
        lines.append(f"{kind}: {rendered}{suffix}")

    for dev in bt_devices:
        rendered = _format_device_line(dev)
        if not rendered:
            continue
        state = _str(dev.get("state"))
        bt_v = _str(dev.get("bt_version"))
        extras = [b for b in (state, f"bt v{bt_v}" if bt_v else "") if b]
        suffix = f" ({', '.join(extras)})" if extras else ""
        lines.append(f"{labeled(_('Bluetooth'))} {rendered}{suffix}")
    lines.append("")


def _network_kind(device: dict[str, Any]) -> str:
    name = _str(device.get("name")).lower() + " " + _str(device.get("IF")).lower()
    if any(k in name for k in ("wireless", "wi-fi", "wifi", "wlan", "wlp", "wlx")):
        return _("Wi-Fi")
    if any(k in name for k in ("ethernet", "gigabit", "lan ", "enp", "enx", "eth")):
        return _("Ethernet")
    return _("Network")


def _format_device_line(device: dict[str, Any]) -> str:
    """Render `vendor name [chip_id] driver=X` for any inxi-shaped device."""
    vendor = _str(device.get("vendor"))
    name = _str(device.get("name")) or _str(device.get("model"))
    chip = _str(device.get("chip_id"))
    driver = _str(device.get("driver"))
    driver_v = _str(device.get("driver_version") or device.get("v"))

    if not (name or vendor or chip):
        return ""

    label_bits: list[str] = []
    if vendor and name and vendor.lower() not in name.lower():
        label_bits.append(f"{vendor} {name}")
    else:
        label_bits.append(name or vendor)
    if chip:
        label_bits.append(f"[{chip}]")
    if driver:
        drv = f"driver={driver}"
        if driver_v:
            drv += f" {driver_v}"
        label_bits.append(drv)
    return " ".join(label_bits)


def _drivers_block(lines: list[str], data: dict[str, Any]) -> None:
    mhwd = data.get("mhwd") or {}
    drivers_raw = _str(mhwd.get("installed_drivers"))
    kernels_raw = _str(mhwd.get("installed_kernels"))

    drivers = _parse_mhwd_names(drivers_raw)
    kernels = _parse_mhwd_names(kernels_raw)

    if not drivers and not kernels:
        return

    lines.append("[" + _("Drivers") + "]")
    if drivers:
        lines.append(f"{_('mhwd:')} {', '.join(drivers)}")
    if kernels:
        lines.append(f"{labeled(_('Kernels'))} {', '.join(kernels)}")
    lines.append("")


def _bus_block(lines: list[str], data: dict[str, Any]) -> None:
    """Embed lspci/lsusb output collected by AiDiagnosticsCollector."""
    diag = data.get("ai_diag") or {}
    lspci = _str(diag.get("lspci")) if isinstance(diag, dict) else ""
    lsusb = _str(diag.get("lsusb")) if isinstance(diag, dict) else ""
    if not lspci and not lsusb:
        return
    if lspci:
        lines.append(_("[PCI bus: lspci]"))
        lines.extend(lspci.splitlines())
        lines.append("")
    if lsusb:
        lines.append(_("[USB bus: lsusb]"))
        lines.extend(lsusb.splitlines())
        lines.append("")


def _errors_block(
    lines: list[str],
    data: dict[str, Any],
    kind: str,
) -> None:
    # The diagnostics' copy of the logs, which hides connection and Bluetooth
    # device names; data["logs"] keeps them for the report.
    diag = data.get("ai_diag") or {}
    if kind == "dmesg":
        title = _("[Recent errors: dmesg]")
        clean = [
            line
            for line in _str(diag.get("dmesg_err")).splitlines()
            if line != TRUNCATED_MARK
        ]
    else:
        title = _("[Recent errors: journal]")
        clean = [
            _JOURNAL_PREFIX_RE.sub("", line)
            for line in _str(diag.get("journal_err")).splitlines()
            if line != TRUNCATED_MARK
        ]

    deduped = _dedupe_errors(clean, MAX_ERROR_LINES)
    if not deduped:
        return

    lines.append(title)
    for entry in deduped:
        lines.append(f"- {entry}")
    lines.append("")


def _dedupe_errors(raw_lines: Iterable[str], limit: int) -> list[str]:
    """Keep the last `limit` unique error-shaped lines, normalized for dedup."""
    keep: dict[str, str] = {}
    # Redacted whole, before the cut, which could leave half an address behind;
    # one pass over the block costs a fraction of one per line.
    for raw_line in redact_identifiers("\n".join(raw_lines)).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("--"):
            continue
        if len(line) > MAX_LINE_LEN:
            line = line[:MAX_LINE_LEN] + "…"
        key = _normalize_for_dedup(line)
        if not key:
            continue
        # A repeated error moves to the end, so the newest stay in the window.
        keep.pop(key, None)
        keep[key] = line
    return list(keep.values())[-limit:]


def _normalize_for_dedup(line: str) -> str:
    text = _PID_RE.sub("[PID]", line)
    text = _HEX_ADDR_RE.sub("0xADDR", text)
    text = re.sub(r"\b\d+\b", "N", text)
    return text.lower().strip()


@functools.cache
def _login_re() -> re.Pattern[str] | None:
    """Match user@host for this machine's hostname (PipeWire clients, prompts).

    Only the "@host" form is safe: a bare hostname such as "i5" or "linux"
    also occurs in CPU models and package names.
    """
    hostname = socket.gethostname()
    if not hostname or hostname == "localhost":
        return None
    return re.compile(rf"[\w.-]+@{re.escape(hostname)}\b")


# Logins that are also ordinary words, or the distribution's name a live
# session may use (it fills repository addresses): matched only as a path component.
_WORD_LOGINS = frozenset(
    {"admin", "biglinux", "guest", "linux", "live", "manjaro", "root", "test", "user"}
)


# A USB host controller's serial file holds its PCI address, no secret.
_PCI_ADDRESS_RE = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-9a-f]")


# udev's database is world-readable and holds every disk's serial, SATA's
# included, which sysfs gives only root; USB devices keep theirs in sysfs.
UDEV_DATA = "/run/udev/data"
USB_DEVICES = "/sys/bus/usb/devices"
# Journal paths, boot entries and the kernel command line carry it as 32 hex
# digits, a form _UUID_RE does not match.
MACHINE_ID = "/etc/machine-id"


@functools.cache
def machine_serials() -> frozenset[str]:
    """The serial numbers of this machine's disks and USB devices.

    Logs and device names repeat them without a label, as in PipeWire's
    alsa_input.usb-Vendor_Model_<serial>-02. Cached until the next collection
    clears it.
    """
    values = []
    for path in glob.glob(f"{UDEV_DATA}/b*"):
        try:
            with open(path, encoding="utf-8", errors="replace") as record:
                values += [
                    line.removeprefix("E:ID_SERIAL_SHORT=").strip()
                    for line in record
                    if line.startswith("E:ID_SERIAL_SHORT=")
                ]
        except OSError:
            continue
    for path in glob.glob(f"{USB_DEVICES}/*/serial"):
        try:
            with open(path, encoding="utf-8", errors="replace") as serial_file:
                values.append(serial_file.read().strip())
        except OSError:
            continue
    return frozenset(
        serial
        for serial in values
        if _echoes_as_serial(serial) and not _PCI_ADDRESS_RE.fullmatch(serial)
    )


@functools.cache
def machine_id() -> str | None:
    """This installation's systemd machine id; None on a system without one."""
    try:
        with open(MACHINE_ID, encoding="ascii", errors="replace") as machine_id_file:
            return machine_id_file.read().strip() or None
    except OSError:
        return None


def _echoes_as_serial(value: str) -> bool:
    """Whether value is distinct enough to replace wherever it appears unlabeled;
    cheap USB devices report "00000000", which fills memory addresses."""
    return (
        len(value) >= _SERIAL_ECHO_MIN_LEN
        and any(char.isdigit() for char in value)
        and len(set(value)) > 1
    )


def _redact_values(text: str, serials: Iterable[str]) -> str:
    """Replace each serial where it stands alone: not inside a longer run of
    letters and digits (an address) or after a dot (a version, 6.12.123456)."""
    alternatives = "|".join(
        re.escape(serial) for serial in sorted(serials, key=len, reverse=True)
    )
    if not alternatives:
        return text
    return re.sub(
        rf"(?<![0-9A-Za-z.])(?:{alternatives})(?![0-9A-Za-z])", "<serial>", text
    )


def _login_word_re() -> re.Pattern[str] | None:
    """Match this account's login name: as a whole word (fstab username=, journal
    "for user ..."), or only as a path component when it is short or a common word."""
    try:
        login = getpass.getuser()
    except (OSError, KeyError):
        return None
    name = re.escape(login)
    # systemd names mount units after the path: home-<login>-x.mount, run-media-<login>-....
    unit = rf"|(?<=home-){name}(?=[-.\\])|(?<=media-){name}(?=[-.\\])"
    if len(login) < 3 or login.lower() in _WORD_LOGINS:
        return re.compile(rf"(?<=/){name}(?![\w.-]){unit}")
    return re.compile(rf"(?<![\w.-]){name}(?![\w-]){unit}")


def redact_identifiers(value: Any) -> Any:
    """Replace MAC and IP addresses, serial numbers, UUIDs, the login and the hostname in every string of value."""
    if isinstance(value, str):
        text = _MAC_RE.sub("<mac>", value)
        text = _MAC_IFNAME_RE.sub(r"\1x<mac>", text)
        text = _DISK_ID_RE.sub(r"\1<serial>", text)
        text = _UUID_ASSIGNMENT_RE.sub(r"\1<uuid>", text)
        text = _UUID_PATH_RE.sub(r"\1<uuid>", text)
        text = _MBR_SIGNATURE_RE.sub(r"\1<uuid>", text)
        text = _UUID_RE.sub("<uuid>", text)
        installation = machine_id()
        if installation is not None:
            text = re.sub(
                re.escape(installation), "<machine-id>", text, flags=re.IGNORECASE
            )
        text = _JOURNAL_HOST_RE.sub(r"\1<hostname>", text)
        login = _login_re()
        if login is not None:
            text = login.sub("<user>@<hostname>", text)
        text = _NIX_USER_RE.sub(r"\1<user>", text)
        text = _HOMEDIR_RE.sub("/home/<user>", text)
        login_word = _login_word_re()
        if login_word is not None:
            text = login_word.sub("<user>", text)
        text = _MEDIA_VOLUME_RE.sub(r"\1<uuid>", text)
        text = _IPV4_RE.sub("<ipv4>", text)
        text = _IPV6_RE.sub("<ipv6>", text)
        text = _redact_values(text, machine_serials())
        labeled_serials = {
            match.group(2).strip() for match in _SERIAL_RE.finditer(text)
        }
        text = _redact_values(
            text,
            (
                serial
                for serial in labeled_serials
                if not serial.startswith("<") and _echoes_as_serial(serial)
            ),
        )
        return _SERIAL_RE.sub(r"\1<serial>", text)
    if isinstance(value, dict):
        redacted = {}
        for key, item in value.items():
            if key in _IDENTIFIER_KEYS and item not in (None, "", [], {}):
                redacted[key] = _FILTERED
            elif key == "v" or str(key).endswith("version"):
                # A version field holds no identifier; "1.14.0.0" is no address.
                redacted[key] = item
            else:
                redacted[key] = redact_identifiers(item)
        return redacted
    if isinstance(value, list):
        return [redact_identifiers(item) for item in value]
    return value


def _truncate(text: str, max_bytes: int) -> str:
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text
    cut = encoded[: max_bytes - 32].decode("utf-8", errors="ignore")
    return cut.rstrip() + "\n…[truncated]\n"


def _detect_pkg_manager() -> str:
    for binary, label in _PKG_MANAGERS:
        if shutil.which(binary) or os.path.exists(f"/usr/bin/{binary}"):
            return label
    return ""


def _parse_mhwd_names(raw: str) -> list[str]:
    if not raw:
        return []
    names: list[str] = []
    for line in map(str.strip, raw.splitlines()):
        if not line or line.startswith(("NAME", "-", "=", ">", "Warning")):
            continue
        first = line.split()[0]
        if first and not set(first) <= {"-", "="} and first not in names:
            names.append(first)
    return names[:8]


def _iter_devices(section: dict[str, Any], key: str) -> Iterable[dict[str, Any]]:
    devices = section.get(key)
    if isinstance(devices, list):
        for dev in devices:
            if isinstance(dev, dict):
                yield dev


def _str(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text in ("", "N/A", "Unknown", "?", "None"):
        return ""
    return text
