"""Global search: a section appears only with the cards that matched."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gtk

DATA = {
    "cpu": {
        "model": "13th Gen Intel Core i5-13400",
        "cores": 10,
        "threads": 16,
        "scaling_governor": "schedutil",
        "flags": "avx avx2",
    },
    "disk": {
        "drives": [
            {
                "model": "SNV2S2000G",
                "vendor": "Kingston",
                "size": "1.82 TiB",
                "type": "NVMe",
            },
            {
                "model": "DataTraveler 3.0",
                "vendor": "Kingston",
                "size": "28.88 GiB",
                "type": "USB",
            },
        ]
    },
    "pci": {
        "devices": [
            {
                "name": "TU116 [GeForce GTX 1660 Ti]",
                "category": "VGA compatible controller",
                "full_id": "10de:2182",
            }
        ]
    },
}


class _Window:
    """What SearchHandler reads from MainWindow."""

    def __init__(self) -> None:
        from gi.repository import Gtk

        self.hardware_data = DATA
        self.content_container = Gtk.Box()

    def _clear_content(self) -> None:
        while child := self.content_container.get_first_child():
            self.content_container.remove(child)


@pytest.fixture(autouse=True)
def _source_strings(monkeypatch: pytest.MonkeyPatch) -> None:
    from big_hardware_info.ui import search

    monkeypatch.setattr(search, "_", lambda message: message)


def _result_texts(search_text: str) -> list[str]:
    from gi.repository import Gtk

    from big_hardware_info.ui.search import SearchHandler

    window = _Window()
    SearchHandler(window).show_global_results(search_text)
    texts = []
    stack = [window.content_container]
    while stack:
        widget = stack.pop()
        if isinstance(widget, Gtk.Label):
            texts.append(widget.get_label())
        child = widget.get_last_child()
        while child is not None:
            stack.append(child)
            child = child.get_prev_sibling()
    return texts


def test_unshown_field_finds_nothing() -> None:
    texts = _result_texts("schedutil")
    assert "Processor" not in texts
    assert "No results found" in texts


def test_type_word_lists_no_other_drive() -> None:
    texts = _result_texts("datatraveler")
    assert "DataTraveler 3.0" in texts
    assert "SNV2S2000G" not in texts


def test_pci_result_names_its_class() -> None:
    texts = _result_texts("1660")
    assert "TU116 [GeForce GTX 1660 Ti]" in texts
    assert "VGA compatible controller" in texts
