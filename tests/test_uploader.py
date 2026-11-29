"""upload_to_filebin: which curl results count as a published report."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from big_hardware_info.export.uploader import upload_to_filebin

# Shape of filebin.net's POST / response (its api.yaml), with checksums that
# hold "502", "503" and "504".
SUCCESS_BODY = json.dumps(
    {
        "bin": {"id": "abc123xyz", "readonly": False, "bytes": 482100},
        "file": {
            "filename": "report.html",
            "bytes": 503,
            "md5": "5d41402abc4b2a76b9719d911017c502",
            "sha256": "2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e8862504eae",
        },
    }
)


def _upload(tmp_path: Path, stdout: str, returncode: int = 0) -> tuple[bool, str]:
    report = tmp_path / "report.html"
    report.write_text("<html></html>", encoding="utf-8")
    done = subprocess.CompletedProcess([], returncode, stdout=stdout, stderr="")
    with patch("big_hardware_info.export.uploader.subprocess.run", return_value=done):
        return upload_to_filebin(str(report))


def test_created_bin_is_success(tmp_path: Path) -> None:
    assert _upload(tmp_path, SUCCESS_BODY + "\n201") == (
        True,
        "https://filebin.net/abc123xyz",
    )


def test_curl_prints_status(tmp_path: Path) -> None:
    # The status line the results above end with comes from this option.
    report = tmp_path / "report.html"
    report.write_text("<html></html>", encoding="utf-8")
    done = subprocess.CompletedProcess([], 0, stdout=SUCCESS_BODY + "\n201", stderr="")
    with patch(
        "big_hardware_info.export.uploader.subprocess.run", return_value=done
    ) as run:
        upload_to_filebin(str(report))
    argv = run.call_args.args[0]
    assert argv[argv.index("--write-out") + 1] == "\n%{http_code}"


@pytest.mark.parametrize(
    "stdout",
    [
        "<html>Bad Gateway</html>\n502",
        "<html>We are down for maintenance</html>\n503",
        '{"error": "Missing filename header"}\n400',
        '{"bin": {}}\n201',
    ],
)
def test_server_refusal_is_failure(tmp_path: Path, stdout: str) -> None:
    uploaded, _message = _upload(tmp_path, stdout)
    assert not uploaded


def test_curl_failure_is_failure(tmp_path: Path) -> None:
    uploaded, _message = _upload(tmp_path, "\n000", returncode=6)
    assert not uploaded
