"""Translations keep the placeholders their code fills in."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

polib = pytest.importorskip("polib")

CATALOGS = sorted((Path(__file__).parent.parent / "locale").glob("*.po"))
# str.format raises KeyError for a name the call does not pass, and %-format
# with a mapping does the same: a renamed placeholder breaks the dialog.
PLACEHOLDER_RES = (re.compile(r"(?<!\{)\{(\w*)\}(?!\})"), re.compile(r"%\((\w+)\)"))


@pytest.mark.parametrize("catalog", CATALOGS, ids=lambda path: path.name)
def test_translation_names_known_placeholders(catalog: Path) -> None:
    unknown = []
    for entry in polib.pofile(str(catalog)):
        source = entry.msgid + entry.msgid_plural
        for translation in (entry.msgstr, *entry.msgstr_plural.values()):
            for pattern in PLACEHOLDER_RES:
                unknown += [
                    (entry.linenum, name)
                    for name in set(pattern.findall(translation))
                    - set(pattern.findall(source))
                ]
    assert not unknown
