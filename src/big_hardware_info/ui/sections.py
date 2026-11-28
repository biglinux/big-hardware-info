"""Declarative registry of content sections rendered by the main window.

Each entry links a ``CATEGORIES`` id to a renderer callable. The callable
receives the ``MainWindow`` as its sole argument and is expected to append
widgets to ``window.content_container``.

Rendering is delegated through :func:`render_all` which isolates every
section in its own ``try/except`` so a single failure can't blank the UI.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable

from big_hardware_info.ui.renderers import (
    AiHelpRenderer,
    BatteryRenderer,
    BluetoothRenderer,
    MachineRenderer,
    MoreInfoRenderer,
    PciRenderer,
    PrintersRenderer,
    SensorsRenderer,
    SummaryRenderer,
    SystemRenderer,
    UsbRenderer,
    WebcamsRenderer,
)
from big_hardware_info.ui.views import (
    AudioSectionView,
    CpuSectionView,
    DiskSectionView,
    GpuSectionView,
    MemorySectionView,
    NetworkSectionView,
)

logger = logging.getLogger(__name__)


SectionRenderFn = Callable[[object], None]


def _rendered(renderer_class) -> SectionRenderFn:
    """Render a SectionRenderer subclass, which builds its own widgets, into the window."""
    return lambda window: renderer_class(window).render()


def _render_cpu(window) -> None:
    view = CpuSectionView(copy_text_callback=window._copy_text_to_clipboard)
    view.render(window.hardware_data.get("cpu", {}) or {})
    window.content_container.append(view)


def _render_gpu(window) -> None:
    view = GpuSectionView(
        open_url_callback=window._open_url,
        copy_text_callback=window._copy_text_to_clipboard,
    )
    view.render(window.hardware_data.get("gpu", {}) or {})
    window.content_container.append(view)


def _render_memory(window) -> None:
    view = MemorySectionView(copy_text_callback=window._copy_text_to_clipboard)
    view.set_disk_data(window.hardware_data.get("disk", {}) or {})
    view.render(window.hardware_data.get("memory", {}) or {})
    window.content_container.append(view)


def _render_audio(window) -> None:
    view = AudioSectionView(
        open_url_callback=window._open_url,
        copy_text_callback=window._copy_text_to_clipboard,
    )
    audio_data = window.hardware_data.get("audio", {}) or {}
    view.render(audio_data)
    window.content_container.append(view)


def _render_network(window) -> None:
    view = NetworkSectionView(
        open_url_callback=window._open_url,
        copy_text_callback=window._copy_text_to_clipboard,
    )
    net_data = window.hardware_data.get("network", {}) or {}
    view.render(net_data)
    window.content_container.append(view)


def _render_disk(window) -> None:
    view = DiskSectionView(copy_text_callback=window._copy_text_to_clipboard)
    disk_data = window.hardware_data.get("disk", {}) or {}
    view.render(disk_data)
    window.content_container.append(view)


#: Declarative list of (category_id, renderer) tuples, in display order.
SECTIONS: tuple[tuple[str, SectionRenderFn], ...] = (
    ("summary", _rendered(SummaryRenderer)),
    ("ai_help", _rendered(AiHelpRenderer)),
    ("cpu", _render_cpu),
    ("gpu", _render_gpu),
    ("webcam", _rendered(WebcamsRenderer)),
    ("machine", _rendered(MachineRenderer)),
    ("memory", _render_memory),
    ("audio", _render_audio),
    ("network", _render_network),
    ("disk", _render_disk),
    ("battery", _rendered(BatteryRenderer)),
    ("bluetooth", _rendered(BluetoothRenderer)),
    ("usb", _rendered(UsbRenderer)),
    ("pci", _rendered(PciRenderer)),
    ("system", _rendered(SystemRenderer)),
    ("printer", _rendered(PrintersRenderer)),
    ("sensors", _rendered(SensorsRenderer)),
    ("more_info", _rendered(MoreInfoRenderer)),
)


def render_all(
    window,
    add_section: Callable[[str, Callable[[], None]], None],
    sections: Iterable[tuple[str, SectionRenderFn]] = SECTIONS,
) -> None:
    """Render every section; one that fails says so and the rest still render."""
    for cat_id, renderer in sections:

        def content_func(_cat_id=cat_id, _renderer=renderer) -> None:
            try:
                _renderer(window)
            except Exception:
                logger.exception("Renderer for section %s failed", _cat_id)
                window.show_section_failed()

        # A section whose frame cannot be built is skipped so the others render.
        try:
            add_section(cat_id, content_func)
        except Exception:
            logger.exception("Section %s could not be added", cat_id)
