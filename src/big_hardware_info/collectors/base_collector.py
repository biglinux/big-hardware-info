"""
Base class for hardware data collectors.
"""

import logging
import os
import pty
import shutil
import subprocess
import tempfile
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable
from concurrent.futures import Future

logger = logging.getLogger(__name__)


# Subprocesses inherit the parent's env by default; force a predictable locale
# so tools that tune output to $LANG (inxi, smartctl, lspci -v) stay parseable,
# and normalize $PATH so /usr/sbin binaries resolve when launched from a
# minimal desktop-entry environment.
def _build_subprocess_env() -> dict:
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    env["LANG"] = "C"
    # Desktop launchers often omit TERM. Use a common terminal value instead of
    # "dumb" so command-line tools stay on the same code path as terminal runs.
    env.setdefault("TERM", "xterm-256color")
    # COLUMNS pins width so tools that still ioctl(TIOCGWINSZ) get a sane fallback.
    env.setdefault("COLUMNS", "200")
    env.setdefault(
        "PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    )
    if "/usr/sbin" not in env["PATH"].split(":"):
        env["PATH"] = env["PATH"] + ":/usr/sbin:/sbin"
    return env


class CommandResults:
    """The commands one collection ran, so a command several collectors read
    (lsusb, sensors, dmesg) runs once; a second caller waits for the first.

    Only a success is shared: a caller that meets a failure or a timeout runs
    the command itself, so a retry or a longer timeout gets its own attempt.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._results: dict[tuple[str, ...], Future] = {}

    def get(
        self, command: list, run: Callable[[], tuple[int | None, str, str]]
    ) -> tuple[int | None, str, str]:
        key = tuple(command)
        with self._lock:
            shared = self._results.get(key)
            owner = shared is None
            if owner:
                shared = self._results[key] = Future()
        if not owner:
            result = shared.result()
            return result if result is not None else run()
        result = None
        try:
            result = run()
        finally:
            if result is None or result[0] != 0:
                with self._lock:
                    del self._results[key]
                shared.set_result(None)
            else:
                shared.set_result(result)
        return result


class BaseCollector(ABC):
    """
    Abstract base class for hardware information collectors.

    Provides common utilities for running shell commands and parsing output.
    """

    # Set by HardwareCollector for the length of one collection.
    shared_results: CommandResults | None = None

    @abstractmethod
    def collect(self) -> dict:
        """
        Collect hardware information.

        Returns:
            Dictionary containing the collected information.
        """

    def run_command(
        self,
        command: list,
        timeout: int | None = 30,
    ) -> tuple[bool, str, str]:
        """
        Run a command and return its output.

        Args:
            command: Command to run as list of arguments.
            timeout: Timeout in seconds; None waits for the command to end.

        Returns:
            Tuple of (success, stdout, stderr)
        """
        returncode, stdout, stderr = self.run_command_status(command, timeout)
        return returncode == 0, stdout, stderr

    def run_command_status(
        self,
        command: list,
        timeout: int | None = 30,
    ) -> tuple[int | None, str, str]:
        """Run a command; return its exit status (None when it could not run or end), stdout and stderr."""
        if self.shared_results is not None:
            return self.shared_results.get(
                command, lambda: self._run_process(command, timeout)
            )
        return self._run_process(command, timeout)

    def _run_process(
        self, command: list, timeout: int | None
    ) -> tuple[int | None, str, str]:
        try:
            # Use regular temporary files instead of stdout/stderr pipes.
            # Some tools spawned by inxi can leave inherited pipe FDs open after
            # the main process exits, making Python wait for EOF until timeout.
            #
            # stdin is a pty slave, not /dev/null: bluez `btmgmt info` (called by
            # `inxi -E`/`-v8`) reads stdin even with a cmdline arg and hangs
            # forever when stdin gives EOF. A pty never EOFs, so it behaves like
            # the interactive shell case where the bug never fires.
            stdin_master_fd, stdin_slave_fd = pty.openpty()
            with (
                tempfile.TemporaryFile(
                    "w+", encoding="utf-8", errors="replace"
                ) as stdout_file,
                tempfile.TemporaryFile(
                    "w+", encoding="utf-8", errors="replace"
                ) as stderr_file,
            ):
                try:
                    result = subprocess.run(
                        command,
                        check=False,
                        stdout=stdout_file,
                        stderr=stderr_file,
                        text=True,
                        timeout=timeout,
                        stdin=stdin_slave_fd,
                        start_new_session=True,
                        env=_build_subprocess_env(),
                    )

                    stdout_file.seek(0)
                    stdout = stdout_file.read().strip()
                    stderr_file.seek(0)
                    stderr = stderr_file.read().strip()
                finally:
                    os.close(stdin_master_fd)
                    os.close(stdin_slave_fd)

            return result.returncode, stdout, stderr

        except subprocess.TimeoutExpired:
            logger.error("Command timed out: %s", command)
            return None, "", "Command timed out"
        except FileNotFoundError as e:
            logger.error("Command not found: %s", e)
            return None, "", str(e)
        except OSError as e:
            logger.error("Error running command %s: %s", command, e)
            return None, "", str(e)

    def parse_command_lines(
        self, command: list, parse: Callable[[str], dict | None]
    ) -> list[dict]:
        """Run command and keep what parse makes of each non-blank output line."""
        success, stdout, _stderr = self.run_command(command)
        if not success:
            return []
        records = (parse(line) for line in stdout.splitlines() if line.strip())
        return [record for record in records if record]

    def command_exists(self, command: str) -> bool:
        """
        Check if a command exists on the system.

        Args:
            command: Command name to check.

        Returns:
            True if command exists, False otherwise.
        """
        return shutil.which(command) is not None

    def read_file(self, path: str) -> str | None:
        """
        Read contents of a file.

        Args:
            path: Path to file.

        Returns:
            File contents or None if file doesn't exist or can't be read.
        """
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                return f.read().strip()
        except (OSError, FileNotFoundError, PermissionError) as e:
            logger.debug("Could not read %s: %s", path, e)
            return None
