"""Gettext setup for the application's translations."""

import gettext
from collections.abc import Callable

gettext.bindtextdomain("big-hardware-info", "/usr/share/locale")
gettext.textdomain("big-hardware-info")

_: Callable[[str], str] = gettext.gettext
ngettext: Callable[[str, str, int], str] = gettext.ngettext
