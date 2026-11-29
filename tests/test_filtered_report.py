"""A filtered collection (CLI report, GUI export without sensitive data)."""

from __future__ import annotations

import json
from unittest.mock import patch

from big_hardware_info.collectors import HardwareCollector
from big_hardware_info.collectors.base_collector import BaseCollector

DRIVE_SERIAL = "S4EWNX0R123456"
INXI_DRIVES = json.dumps(
    [
        {
            "000#1#0#Drives": [
                {
                    "001#1#1#ID": "/dev/nvme0n1",
                    "002#1#1#model": "SSD 980",
                    "003#1#1#size": "931.51 GiB",
                    "004#1#1#serial": DRIVE_SERIAL,
                }
            ]
        }
    ]
)


def _collect_filtered(
    replies: dict[str, tuple[bool, str, str]],
) -> tuple[dict, list[list[str]]]:
    """Run collect_all(filter_sensitive=True) with every command answered by replies."""
    inxi_calls: list[list[str]] = []

    def run_command(
        self: BaseCollector, command: list[str], timeout: int = 30
    ) -> tuple[bool, str, str]:
        if command[0] == "inxi":
            inxi_calls.append(command)
            return replies["inxi -v8"] if "-v8" in command else replies["inxi"]
        return replies.get(command[0], (False, "", "not found"))

    with (
        patch.object(BaseCollector, "run_command", run_command),
        patch.object(BaseCollector, "command_exists", return_value=True),
    ):
        data = HardwareCollector().collect_all(filter_sensitive=True)
    return data, inxi_calls


def test_fallback_run_stays_filtered() -> None:
    data, inxi_calls = _collect_filtered(
        {
            "inxi -v8": (False, "", "Command timed out"),
            "inxi": (True, INXI_DRIVES, ""),
        }
    )

    assert all("-z" in call for call in inxi_calls)
    assert data["disk"]["drives"][0]["model"] == "SSD 980"
    assert DRIVE_SERIAL not in json.dumps(data)
