"""Hardware data collectors.

InxiCollector runs inxi once and returns its JSON, InxiParser turns that
into categories, host_details adds what inxi leaves out (addresses, routes,
uptime, shell, sensors output), and HardwareCollector runs them with the
other collectors.
"""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from big_hardware_info.ai_context import machine_serials, redact_identifiers

from .ai_diagnostics_collector import AiDiagnosticsCollector
from .base_collector import BaseCollector, CommandResults
from .host_details import add_host_details
from .inxi_collector import InxiCollector
from .inxi_parser import InxiParser
from .logs_collector import LogsCollector
from .pci_collector import PciCollector
from .system_collector import SystemCollector
from .usb_collector import UsbCollector
from .webcam_collector import WebcamCollector

logger = logging.getLogger(__name__)


class HardwareCollector:
    """
    Unified hardware information collector.

    Uses InxiCollector for one inxi call, then InxiParser to
    parse the JSON into structured data.
    """

    def __init__(self):
        """Initialize all collectors."""
        self.inxi = InxiCollector()
        self.inxi_parser = InxiParser()
        self.pci = PciCollector()
        self.usb = UsbCollector()
        self.system = SystemCollector()
        self.logs = LogsCollector()
        self.webcam = WebcamCollector()
        self.ai_diag = AiDiagnosticsCollector()

    def collect_all(
        self, progress_callback=None, filter_sensitive: bool = False
    ) -> dict:
        """
        Collect all hardware information efficiently.

        Runs inxi once and parses its JSON.

        Args:
            progress_callback: Optional callback(category, progress) for progress updates.
            filter_sensitive: Leave out serial numbers, MAC and IP addresses:
                inxi runs with ``-z`` and the other collectors' text is redacted.

        Returns:
            Dictionary containing all collected hardware information.
        """
        data = {}
        # A device plugged in since the last collection brings its serial.
        machine_serials.cache_clear()
        # Collectors read some commands in common (lsusb, sensors, dmesg, lsmod):
        # each runs once per collection. inxi's commands are its own, and its
        # retry must run inxi again.
        shared_results = CommandResults()
        collectors = (
            self.pci,
            self.usb,
            self.system,
            self.logs,
            self.webcam,
            self.ai_diag,
        )
        for collector in collectors:
            collector.shared_results = shared_results

        if progress_callback:
            progress_callback("inxi", 0.1)

        # Heartbeat: nudge progress 0.10 → 0.55 every 0.7s while inxi runs, so
        # the UI does not look frozen on desktop launches where inxi can take
        # 30+ seconds (lots of subprocesses without a controlling tty).
        stop_heartbeat = threading.Event()

        def _heartbeat() -> None:
            steps = 30
            i = 0
            while not stop_heartbeat.wait(0.7) and i < steps:
                i += 1
                if progress_callback:
                    progress_callback("inxi", 0.1 + 0.45 * i / steps)

        beat = threading.Thread(target=_heartbeat, daemon=True)
        beat.start()

        try:
            inxi_result = self.inxi.collect(filter_sensitive=filter_sensitive)
        finally:
            stop_heartbeat.set()
            beat.join(timeout=1.0)

        if progress_callback:
            progress_callback("inxi", 0.55)

        if inxi_result.get("data"):
            parsed_data = self.inxi_parser.parse_full(inxi_result["data"])
            add_host_details(parsed_data, filter_sensitive, shared_results)
            data.update(parsed_data)
        elif "error" in inxi_result:
            data["inxi_error"] = inxi_result["error"]

        if progress_callback:
            progress_callback("inxi", 0.6)

        # Collect additional system data in parallel
        tasks = {
            "pci": self.pci.collect,
            "usb": self.usb.collect,
            "system_extra": self.system.collect,
            "logs": self.logs.collect,
            "webcam": self.webcam.collect,
            "ai_diag": self.ai_diag.collect,
        }

        completed = 0
        total = len(tasks)

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {executor.submit(fn): name for name, fn in tasks.items()}

            for future in as_completed(futures):
                name = futures[future]
                try:
                    result = future.result()
                    if name == "system_extra":
                        # Merge system data without overwriting
                        for k, v in result.items():
                            if k not in data or not data[k]:
                                data[k] = v
                    else:
                        data[name] = result
                except Exception as e:
                    # One failing collector leaves the others' sections intact.
                    logger.exception("Collector %s failed", name)
                    data[name] = {"error": str(e)}

                completed += 1
                if progress_callback:
                    progress_callback(name, 0.6 + (0.4 * completed / total))

        if progress_callback:
            progress_callback("complete", 1.0)
        for collector in collectors:
            collector.shared_results = None

        if filter_sensitive:
            return redact_identifiers(data)
        return data


__all__ = [
    "AiDiagnosticsCollector",
    "BaseCollector",
    "HardwareCollector",
    "InxiCollector",
    "InxiParser",
    "LogsCollector",
    "PciCollector",
    "SystemCollector",
    "UsbCollector",
    "WebcamCollector",
]
