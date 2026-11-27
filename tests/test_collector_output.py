"""What SystemCollector and LogsCollector put into a report."""

from __future__ import annotations

from unittest.mock import patch

from big_hardware_info.collectors.logs_collector import JOURNAL_MAX_LINES, LogsCollector
from big_hardware_info.collectors.system_collector import SystemCollector

# mount.cifs(8): password, password2 and their aliases pass, pass2 carry credentials,
# and a literal comma inside a value is written as ",,".
FSTAB = (
    "# <file system> <dir> <type> <options> <dump> <pass>\n"
    "UUID=1234-ABCD /boot/efi vfat umask=0077 0 2\n"
    "//nas/share /mnt/nas cifs username=bob,password=hun,,ter2,uid=1000 0 0\n"
    "//nas/b /mnt/b cifs pass=s3cret,password2=other 0 0\n"
    "//nas/c /mnt/c cifs pass2=second 0 0\n"
)


def test_fstab_credentials_masked() -> None:
    collector = SystemCollector()
    with patch.object(collector, "read_file", return_value=FSTAB):
        fstab = collector.collect_fstab()

    published = fstab["raw"] + repr(fstab["entries"])
    for secret in ("hun", "ter2", "s3cret", "other", "second"):
        assert secret not in published
    assert "username=bob,password=<password>,uid=1000" in fstab["raw"]
    assert fstab["entries"][1]["options"] == "username=bob,password=<password>,uid=1000"
    assert fstab["entries"][0]["options"] == "umask=0077"


def test_mhwd_kernels_without_drivers() -> None:
    collector = SystemCollector()
    replies = {
        ("mhwd", "-li"): (False, "", "error"),
        ("mhwd-kernel", "-li"): (True, "\x1b[1m* linux612\x1b[0m", ""),
    }
    with (
        patch.object(
            collector, "command_exists", side_effect=lambda name: name != "big-drivers"
        ),
        patch.object(
            collector, "run_command", side_effect=lambda cmd, **_: replies[tuple(cmd)]
        ),
    ):
        mhwd = collector.collect_mhwd()

    assert mhwd["installed_kernels"] == "* linux612"


def test_journal_read_is_bounded() -> None:
    # A coredump entry spans its whole stack trace: -n alone counts entries.
    output = "\n".join(
        f"Nov 27 14:16:{n % 60:02} host app[1]: frame #{n}"
        for n in range(3 * JOURNAL_MAX_LINES)
    )
    collector = LogsCollector()
    with (
        patch.object(collector, "command_exists", return_value=True),
        patch.object(collector, "run_command", return_value=(True, output, "")) as run,
    ):
        journal = collector.collect_journal_errors()

    argv = run.call_args.args[0]
    assert argv[argv.index("-n") + 1] == str(JOURNAL_MAX_LINES)
    assert "--truncate-newline" in argv
    assert len(journal["raw"].splitlines()) == JOURNAL_MAX_LINES
    assert journal["raw"].endswith(f"frame #{3 * JOURNAL_MAX_LINES - 1}")


# lpstat output under LC_ALL=C, as BaseCollector runs it.
LPSTAT_P = (
    "printer Office is idle.  enabled since Thu 27 Nov 2026 10:00:00\n"
    "printer Label now printing Label-12.  enabled since Thu 27 Nov 2026 10:05:00\n"
    "printer Old disabled since Wed 26 Nov 2026 09:00:00 -\n"
    "\treason unknown\n"
)
LPSTAT_S = "system default destination: Office\ndevice for Office: ipp://printer.local/ipp/print\n"


def test_printer_queues_parsed() -> None:
    collector = SystemCollector()
    replies = {
        ("lpstat", "-p"): (True, LPSTAT_P, ""),
        ("lpstat", "-s"): (True, LPSTAT_S, ""),
    }
    with (
        patch.object(
            collector, "command_exists", side_effect=lambda name: name == "lpstat"
        ),
        patch.object(
            collector, "run_command", side_effect=lambda cmd, **_: replies[tuple(cmd)]
        ),
    ):
        printer = collector.collect_printer()

    assert printer["queues"] == [
        {"name": "Office", "state": "idle", "enabled": True},
        {"name": "Label", "state": "printing", "enabled": True},
        {"name": "Old", "state": "disabled", "enabled": False},
    ]
    assert printer["default"] == "Office"
