"""Gettext setup for the application's translations."""

import gettext
from collections.abc import Callable

gettext.bindtextdomain("big-hardware-info", "/usr/share/locale")
gettext.textdomain("big-hardware-info")

_: Callable[[str], str] = gettext.gettext
ngettext: Callable[[str, str, int], str] = gettext.ngettext
pgettext: Callable[[str, str], str] = gettext.pgettext


def labeled(label: str) -> str:
    """label as a field label: "Kernel:", or the language's form ("Kernel :", "Kernel：")."""
    return _("{label}:").format(label=label)
