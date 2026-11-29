"""Inxi-based hardware information collector."""

import json
import logging
import time
from typing import Any

from big_hardware_info.i18n import _

from .base_collector import BaseCollector

logger = logging.getLogger(__name__)


# -v8 implies -i, whose WAN IP line asks an outside server (dig to Akamai,
# then curl to whatismyip.akamai.com) on every run; nothing shows that line.
INXI_BASE_COMMAND = [
    "inxi",
    "--tty",
    "-y",
    "80",
    "-c",
    "0",
    "--no-dig",
    "--no-html-wan",
]
INXI_JSON_OUTPUT_ARGS = ["--output", "json", "--output-file", "print"]


def build_inxi_command(
    report_args: list[str], filter_sensitive: bool = False
) -> list[str]:
    command = [*INXI_BASE_COMMAND, *report_args]
    if filter_sensitive:
        command.append("-z")
    command.extend(INXI_JSON_OUTPUT_ARGS)
    return command


# --tty avoids inxi's IRC-client false-detection that breaks JSON output when
# launched from a desktop entry without a controlling terminal.
# -y 80 pins width so inxi never tries to probe terminal size (would block
# without a tty). -v8 already implies -a, so drop the redundant flag to keep
# the command surface small.
INXI_COMMAND = build_inxi_command(["-Fxxx", "-v8"])
INXI_COMMAND_FILTERED = build_inxi_command(["-Fxxx", "-v8"], filter_sensitive=True)


INXI_SECTION_FALLBACKS = (
    ("system", ["-Sxxx"]),
    ("machine", ["-Mxxx"]),
    ("battery", ["-Bxxx"]),
    ("memory", ["-mxxx"]),
    ("cpu", ["-Cxxx", "-f"]),
    ("graphics", ["-Gxxx"]),
    ("audio", ["-Axxx"]),
    ("network", ["-nxxx", "-i"]),
    ("bluetooth", ["-Exxx"]),
    ("logical", ["-Lxxx"]),
    ("raid", ["-Rxxx"]),
    ("drives", ["-Dxxx", "-dxxx"]),
    ("partitions", ["-pxxx", "-jxxx", "-oxxx"]),
    ("usb", ["-Jxxx"]),
    ("sensors", ["-sxxx"]),
    ("repos", ["-r"]),
    ("processes", ["-t", "cm10"]),
    ("info", ["-Ixxx"]),
)


def looks_like_inxi_failure(stdout: str) -> bool:
    """Return True if stdout is inxi diagnostic text, not JSON.

    inxi often prints human-readable messages (IRC-client warnings, option
    errors) to stdout while still exiting 0. Any non-JSON stdout is treated
    as a failure so the retry + fallback chain can kick in.
    """
    if not stdout:
        return True
    head = stdout.lstrip()[:1]
    return head not in ("[", "{")


def _json_or_error(success: bool, stdout: str, stderr: str) -> tuple[Any, str]:
    """inxi's parsed JSON, or None and why there is none."""
    if not (success and stdout):
        return None, stderr or "inxi command failed without output"
    if looks_like_inxi_failure(stdout):
        return None, f"inxi returned diagnostic text instead of JSON: {stdout[:200]}"
    try:
        return json.loads(stdout), ""
    except json.JSONDecodeError as error:
        return None, f"Failed to parse inxi output: {error}"


class InxiCollector(BaseCollector):
    """Collect hardware info from a single inxi JSON invocation."""

    def __init__(self) -> None:
        super().__init__()
        # Single retry only: a fresh -v8 attempt that already failed once is
        # almost certain to fail the same way again, and a 90s × 3 retry chain
        # made the UI look frozen at 10% on desktop launches.
        self.max_retries = 1
        self.retry_delay = 0.5
        self.attempt_timeout = 45

    def collect(self, filter_sensitive: bool = False) -> dict:
        """Run inxi with retries and return parsed JSON or an error dict."""
        if not self.command_exists("inxi"):
            logger.error("inxi command not found in PATH")
            return {
                "error": _("The inxi command was not found. Install the inxi package.")
            }

        command = INXI_COMMAND_FILTERED if filter_sensitive else INXI_COMMAND

        last_error = ""
        for attempt in range(self.max_retries + 1):
            if attempt > 0:
                logger.info(
                    "Retrying inxi command (attempt %d/%d)",
                    attempt + 1,
                    self.max_retries + 1,
                )
                time.sleep(self.retry_delay)
            data, last_error = _json_or_error(
                *self.run_command(command, timeout=self.attempt_timeout)
            )
            if data is not None:
                return {"data": data, "format": "json"}
            logger.warning("inxi attempt %d failed: %s", attempt + 1, last_error)

        logger.info("Trying fallback inxi command with simpler options")
        data, fallback_error = _json_or_error(
            *self.run_command(
                build_inxi_command(["-Fxxx"], filter_sensitive), timeout=30
            )
        )
        if data is not None:
            return {"data": data, "format": "json"}
        logger.error("Fallback inxi failed: %s", fallback_error)

        section_result = self._collect_sections_individually(filter_sensitive)
        if section_result:
            return section_result

        logger.error("inxi failed: %s", last_error)
        return {"error": _("inxi did not return the hardware information.")}

    def _collect_sections_individually(self, filter_sensitive: bool) -> dict | None:
        """Last-resort fallback: one timed-out inxi section must not blank all UI."""
        logger.info("Trying section-by-section inxi fallback")
        data = []
        failed_sections = []

        for name, report_args in INXI_SECTION_FALLBACKS:
            command = build_inxi_command(report_args, filter_sensitive=filter_sensitive)
            success, stdout, stderr = self.run_command(command, timeout=10)

            if success and stdout and not looks_like_inxi_failure(stdout):
                try:
                    section_data = json.loads(stdout)
                except json.JSONDecodeError as e:
                    failed_sections.append(name)
                    logger.warning(
                        "Section fallback %s JSON parse error: %s. stdout head: %r",
                        name,
                        e,
                        stdout[:200],
                    )
                    continue

                if isinstance(section_data, list):
                    data.extend(section_data)
                else:
                    data.append(section_data)
                continue

            failed_sections.append(name)
            logger.warning(
                "Section fallback %s failed: stderr=%r stdout_head=%r",
                name,
                stderr[:200],
                stdout[:200],
            )

        if not data:
            logger.error("Section-by-section inxi fallback produced no data")
            return None

        if failed_sections:
            logger.warning(
                "Section-by-section inxi fallback returned partial data; failed sections: %s",
                ", ".join(failed_sections),
            )

        return {
            "data": data,
            "format": "json",
            "partial": bool(failed_sections),
            "failed_sections": failed_sections,
        }
