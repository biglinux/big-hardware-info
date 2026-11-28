"""Syntax highlighting of command output, as tagged character ranges.

The window applies the ranges as GtkTextTags and the HTML report as spans;
both read the same ranges, so a pattern changes the two alike. Ranges can
overlap: where they do, the tag later in TAGS wins, as GTK gives a tag
created later the higher priority.
"""

from __future__ import annotations

import re
from collections.abc import Callable

TAGS = (
    "path",
    "number",
    "keyword",
    "comment",
    "success",
    "warning",
    "error",
    "osname",
)

Span = tuple[int, int, str]


class _Spans(list):
    """Ranges collected while walking one text."""

    def pattern(
        self, line: str, pattern: str, tag: str, offset: int, flags: int = 0
    ) -> None:
        for match in re.finditer(pattern, line, flags):
            self.add(offset + match.start(), offset + match.end(), tag)

    def group(self, match: re.Match[str], group: int, tag: str, offset: int) -> None:
        if match.group(group):
            self.add(offset + match.start(group), offset + match.end(group), tag)

    def add(self, start: int, end: int, tag: str) -> None:
        if end > start:
            self.append((start, end, tag))


def _lines(text: str):
    """Yield each line with its offset in text."""
    offset = 0
    for line in text.split("\n"):
        yield line, offset
        offset += len(line) + 1


def detect_content_type(text: str) -> str:
    """Name the command whose output text looks like, or "generic"."""
    lines = text.strip().split("\n")

    if any(
        "Module" in line and "Size" in line and "Used" in line for line in lines[:3]
    ):
        return "lsmod"
    for line in lines[:10]:
        if ("UUID=" in line or "LABEL=" in line) and any(
            fs in line
            for fs in ("ext4", "btrfs", "xfs", "vfat", "ntfs", "swap", "tmpfs")
        ):
            return "fstab"
        if line.strip().startswith("#") and "fstab" in line.lower():
            return "fstab"
    if any(
        re.match(r"^[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F]", line)
        for line in lines[:3]
    ):
        return "lspci"
    if any(
        "Device Descriptor:" in line or "bDescriptorType" in line for line in lines[:10]
    ):
        return "lsusb_v"
    if any(
        "Driver Info:" in line or "Driver name" in line or "v4l2" in line.lower()
        for line in lines[:5]
    ):
        return "v4l2"
    if any(
        "BootCurrent:" in line or "BootOrder:" in line or line.startswith("Boot0")
        for line in lines[:5]
    ):
        return "efibootmgr"
    if any("CPU" in line for line in lines[:2]) and any(
        "IO-APIC" in line or "PCI-MSI" in line for line in lines[:10]
    ):
        return "interrupts"
    if any(
        re.match(r"^[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+\S+", line)
        for line in lines[:5]
    ):
        return "journalctl"
    if len(lines) == 1 and ("BOOT_IMAGE=" in text or "root=" in text):
        return "cmdline"
    if any(
        re.match(r"^\[\s*[\d\+\.,]+\s*\]", line)
        or re.match(r"^\[[a-z]{3}\d{2}\s", line)
        for line in lines[:5]
    ):
        return "dmesg"
    return "generic"


# Longest first, so "noatime" is not read as "atime" inside it.
_MOUNT_OPTIONS = (
    "x-systemd.idle-timeout",
    "x-systemd.automount",
    "compress-force",
    "nospace_cache",
    "space_cache",
    "skip_balance",
    "flushoncommit",
    "metadata_ratio",
    "autodefrag",
    "noautodefrag",
    "nodiratime",
    "strictatime",
    "credentials",
    "clear_cache",
    "subvolid",
    "relatime",
    "noatime",
    "defaults",
    "compress",
    "nodiscard",
    "nobarrier",
    "lazytime",
    "recovery",
    "degraded",
    "dirsync",
    "barrier",
    "discard",
    "nofail",
    "subvol",
    "noexec",
    "nosuid",
    "noauto",
    "nouser",
    "errors",
    "umask",
    "dmask",
    "fmask",
    "nodev",
    "owner",
    "group",
    "users",
    "async",
    "noacl",
    "exec",
    "suid",
    "user",
    "auto",
    "sync",
    "mode",
    "vers",
    "zstd",
    "lzo",
    "zlib",
    "uid",
    "gid",
    "acl",
    "sec",
    "ssd",
    "nossd",
    "rw",
    "ro",
)
_MOUNT_OPTION_RES = tuple(
    re.compile(f"(?:^|,|\\s)({re.escape(option)})(=[^,\\s]*)?(?=,|\\s|$)")
    for option in _MOUNT_OPTIONS
)
_FILESYSTEMS = (
    r"(?<=\s)(ext4|ext3|ext2|btrfs|xfs|ntfs|ntfs3|vfat|fat32|exfat|swap|tmpfs|proc"
    r"|sysfs|cifs|nfs|nfs4|overlay|squashfs)(?=\s)"
)


def _fstab(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        if line.strip().startswith("#"):
            spans.add(offset, offset + len(line), "comment")
            continue
        for match in re.finditer(r"(UUID=)([0-9a-fA-F-]+)", line):
            spans.group(match, 1, "keyword", offset)
            spans.group(match, 2, "number", offset)
        for match in re.finditer(r"(LABEL=)([^\s]+)", line):
            spans.group(match, 1, "keyword", offset)
            spans.group(match, 2, "number", offset)
        spans.pattern(line, r"(?<=\s)(\/[^\s,]*)", "path", offset)
        spans.pattern(line, _FILESYSTEMS, "keyword", offset)
        for option_re in _MOUNT_OPTION_RES:
            for match in option_re.finditer(line):
                spans.group(match, 1, "keyword", offset)
                spans.group(match, 2, "number", offset)
        for match in re.finditer(r"\s+(\d)\s+(\d)\s*$", line):
            spans.group(match, 1, "number", offset)
            spans.group(match, 2, "number", offset)


def _lsmod(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        stripped = line.strip()
        if stripped.startswith("Module") and "Size" in stripped and "Used" in stripped:
            spans.add(offset, offset + len(line), "comment")
            continue
        parts = line.split()
        if len(parts) < 3 or not (parts[1].isdigit() and parts[2].isdigit()):
            continue
        position = 0
        for part, tag in zip(parts[:3], ("keyword", "number", "number"), strict=True):
            position = line.find(part, position)
            spans.add(offset + position, offset + position + len(part), tag)
            position += len(part)
        if len(parts) > 3:
            for dependency in parts[3].split(","):
                if not dependency:
                    continue
                position = line.find(dependency, position)
                spans.add(
                    offset + position, offset + position + len(dependency), "path"
                )
                position += len(dependency)


_LSPCI_DEVICE_TYPES = (
    r"\b(Host bridge|PCI bridge|USB controller|VGA compatible controller|Audio device"
    r"|SATA controller|ISA bridge|SMBus|Communication controller|Ethernet controller"
    r"|Non-Volatile memory controller|Network controller|Serial bus controller"
    r"|Signal processing controller|System peripheral|Memory controller"
    r"|Encryption controller)\b"
)
_VENDORS = (
    r"\b(Intel|NVIDIA|AMD|Realtek|Samsung|Kingston|Broadcom|Qualcomm|Marvell|ASMedia"
    r"|JMicron|VIA|SanDisk|Western Digital|Seagate|Micron|SK hynix|Crucial|Corsair"
    r"|ASUS|Gigabyte|MSI)\b"
)


def _lspci(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        spans.pattern(
            line, r"^([0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F])", "number", offset
        )
        spans.pattern(line, r"(\[[0-9a-fA-F]{4}\])", "comment", offset)
        spans.pattern(line, r"(\[[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\])", "number", offset)
        spans.pattern(line, r"(\(rev\s+[0-9a-fA-F]+\))", "comment", offset)
        spans.pattern(line, _LSPCI_DEVICE_TYPES, "keyword", offset)
        spans.pattern(line, _VENDORS, "keyword", offset, re.IGNORECASE)


def _dmesg(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        spans.pattern(line, r"^(\[\s*[\d\+\.,]+\s*\])", "comment", offset)
        spans.pattern(
            line, r"^(\[[a-z]{3}\d{2}\s+[\d:]+\])", "comment", offset, re.IGNORECASE
        )
        spans.pattern(
            line,
            r"\b(error|fail|failed|failure|fatal|critical|panic|oops|bug|corrupt|invalid)\b",
            "error",
            offset,
            re.IGNORECASE,
        )
        spans.pattern(
            line,
            r"\b(warning|warn|deprecated|timeout|retry|retrying)\b",
            "warning",
            offset,
            re.IGNORECASE,
        )
        spans.pattern(
            line,
            r"\b(enabled|initialized|registered|loaded|started|ready|connected"
            r"|authenticated|associated)\b",
            "success",
            offset,
            re.IGNORECASE,
        )
        spans.pattern(
            line, r"\b(eth\d+|wlan\d+|wlp\d+s\d+|enp\d+s\d+|lo)\b", "path", offset
        )
        spans.pattern(
            line,
            r"\b(nvidia|amdgpu|i915|nouveau|radeon|iwlwifi|iwlmvm|r8169|e1000e|ath9k"
            r"|ath10k|btusb|bluetooth|usb|pci|acpi|drm)\b",
            "keyword",
            offset,
            re.IGNORECASE,
        )


def _v4l2(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        match = re.match(r"^(\s*)(\w[\w\s/]+)(\s*:\s*)(.*)$", line)
        if match:
            spans.group(match, 2, "keyword", offset)
            spans.group(match, 4, "number", offset)
        spans.pattern(
            line,
            r"^(\s+)(Video Capture|Metadata Capture|Streaming|Extended Pix Format"
            r"|Device Capabilities)",
            "keyword",
            offset,
        )
        spans.pattern(line, r"(usb-[^\s,]+)", "path", offset)
        spans.pattern(line, r"\b(0x[0-9a-fA-F]+)\b", "number", offset)
        spans.pattern(line, r"'([A-Z0-9]{4})'", "keyword", offset)


def _lsusb_v(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        if line.startswith("Bus "):
            for name in ("Bus", "Device"):
                for match in re.finditer(rf"({name}\s+)(\d+)", line):
                    spans.group(match, 1, "keyword", offset)
                    spans.group(match, 2, "number", offset)
            for match in re.finditer(r"(ID\s+)([0-9a-fA-F]{4}:[0-9a-fA-F]{4})", line):
                spans.group(match, 2, "number", offset)
            continue
        spans.pattern(
            line, r"^(\s+)(b\w+|i\w+|wMaxPacketSize|bmAttributes)", "keyword", offset
        )
        spans.pattern(line, r"\b(0x[0-9a-fA-F]+)\b", "number", offset)
        spans.pattern(
            line,
            r"\b(Hub|Human Interface Device|Mass Storage|Video|Audio|Wireless Controller"
            r"|Vendor Specific)\b",
            "keyword",
            offset,
        )


def _efibootmgr(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        if not line.startswith("Boot"):
            for match in re.finditer(
                r"^(BootCurrent|Timeout|BootOrder)(:?\s*)(.*)$", line
            ):
                spans.group(match, 1, "keyword", offset)
                spans.group(match, 3, "number", offset)
            continue
        for match in re.finditer(r"^(Boot)([0-9A-Fa-f]{4})", line):
            spans.group(match, 1, "keyword", offset)
            spans.group(match, 2, "number", offset)
        for match in re.finditer(
            r"^Boot[0-9A-Fa-f]{4}(\*)?\s+([^\t]+?)(?:\t|\s{2,}|HD\(|BBS\(|$)", line
        ):
            spans.group(match, 1, "success", offset)
            name = (match.group(2) or "").strip()
            if name:
                start = line.find(name, match.start(2))
                spans.add(offset + start, offset + start + len(name), "osname")
        spans.pattern(line, r"(HD\([^)]+\))", "comment", offset)
        spans.pattern(line, r"(/|\\)(EFI[^\s]*\.efi)", "path", offset, re.IGNORECASE)
        spans.pattern(line, r"(BBS\([^)]+\))", "comment", offset)


def _interrupts(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        if line.strip().startswith("CPU"):
            spans.add(offset, offset + len(line), "comment")
            continue
        for match in re.finditer(r"^(\s*)(\d+)(:)", line):
            spans.group(match, 2, "number", offset)
        spans.pattern(
            line,
            r"\b(IO-APIC|PCI-MSI|DMAR-MSI|IR-PCI-MSI|XT-PIC|NMI|LOC|SPU|PMI|IWI|RTR|RES"
            r"|CAL|TLB)\b",
            "keyword",
            offset,
        )
        spans.pattern(line, r"\b(edge|fasteoi|level)\b", "path", offset)
        spans.pattern(
            line,
            r"(xhci_hcd|i915|nvme\S*|ahci\S*|snd_\S+|i8042|rtc0|acpi|timer|iwlwifi"
            r"|eth\d+|wlan\d+)",
            "keyword",
            offset,
        )


def _journalctl(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        spans.pattern(
            line, r"^([A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})", "comment", offset
        )
        for match in re.finditer(
            r"^[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+(\S+)", line
        ):
            spans.group(match, 1, "path", offset)
        for match in re.finditer(r"(\w+)\[(\d+)\]:", line):
            spans.group(match, 1, "keyword", offset)
            spans.group(match, 2, "number", offset)
        spans.pattern(line, r"<(info|notice|debug)>", "path", offset, re.IGNORECASE)
        spans.pattern(line, r"<(warn|warning)>", "warning", offset, re.IGNORECASE)
        spans.pattern(
            line,
            r"<(err|error|crit|critical|alert|emerg)>",
            "error",
            offset,
            re.IGNORECASE,
        )
        spans.pattern(
            line, r"\b(error|failed|failure|fail)\b", "error", offset, re.IGNORECASE
        )
        spans.pattern(
            line,
            r"\b(started|finished|success|connected|enabled)\b",
            "success",
            offset,
            re.IGNORECASE,
        )
        spans.pattern(line, r"(\S+\.service)", "keyword", offset)


def _cmdline(spans: _Spans, text: str) -> None:
    for line, offset in _lines(text):
        for match in re.finditer(r"(BOOT_IMAGE=)([^\s]+)", line):
            spans.group(match, 1, "keyword", offset)
            spans.group(match, 2, "path", offset)
        for match in re.finditer(r"(root=)(UUID=)?([^\s]+)", line):
            spans.group(match, 1, "keyword", offset)
            spans.group(match, 2, "keyword", offset)
            spans.group(match, 3, "number", offset)
        for match in re.finditer(r"(rootflags=)([^\s]+)", line):
            spans.group(match, 1, "keyword", offset)
            spans.group(match, 2, "number", offset)
        spans.pattern(line, r"(?<=\s)(quiet|splash|ro|rw)(?=\s|$)", "keyword", offset)
        for match in re.finditer(r"(?<=\s)(\w+\.?\w*)=([^\s]+)", line):
            spans.group(match, 1, "keyword", offset)
            spans.group(match, 2, "number", offset)


_GENERIC_PATTERNS = (
    (r"(#.*$)", "comment", 0),
    (
        (
            r"(/dev/\S+|/etc/\S+|/sys/\S+|/proc/\S+|/var/\S+|/boot/\S+|/home/\S+|/mnt/\S+"
            r"|/media/\S+|/run/\S+)"
        ),
        "path",
        0,
    ),
    (r"(/[\w/\-\.]+)", "path", 0),
    (r"(https?://\S+)", "comment", 0),
    (r"(\(rev\s+[0-9a-fA-F]+\))", "comment", 0),
    (r"(\[[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\])", "number", 0),
    (r"([0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F])", "number", 0),
    (r"(ID\s+[0-9a-fA-F]{4}:[0-9a-fA-F]{4})", "number", 0),
    (r"([0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){2,})", "number", 0),
    (r"(0x[0-9a-fA-F]+)", "number", 0),
    (
        r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})",
        "number",
        0,
    ),
    (r"\b(\d+[KMGT]i?B?)\b", "number", 0),
    (r"\b(\d+[KMGT]?Hz)\b", "number", 0),
    (r"\b(\d+°C)\b", "number", 0),
    (
        (
            r"\b(enabled|UP|OK|PASSED|active|running|idle|mounted|connected|unblocked"
            r"|authenticated|associated)\b"
        ),
        "success",
        re.IGNORECASE,
    ),
    (
        (
            r"\b(disabled|dormant|suspended|warning|warn|deprecated|unmounted|disconnected"
            r"|blocked)\b"
        ),
        "warning",
        0,
    ),
    (
        r"\b(DOWN|FAILED|error|fail|failed|fatal|critical|inactive|missing|unavailable)\b",
        "error",
        re.IGNORECASE,
    ),
    (r"(Bus\s+\d+)", "keyword", 0),
    (r"(Device\s+\d+:?)", "keyword", 0),
    (
        (
            r"\b(Host|bridge|controller|Intel|AMD|NVIDIA|Realtek|Samsung|Kingston|USB|PCI|SATA"
            r"|NVMe|ACPI|GPU|CPU|RAM|SSD|HDD|AHCI|Bluetooth|Linux)\b"
        ),
        "keyword",
        0,
    ),
)


def _generic(spans: _Spans, text: str) -> None:
    for pattern, tag, flags in _GENERIC_PATTERNS:
        spans.pattern(text, pattern, tag, 0, re.MULTILINE | flags)


_HIGHLIGHTERS: dict[str, Callable[[_Spans, str], None]] = {
    "fstab": _fstab,
    "lsmod": _lsmod,
    "lspci": _lspci,
    "dmesg": _dmesg,
    "v4l2": _v4l2,
    "lsusb_v": _lsusb_v,
    "efibootmgr": _efibootmgr,
    "interrupts": _interrupts,
    "journalctl": _journalctl,
    "cmdline": _cmdline,
    "generic": _generic,
}


def highlight_spans(text: str) -> list[Span]:
    """Return (start, end, tag) ranges to color in text."""
    spans = _Spans()
    _HIGHLIGHTERS[detect_content_type(text)](spans, text)
    return spans


def winning_tags(text: str) -> list[tuple[str, str | None]]:
    """Split text into runs, each with the tag that colors it (or None).

    Where ranges overlap, the tag later in TAGS wins.
    """
    rank = {tag: index for index, tag in enumerate(TAGS)}
    painted = [-1] * len(text)
    for start, end, tag in highlight_spans(text):
        level = rank[tag]
        for position in range(start, end):
            painted[position] = max(painted[position], level)
    runs: list[tuple[str, str | None]] = []
    start = 0
    for position in range(1, len(text) + 1):
        if position == len(text) or painted[position] != painted[start]:
            level = painted[start]
            runs.append((text[start:position], TAGS[level] if level >= 0 else None))
            start = position
    return runs
