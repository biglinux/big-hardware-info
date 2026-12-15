"""Details inxi leaves out, read from the running system.

inxi's JSON carries no addresses when asked to filter them, no routes, and
neither the shell's version nor the install date; these come from ip,
resolvectl, /proc/uptime and pacman's log instead.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from .base_collector import BaseCollector, CommandResults

logger = logging.getLogger(__name__)
_TIMEOUT = 5
_LOCAL_RESOLVERS = ("127.0.0.53", "127.0.0.1")
_ADDRESS_RE = re.compile(r"^[\d.]+$|^[0-9a-fA-F:]+$")
_GATEWAY_RE = re.compile(r"via\s+([\d.]+)(?:\s+dev\s+(\S+))?")
_SECURE_BOOT_VARIABLE = (
    "/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
)


class HostDetailsCollector(BaseCollector):
    def collect(self) -> dict:
        return {
            "addresses": self.addresses(),
            "routing": self.routing(),
            "system": self.system(),
            "sensors_cmd": self.sensors_output(),
        }

    def addresses(self) -> dict[str, tuple[str, str]]:
        """Each interface's first IPv4 and IPv6 address."""
        success, stdout, _stderr = self.run_command(["ip", "-j", "addr"], _TIMEOUT)
        if not success:
            return {}
        try:
            interfaces = json.loads(stdout or "[]")
        except json.JSONDecodeError:
            logger.warning("ip -j addr printed no JSON: %r", stdout[:200])
            return {}
        found = {}
        for interface in interfaces:
            ipv4 = ipv6 = ""
            for address in interface.get("addr_info", []):
                if address.get("family") == "inet" and not ipv4:
                    ipv4 = address.get("local", "")
                elif address.get("family") == "inet6" and not ipv6:
                    ipv6 = address.get("local", "")
            if ipv4 or ipv6:
                found[interface.get("ifname", "")] = (ipv4, ipv6)
        return found

    def routing(self) -> dict[str, Any]:
        """The default gateway, its interface and the DNS servers."""
        result: dict[str, Any] = {
            "gateway": "",
            "gateway_interface": "",
            "dns_servers": [],
        }
        success, stdout, _stderr = self.run_command(
            ["ip", "route", "show", "default"], _TIMEOUT
        )
        match = _GATEWAY_RE.search(stdout) if success else None
        if match:
            result["gateway"] = match.group(1)
            result["gateway_interface"] = match.group(2) or ""

        servers: list[str] = result["dns_servers"]
        success, stdout, _stderr = self.run_command(["resolvectl", "dns"], _TIMEOUT)
        if success:
            # "Link 2 (enp3s0): 192.168.1.1 fe80::1": addresses after the first colon.
            for line in stdout.splitlines():
                for address in line.partition(":")[2].split():
                    if _ADDRESS_RE.match(address) and address not in (
                        *servers,
                        *_LOCAL_RESOLVERS,
                    ):
                        servers.append(address)
        if not servers:
            for line in (self.read_file("/etc/resolv.conf") or "").splitlines():
                fields = line.split()
                if (
                    len(fields) >= 2
                    and fields[0] == "nameserver"
                    and fields[1] not in (*servers, *_LOCAL_RESOLVERS)
                ):
                    servers.append(fields[1])
        return result

    def system(self) -> dict[str, Any]:
        """Uptime in seconds, host name, session type, shell and install date."""
        result: dict[str, Any] = {
            "session_type": os.environ.get("XDG_SESSION_TYPE", "")
        }
        uptime = self.read_file("/proc/uptime")
        if uptime:
            result["uptime_seconds"] = int(float(uptime.split()[0]))
        success, stdout, _stderr = self.run_command(["hostname"], _TIMEOUT)
        if success:
            result["hostname"] = stdout.strip()
        shell = os.path.basename(os.environ.get("SHELL", ""))
        if shell:
            result["shell"] = shell
            success, stdout, _stderr = self.run_command([shell, "--version"], _TIMEOUT)
            if success and stdout:
                result["shell"] = stdout.splitlines()[0]
        # The first line pacman ever logged; the log grows to many megabytes.
        try:
            with open("/var/log/pacman.log", encoding="utf-8", errors="replace") as log:
                first_line = log.readline()
        except OSError:
            first_line = ""
        match = re.match(r"\[(\d{4}-\d{2}-\d{2})", first_line)
        if match:
            result["install_date"] = match.group(1)
        return result

    @staticmethod
    def secure_boot(variable: str = _SECURE_BOOT_VARIABLE) -> str:
        """The firmware's SecureBoot variable (4 attribute bytes, then 1 when
        on) as "enabled" or "disabled"; "" on a BIOS boot, where there is none."""
        try:
            with open(variable, "rb") as file:
                data = file.read(5)
        except OSError:
            return ""
        if len(data) < 5:
            return ""
        return "enabled" if data[4] == 1 else "disabled"

    def sensors_output(self) -> str:
        success, stdout, _stderr = self.run_command(["sensors"], _TIMEOUT)
        return stdout if success else ""


def add_host_details(
    parsed: dict[str, Any],
    filter_sensitive: bool,
    shared_results: CommandResults | None = None,
) -> None:
    """Fill parsed inxi data with what only the running system knows.

    With filter_sensitive, addresses and routes stay out, as inxi -z keeps them.
    shared_results is the running collection's, which other collectors reuse.
    """
    details = HostDetailsCollector()
    details.shared_results = shared_results
    if "system" in parsed:
        parsed["system"].update(details.system())
    if "machine" in parsed:
        parsed["machine"]["secure_boot"] = details.secure_boot()
    if "sensors" in parsed:
        parsed["sensors"]["sensors_cmd"] = details.sensors_output()
    network = parsed.get("network")
    if network is None or filter_sensitive:
        return
    addresses = details.addresses()
    for device in network.get("devices", []) + network.get("virtual_devices", []):
        ipv4, ipv6 = addresses.get(device.get("IF") or device.get("name", ""), ("", ""))
        device["ip"] = device.get("ip") or ipv4
        device["ipv6"] = device.get("ipv6") or ipv6
    network.update(details.routing())
