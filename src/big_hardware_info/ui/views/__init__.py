"""Section views of the window, one class per hardware category."""

from big_hardware_info.ui.views.audio import AudioSectionView
from big_hardware_info.ui.views.base import HardwareSectionView
from big_hardware_info.ui.views.cpu import CpuSectionView
from big_hardware_info.ui.views.disk import DiskSectionView
from big_hardware_info.ui.views.gpu import GpuSectionView
from big_hardware_info.ui.views.memory import MemorySectionView
from big_hardware_info.ui.views.network import NetworkSectionView

__all__ = [
    "AudioSectionView",
    "CpuSectionView",
    "DiskSectionView",
    "GpuSectionView",
    "HardwareSectionView",
    "MemorySectionView",
    "NetworkSectionView",
]
