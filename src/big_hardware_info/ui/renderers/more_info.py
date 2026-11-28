"""More Info section: raw command output and logs."""

from big_hardware_info.section_fields import command_outputs
from big_hardware_info.ui.renderers.base import SectionRenderer


class MoreInfoRenderer(SectionRenderer):
    def render(self) -> None:
        for title, text, _is_log in command_outputs(self.data):
            self.window._add_terminal_block(title, text)
