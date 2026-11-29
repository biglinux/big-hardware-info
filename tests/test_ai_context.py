"""Tests for the identifier redaction shared by exports and the AI context."""

from collections.abc import Iterator
from unittest.mock import patch

import pytest

from big_hardware_info import ai_context
from big_hardware_info.ai_context import (
    build_ai_support_context_text,
    redact_identifiers,
)
from big_hardware_info.ai_prompts import build_prompts


@pytest.fixture(autouse=True)
def _hostname() -> Iterator[None]:
    ai_context._login_re.cache_clear()
    with patch("socket.gethostname", return_value="desk-7"):
        yield
    ai_context._login_re.cache_clear()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "  iSerial                 3 408D5CBF949DE850F91019B3",
            "  iSerial                 3 <serial>",
        ),
        ("\tSerial           : SN0001", "\tSerial           : <serial>"),
        ("usb 1-2: SerialNumber: 408D5CBF", "usb 1-2: SerialNumber: <serial>"),
        (
            "Capabilities: [140] Device Serial Number 9c-6b-00-ff-ff-3b-a0-ca",
            "Capabilities: [140] Device Serial Number <serial>",
        ),
        ("E: ID_SERIAL_SHORT=408D5CBF", "E: ID_SERIAL_SHORT=<serial>"),
        ("link/ether 9c:6b:00:3b:a0:ca brd", "link/ether <mac> brd"),
        ("Boot0003* PXE MAC(9c6b003ba0ca,0)", "Boot0003* PXE MAC(<mac>,0)"),
        ("inet 192.168.1.41/24", "inet <ipv4>/24"),
        ("inet6 2804:7f74:be8:5200:436c:35b9:c74d:b023/64", "inet6 <ipv6>/64"),
        ("inet6 fe80::539:40f2:324c:26ca/64", "inet6 <ipv6>/64"),
        ("tailscale fd7a:115c:a1e0::6 up", "tailscale <ipv6> up"),
        (
            "r8152 enx00e04c680123: renamed from eth0",
            "r8152 enx<mac>: renamed from eth0",
        ),
        ("bluez_output.9C_6B_00_3B_A0_CA.1", "bluez_output.<mac>.1"),
        ("/org/bluez/hci0/dev_9C_6B_00_3B_A0_CA/fd0", "/org/bluez/hci0/dev_<mac>/fd0"),
        ("peer 9C-6B-00-3B-A0-CA", "peer <mac>"),
        (
            "resume=/dev/disk/by-id/nvme-Samsung_SSD_980_1TB_S64ANS0T123456X",
            "resume=/dev/disk/by-id/nvme-<serial>",
        ),
        (
            "Timed out waiting for dev-disk-by\\x2did-ata\\x2dWDC_WD10_WD-WCC6Y3RL1234.device",
            "Timed out waiting for dev-disk-by\\x2did-ata\\x2d<serial>",
        ),
        (
            "Nov 27 14:16:00 desk-7 systemd[1]: Failed",
            "Nov 27 14:16:00 <hostname> systemd[1]: Failed",
        ),
        ("client.name = bruno@desk-7", "client.name = <user>@<hostname>"),
        (
            "No nix channels found for user: bruno",
            "No nix channels found for user: <user>",
        ),
        ("Active nix channels for user: bruno", "Active nix channels for user: <user>"),
        ("via 192.168.1.1 dev enp3s0", "via <ipv4> dev enp3s0"),
        ("from srv: 192.168.1.1", "from srv: <ipv4>"),
        ("dev: 10.0.0.1 recv: 172.16.4.2", "dev: <ipv4> recv: <ipv4>"),
        ("Serial: <filter>\nUUID: <filter>", "Serial: <serial>\nUUID: <filter>"),
        (
            'DP-1 "Dell Inc. DELL U2720Q 5X8C6Q3 (DP-1)"\n  Serial: 5X8C6Q3',
            'DP-1 "Dell Inc. DELL U2720Q <serial> (DP-1)"\n  Serial: <serial>',
        ),
    ],
)
def test_redact_identifiers_replaces_value(text: str, expected: str) -> None:
    assert redact_identifiers(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "  iSerial                 0 ",
        "00:1f.5 Serial bus controller [0c80]: Intel Corporation SPI",
        "pcieport 0000:00:1c.0: AER: Corrected error received: 0000:00:1c.0",
        "#7 std::thread::local::LocalKey<T>::with",
        "Started at 12:34:56, kernel 6.12.4",
        "Started user@1000.service",
        "13th Gen Intel Core desk-7 edition",
        "Server: X.org v: 21.1.16.1 with: Xwayland v: 24.1.6.1",
        "Display: X.org v21.1.16.1, compositor=kwin_wayland",
    ],
)
def test_redact_identifiers_keeps_diagnostic_text(text: str) -> None:
    assert redact_identifiers(text) == text


def test_redact_identifiers_walks_nested_data() -> None:
    data = {"usb": {"raw": "iSerial 3 ABC123", "count": 2}, "logs": ["at 10.0.0.2"]}
    assert redact_identifiers(data) == {
        "usb": {"raw": "iSerial 3 <serial>", "count": 2},
        "logs": ["at <ipv4>"],
    }


def test_hostname_field_filtered() -> None:
    assert redact_identifiers({"system": {"hostname": "desk-7", "host": "desk-7"}}) == {
        "system": {"hostname": "<filter>", "host": "<filter>"},
    }


@pytest.mark.parametrize(
    ("text", "redacted"),
    [
        # /proc/cmdline with an MBR partition id.
        ("root=PARTUUID=0a1b2c3d-02 rw", "root=PARTUUID=<uuid> rw"),
        # /etc/fstab lines from this host: FAT, then btrfs.
        ("UUID=94F0-AA39 /boot/efi vfat", "UUID=<uuid> /boot/efi vfat"),
        (
            "UUID=221d14c1-f5a7-4613-b03c-2f8ddc2c8231 / btrfs subvol=/@",
            "UUID=<uuid> / btrfs subvol=/@",
        ),
        # blkid quotes the value.
        ('/dev/sda1: UUID="01D9ABCD12345678"', '/dev/sda1: UUID="<uuid>"'),
        # journal lines for a missing fstab device.
        (
            r"dev-disk-by\x2duuid-3b006b9c\x2dcaa0\x2d4f1e\x2d9c3a\x2d0123456789ab.device: Job start timed out.",
            r"dev-disk-by\x2duuid-<uuid>.device: Job start timed out.",
        ),
        (
            "Timed out waiting for device /dev/disk/by-uuid/94F0-AA39.",
            "Timed out waiting for device /dev/disk/by-uuid/<uuid>.",
        ),
        ("/dev/disk/by-partuuid/0a1b2c3d-02 /mnt", "/dev/disk/by-partuuid/<uuid> /mnt"),
        ("HD(1,MBR,0x1a2b3c4d,0x800,0x100000)", "HD(1,MBR,<uuid>,0x800,0x100000)"),
        # A LUKS unlock that failed, as systemd names its unit.
        (
            r"systemd-cryptsetup@luks\x2d3b006b9c\x2dcaa0\x2d4f1e\x2d9c3a\x2d0123456789ab.service: Failed",
            r"systemd-cryptsetup@luks\x2d<uuid>.service: Failed",
        ),
        (
            "/dev/disk/by-id/dm-uuid-CRYPT-LUKS2-3b006b9ccaa04f1e9c3a0123456789ab-root",
            "/dev/disk/by-id/dm-uuid-<serial>",
        ),
        (
            "/dev/disk/by-id/md-uuid-1a2b3c4d:5e6f7a8b",
            "/dev/disk/by-id/md-uuid-<serial>",
        ),
        # A word that only looks like a path stays, and the id ends at a word.
        ("groupby-uuid-field", "groupby-uuid-field"),
        ("by-uuid/94F0-AA39-part of", "by-uuid/<uuid>-part of"),
        # efibootmgr -v names the ESP's GPT partition.
        (
            "HD(1,GPT,26f8ac9c-08eb-4b28-90a9-9d1491b3dada,0x800,0x200000)",
            "HD(1,GPT,<uuid>,0x800,0x200000)",
        ),
    ],
)
def test_uuids_redacted(text: str, redacted: str) -> None:
    assert redact_identifiers(text) == redacted


def test_prompts_hold_no_hostname() -> None:
    from big_hardware_info.collectors.ai_diagnostics_collector import (
        AiDiagnosticsCollector,
    )

    outputs = {
        (
            "journalctl",
            "-p",
        ): "Nov 27 14:16:00 desk-7 pipewire[9]: client bruno@desk-7 failed",
        (
            "bluetoothctl",
            "show",
        ): "Controller 9C:6B:00:3B:A0:CA (public)\n\tName: desk-7\n\tAlias: desk-7",
    }
    collector = AiDiagnosticsCollector()
    with (
        patch(
            "big_hardware_info.collectors.ai_diagnostics_collector.shutil.which",
            return_value="/usr/bin/x",
        ),
        patch.object(
            collector,
            "run_command",
            side_effect=lambda cmd, **_: (
                tuple(cmd[:2]) in outputs,
                outputs.get(tuple(cmd[:2]), ""),
                "",
            ),
        ),
    ):
        data = {"ai_diag": collector.collect()}
    prompts = build_prompts(data)
    assert any("pipewire" in prompt.body for prompt in prompts)
    assert not any("desk-7" in prompt.body for prompt in prompts)


def test_cut_keeps_no_partial_mac() -> None:
    line = "r8169 eth0: link down " + "x" * 362 + " peer 9c:6b:00:3b:a0:ca"
    data = {"ai_diag": {"dmesg_err": line}}
    assert "9c:6b" not in build_ai_support_context_text(data)


def test_context_lists_cpu_speed_and_disks() -> None:
    # Keys as InxiParser writes them (_parse_cpu_section, _parse_disk_section).
    data = {
        "cpu": {
            "model": "Core i5-13400",
            "cores": 10,
            "threads": 16,
            "speed_max": 4600,
        },
        "disk": {"drives": [{"model": "SSD 980", "size": "931.51 GiB"}]},
    }
    text = build_ai_support_context_text(data)
    assert "Core i5-13400 10c/16t @ 4600 MHz" in text
    assert "SSD 980 931.51 GiB" in text


def test_full_check_prompt_bounded() -> None:
    from big_hardware_info.ai_prompts import (
        FULL_CHECK_MAX_BYTES,
        build_full_check_prompt,
    )

    data = {
        "ai_diag": {
            "rfkill": "0: phy0: Wireless LAN",
            "sensors": "y" * FULL_CHECK_MAX_BYTES,
            "journal_err": "Nov 27 14:16:00 desk-7 kernel: oops",
        }
    }
    body = build_full_check_prompt(data).body
    assert "0: phy0: Wireless LAN" in body
    assert "kernel: oops" in body
    assert "Left out for length: sensors." in body
    assert len(body.encode("utf-8")) <= FULL_CHECK_MAX_BYTES


def test_login_path_component_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("getpass.getuser", lambda: "ana")
    text = "/run/media/ana/Ventoy /mnt/OldRoot/@home/ana/code /srv/anais /home/ana"
    assert redact_identifiers(text) == (
        "/run/media/<user>/Ventoy /mnt/OldRoot/@home/<user>/code /srv/anais /home/<user>"
    )


def test_login_and_volume_in_mount_units(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("getpass.getuser", lambda: "bruno")
    text = (
        "run-media-bruno-94F0\\x2dAA39.mount: Failed\n"
        "/run/media/bruno/94F0-AA39 home-bruno-data.mount"
    )
    assert redact_identifiers(text) == (
        "run-media-<user>-<uuid>.mount: Failed\n"
        "/run/media/<user>/<uuid> home-<user>-data.mount"
    )


def test_login_redacted_as_word(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("getpass.getuser", lambda: "ana")
    text = "//nas/share /mnt/nas cifs username=ana,uid=1000 0 0\nsession opened for user ana by (uid=0)"
    assert redact_identifiers(text) == (
        "//nas/share /mnt/nas cifs username=<user>,uid=1000 0 0\nsession opened for user <user> by (uid=0)"
    )


@pytest.mark.parametrize(
    ("login", "text", "redacted"),
    [
        (
            "user",
            "user=1 /home/user /run/media/user/x",
            "user=1 /home/<user> /run/media/<user>/x",
        ),
        (
            "biglinux",
            "Server = https://repo.biglinux.com.br/x biglinux /home/biglinux",
            "Server = https://repo.biglinux.com.br/x biglinux /home/<user>",
        ),
    ],
)
def test_common_word_login_only_in_paths(
    monkeypatch: pytest.MonkeyPatch, login: str, text: str, redacted: str
) -> None:
    monkeypatch.setattr("getpass.getuser", lambda: login)
    assert redact_identifiers(text) == redacted


def test_version_quads_kept() -> None:
    for text in (
        "vulkan 1.3.296.0",
        "driver 550.120.0.1",
        "Version 1.14.0.0",
        "firmware: 1.2.3.4",
    ):
        assert redact_identifiers(text) == text
    # core_speeds keys are core numbers.
    fields = {"driver_version": "1.14.0.0", "v": "10.0.0.1", 0: "4600"}
    assert redact_identifiers(fields) == fields
    assert redact_identifiers("inet 10.0.0.1") == "inet <ipv4>"


def test_placeholder_serial_not_echoed() -> None:
    text = "vendor: Unknown\nserial: Unknown\nstate: Unknown"
    assert (
        redact_identifiers(text) == "vendor: Unknown\nserial: <serial>\nstate: Unknown"
    )


def test_numeric_serial_field_filtered() -> None:
    assert redact_identifiers({"serial": 12345678}) == {"serial": "<filter>"}


def test_diagnostics_hide_chosen_names() -> None:
    from big_hardware_info.collectors.ai_diagnostics_collector import (
        AiDiagnosticsCollector,
    )

    # Shapes of nmcli -t (which escapes ":"), bluetoothctl devices, wpctl
    # status, journalctl and lsmod.
    outputs = {
        ("nmcli", "-t"): (
            "wlp2s0:wifi:connected:Casa da Ana\\: 5G\n"
            "enp3s0:ethernet:connected:Lab\n"
            "wlp3s0:wifi:disconnected:wifi\n"
            "AnaHome:ethernet:unavailable:--\n"
            "lo:loopback:connected (externally):lo"
        ),
        ("bluetoothctl", "devices"): "Device 9C:6B:00:3B:A0:CA Ana's WH-1000XM4",
        ("wpctl", "status"): " │  *   46. Ana's WH-1000XM4 [vol: 0.40]",
        ("nmcli", "--terse"): (
            "Casa da Ana\\: 5G:802-11-wireless\n"
            "Cafe da Esquina:802-11-wireless\n"
            "AnaHome:802-3-ethernet\n"
            "lo:loopback"
        ),
        ("journalctl", "-p"): (
            "NetworkManager: starting connection 'Casa da Ana: 5G'\n"
            "NetworkManager: connection 'Cafe da Esquina' failed to activate\n"
            "NetworkManager: connection 'AnaHome' failed to activate"
        ),
        ("lsmod",): "iwlwifi               626688  1 iwlmvm",
        ("lpstat", "-t"): "printer Lab is idle; Laboratory queue",
    }
    collector = AiDiagnosticsCollector()
    with (
        patch(
            "big_hardware_info.collectors.ai_diagnostics_collector.shutil.which",
            return_value="/usr/bin/x",
        ),
        patch.object(
            collector,
            "run_command",
            side_effect=lambda cmd, **_: (
                tuple(cmd[:2]) in outputs,
                outputs.get(tuple(cmd[:2]), ""),
                "",
            ),
        ),
    ):
        diag = collector.collect()
    text = "\n".join(diag.values())
    assert "Casa da Ana" not in text and "WH-1000XM4" not in text
    # A saved profile no device holds now, named in the journal.
    assert "connection '<connection>' failed" in diag["journal_err"]
    assert "nmcli_profiles" not in diag
    # Named like an interface, but not the profile NetworkManager holds on it:
    # the saved name is masked wherever it appears, the device row included.
    assert "AnaHome" not in text
    assert "<connection>:ethernet:unavailable:--" in diag["nmcli_dev"]
    assert "wlp2s0:wifi:connected:<connection>" in diag["nmcli_dev"]
    assert "enp3s0:ethernet:connected:<connection>" in diag["nmcli_dev"]
    assert "lo:loopback" in diag["nmcli_dev"]
    assert "connection '<connection>'" in diag["journal_err"]
    assert diag["lsmod_top"].startswith("iwlwifi ")
    assert "wlp3s0:wifi:disconnected:wifi" in diag["nmcli_dev"]
    assert diag["cups_status"] == "printer <connection> is idle; Laboratory queue"
    assert "<bluetooth device>" in diag["wpctl"]
    # The report's own copy of the logs keeps the names; no prompt reads it.
    logs = {
        "journal_errors": {"raw": outputs[("journalctl", "-p")]},
        "dmesg_errors": {"errors": ["Bluetooth: Ana's WH-1000XM4 lost"]},
    }
    bodies = "\n".join(p.body for p in build_prompts({"ai_diag": diag, "logs": logs}))
    assert "connection '<connection>'" in bodies
    assert "Casa da Ana" not in bodies and "WH-1000XM4" not in bodies


def test_machine_serials_redacted_unlabeled(monkeypatch: pytest.MonkeyPatch) -> None:
    # A webcam's serial in PipeWire's device name, as journalctl shows it.
    monkeypatch.setattr(ai_context, "machine_serials", lambda: frozenset({"SN0001"}))
    line = "Found device alsa_input.usb-Sonix_Lenovo_FHD_Webcam_Audio_SN0001-02.analog-stereo"
    assert redact_identifiers(line) == (
        "Found device alsa_input.usb-Sonix_Lenovo_FHD_Webcam_Audio_<serial>-02.analog-stereo"
    )


@pytest.mark.parametrize(
    ("serials", "text", "expected"),
    [
        # Cheap USB devices report a run of zeros; it fills lspci's addresses.
        (
            {"00000000"},
            "Memory at 00000000fe000000 [mem 0x00000000-0x00000fff]",
            "Memory at 00000000fe000000 [mem 0x00000000-0x00000fff]",
        ),
        (
            {"123456"},
            "kernel 6.12.123456 build 1123456 serial 123456",
            "kernel 6.12.123456 build 1123456 serial <serial>",
        ),
        ({"AB12CD"}, "usb-Vendor_Disk_AB12CD-0:0", "usb-Vendor_Disk_<serial>-0:0"),
    ],
)
def test_machine_serials_whole_values(
    monkeypatch: pytest.MonkeyPatch, serials: set[str], text: str, expected: str
) -> None:
    monkeypatch.setattr(ai_context, "machine_serials", lambda: frozenset(serials))
    assert redact_identifiers(text) == expected


def test_labeled_serial_echo_whole_values() -> None:
    text = "Serial Number: 123456\nkernel 6.12.123456 build 1123456 id 123456"
    assert redact_identifiers(text) == (
        "Serial Number: <serial>\nkernel 6.12.123456 build 1123456 id <serial>"
    )


def test_machine_serials_from_udev_and_usb(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # udev's record of a SATA disk (/run/udev/data/b8:0) and a USB device's sysfs serial.
    udev = tmp_path / "udev"
    udev.mkdir()
    (udev / "b8:0").write_text(
        "S:disk/by-id/ata-WDC_WD10EZEX-08WN4A0_WD-WCC6Y1234567\n"
        "E:ID_BUS=ata\nE:ID_SERIAL_SHORT=WD-WCC6Y1234567\n"
    )
    (udev / "b7:0").write_text("E:ID_FS_TYPE=squashfs\n")
    usb = tmp_path / "usb"
    (usb / "1-2.3").mkdir(parents=True)
    (usb / "1-2.3" / "serial").write_text("SN0001\n")
    (usb / "usb1").mkdir()
    (usb / "usb1" / "serial").write_text("0000:00:14.0\n")
    monkeypatch.setattr(ai_context, "UDEV_DATA", str(udev))
    monkeypatch.setattr(ai_context, "USB_DEVICES", str(usb))
    ai_context.machine_serials.cache_clear()
    try:
        assert ai_context.machine_serials() == {"WD-WCC6Y1234567", "SN0001"}
    finally:
        ai_context.machine_serials.cache_clear()


def test_machine_id_redacted(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A made-up id in /etc/machine-id's format: 32 lowercase hex digits and a newline.
    installation = "4f1c2e8a9b3d4c5e8f7a6b5c4d3e2f1a"
    (tmp_path / "machine-id").write_text(installation + "\n")
    lines = (
        f"Failed to open /var/log/journal/{installation}/system.journal",
        f"\\EFI\\{installation.upper()}\\linux.efi",
        f"systemd.machine_id={installation} quiet",
    )
    redacted = ai_context.redact_identifiers(list(lines))
    assert all(installation not in line.lower() for line in redacted)
    assert redacted[0] == "Failed to open /var/log/journal/<machine-id>/system.journal"


def test_error_lines_appear_once() -> None:
    from big_hardware_info.ai_prompts import build_full_check_prompt
    from big_hardware_info.collectors.ai_diagnostics_collector import (
        AiDiagnosticsCollector,
    )

    lines = [f"usb 1-{n}: device descriptor read/64, error -71" for n in range(80)]
    dmesg = AiDiagnosticsCollector()._sanitize("\n".join(lines), 2048, newest_last=True)
    assert dmesg.splitlines()[-1] == lines[-1]
    body = build_full_check_prompt({"ai_diag": {"dmesg_err": dmesg}}).body
    assert body.count(lines[-1]) == 1
    assert ai_context.TRUNCATED_MARK not in body
