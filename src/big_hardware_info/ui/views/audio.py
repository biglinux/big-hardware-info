"""Audio section: one card per sound device."""

from collections.abc import Callable
from typing import Any

import gi

gi.require_version("Gtk", "4.0")

from big_hardware_info.section_fields import audio_device
from big_hardware_info.ui.views.base import HardwareSectionView
from big_hardware_info.utils.i18n import _


class AudioSectionView(HardwareSectionView):
    def __init__(
        self, open_url_callback: Callable[[str], None] | None = None, **kwargs
    ) -> None:
        super().__init__(**kwargs)
        self._open_url_callback = open_url_callback

    def render(self, data: dict[str, Any]) -> None:
        self.clear()
        if not data:
            self.show_no_data(_("No audio information available"))
            return
        devices = data.get("devices", [])
        if not devices:
            self.show_no_data(_("No audio devices found"))
        for device in devices:
            name, left, right = audio_device(device)
            self.append(
                self.device_card(name, left, right, device, self._open_url_callback)
            )
