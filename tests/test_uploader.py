"""upload_to_filebin: which curl results count as a published report."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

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


@pytest.fixture
def fake_curl(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A curl on PATH that records its arguments, then sleeps $CURL_SLEEP
    seconds, or prints $CURL_OUT and exits with $CURL_EXIT."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    curl = bin_dir / "curl"
    curl.write_text(
        "#!/bin/sh\n"
        'printf "%s\\n" "$@" > "$CURL_ARGS"\n'
        # exec, as curl is one process: killing it closes the pipe.
        '[ -n "$CURL_SLEEP" ] && exec sleep "$CURL_SLEEP"\n'
        'printf "%s" "$CURL_OUT"\n'
        'exit "${CURL_EXIT:-0}"\n'
    )
    curl.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("CURL_ARGS", str(tmp_path / "args"))
    return tmp_path


def _upload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stdout: str, returncode: int = 0
) -> tuple[bool, str]:
    report = tmp_path / "report.html"
    report.write_text("<html></html>", encoding="utf-8")
    monkeypatch.setenv("CURL_OUT", stdout)
    monkeypatch.setenv("CURL_EXIT", str(returncode))
    return upload_to_filebin(str(report))


def test_created_bin_is_success(
    fake_curl: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _upload(fake_curl, monkeypatch, SUCCESS_BODY + "\n201") == (
        True,
        "https://filebin.net/abc123xyz",
    )


def test_curl_prints_status(fake_curl: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The status line the results above end with comes from this option.
    _upload(fake_curl, monkeypatch, SUCCESS_BODY + "\n201")
    argv = (fake_curl / "args").read_text().split("\n")
    assert argv[argv.index("--write-out") + 1 : argv.index("--write-out") + 3] == [
        "",
        "%{http_code}",
    ]


def test_cancel_stops_upload(fake_curl: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CURL_SLEEP", "30")
    report = fake_curl / "report.html"
    report.write_text("<html></html>", encoding="utf-8")
    cancel = threading.Event()
    result: list[tuple[bool, str]] = []
    upload = threading.Thread(
        target=lambda: result.append(upload_to_filebin(str(report), cancel))
    )
    upload.start()
    # The fake curl writes its arguments as it starts the transfer.
    deadline = time.monotonic() + 10
    while not (fake_curl / "args").exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    cancel.set()
    cancelled_at = time.monotonic()
    upload.join(10)
    assert result == [(False, "")]
    assert time.monotonic() - cancelled_at < 5


@pytest.mark.parametrize(
    "stdout",
    [
        "<html>Bad Gateway</html>\n502",
        "<html>We are down for maintenance</html>\n503",
        '{"error": "Missing filename header"}\n400',
        '{"bin": {}}\n201',
    ],
)
def test_server_refusal_is_failure(
    fake_curl: Path, monkeypatch: pytest.MonkeyPatch, stdout: str
) -> None:
    uploaded, _message = _upload(fake_curl, monkeypatch, stdout)
    assert not uploaded


def test_curl_failure_is_failure(
    fake_curl: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    uploaded, _message = _upload(fake_curl, monkeypatch, "\n000", returncode=6)
    assert not uploaded
