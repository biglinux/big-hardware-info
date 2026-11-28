"""Command output highlighting shared by the window and the HTML report."""

from __future__ import annotations

import pytest

from big_hardware_info.export.report_markup import highlight as _highlight
from big_hardware_info.terminal_syntax import detect_content_type, winning_tags


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Module                  Size  Used by\nsnd   1  0", "lsmod"),
        ("UUID=1234-ABCD /boot vfat defaults 0 2", "fstab"),
        ("00:02.0 VGA compatible controller [0300]: Intel", "lspci"),
        ("Nov 27 14:16:00 host kernel: usb 1-2: reset", "journalctl"),
        ("BOOT_IMAGE=/boot/vmlinuz root=UUID=abc rw quiet", "cmdline"),
        ("[    1.234] usb 1-2: new device", "dmesg"),
        ("hello world", "generic"),
    ],
)
def test_detects_command(text: str, kind: str) -> None:
    assert detect_content_type(text) == kind


def test_later_tag_wins_overlap() -> None:
    runs = winning_tags("disk /dev/sda1 FAILED")
    assert ("/dev/sda1", "path") in runs
    assert ("FAILED", "error") in runs
    assert "".join(text for text, _tag in runs) == "disk /dev/sda1 FAILED"


def test_report_escapes_highlighted_output() -> None:
    html = _highlight("&lt;file system&gt; /dev/sda1 error")
    assert "&lt;file system&gt;" in html
    assert "<span class=p>/dev/sda1</span>" in html
    assert "<span class=e>error</span>" in html
