"""The HTML report shows collected text as text, never as markup."""

from __future__ import annotations

from big_hardware_info.export.html_generator import HtmlGenerator
from big_hardware_info.models.hardware_info import HardwareInfo

# A USB device chooses its own product string; a printer its state message.
MARKUP = '<img src=x onerror="alert(1)">'


def _report() -> str:
    data = {
        "usb_inxi": {
            "devices": [
                {
                    "name": MARKUP,
                    "info": MARKUP,
                    "driver": MARKUP,
                    "chip_id": "1234:5678",
                }
            ]
        },
        "printer": {"printers": f"printer office is idle. {MARKUP}"},
        "system": {"distro": MARKUP, "hostname": MARKUP},
        "logs": {"journal_errors": {"raw": f"Nov 27 14:16:00 host app[1]: {MARKUP}"}},
        "gpu": {"devices": [{"name": MARKUP, "vendor": "NVIDIA"}]},
    }
    return HtmlGenerator(HardwareInfo.from_dict(data)).generate()


def test_collected_markup_is_escaped() -> None:
    report = _report()
    assert "<img" not in report
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in report
