"""
File upload functionality.

Provides upload to filebin.net for easy sharing of hardware reports.
"""

import json
import logging
import os
import subprocess

from big_hardware_info.i18n import _

logger = logging.getLogger(__name__)


def upload_to_filebin(file_path: str) -> tuple[bool, str]:
    """
    Upload a file to filebin.net.

    Args:
        file_path: Path to the file to upload.

    Returns:
        Tuple of (success, url_or_error)
    """
    if not os.path.exists(file_path):
        return False, f"File not found: {file_path}"

    filename = os.path.basename(file_path)

    try:
        result = subprocess.run(
            [
                "curl",
                "--silent",
                "--data-binary",
                f"@{file_path}",
                "-H",
                f"filename: {filename}",
                # The HTTP status follows the body on a line of its own.
                "--write-out",
                "\n%{http_code}",
                "https://filebin.net",
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, _create_friendly_error(
            "timeout",
            _("Upload timed out. Please check your internet connection and try again."),
        )
    except FileNotFoundError:
        return False, _create_friendly_error(
            "curl_not_found", _("The curl command was not found. Please install curl.")
        )

    if result.returncode != 0:
        return False, _create_friendly_error(
            "upload_failed",
            _("Failed to upload the file. Please check your internet connection."),
        )

    return _read_response(result.stdout)


def _read_response(stdout: str) -> tuple[bool, str]:
    """The bin's URL, or a friendly error, from curl's body and HTTP status."""
    body, _newline, status = stdout.rpartition("\n")

    if status.startswith("2"):
        try:
            bin_id = json.loads(body).get("bin", {}).get("id", "")
        except (json.JSONDecodeError, AttributeError):
            bin_id = ""
        if bin_id:
            return True, f"https://filebin.net/{bin_id}"
        return False, _create_friendly_error(
            "no_url", _("The server did not return a valid URL. Please try again.")
        )

    if "maintenance" in body.lower() or "down for" in body.lower():
        return False, _create_friendly_error(
            "maintenance",
            _(
                "The filebin.net service is temporarily under maintenance. "
                "Please try again in a few minutes or use the HTML export option."
            ),
        )

    if status in ("502", "503", "504"):
        return False, _create_friendly_error(
            "server_error",
            _(
                "The filebin.net server is temporarily unavailable. "
                "Please try again later or use the HTML export option."
            ),
        )

    return False, _create_friendly_error(
        "server_error",
        _(
            "The filebin.net server returned an unexpected response. "
            "Please try again later or use the HTML export option."
        ),
    )


def _create_friendly_error(error_type: str, message: str) -> str:
    """Create a user-friendly error message.

    Args:
        error_type: Type of error for logging
        message: User-friendly message

    Returns:
        Formatted error message
    """
    logger.warning(f"Upload error ({error_type}): {message}")
    return message
