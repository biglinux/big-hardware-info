"""Webcams section renderer."""

from big_hardware_info.i18n import _
from big_hardware_info.section_fields import webcam, webcams
from big_hardware_info.ui.renderers.base import SectionRenderer


class WebcamsRenderer(SectionRenderer):
    def render(self) -> None:
        cameras = webcams(self.data)
        if not cameras:
            self.show_no_data(_("No webcams detected"))
            return
        for camera in cameras:
            name, left, right = webcam(camera)
            self.container.append(
                self.device_card(
                    name,
                    left,
                    right,
                    "usb",
                    camera.get("chip_id", ""),
                    title_class="hero-title",
                )
            )
