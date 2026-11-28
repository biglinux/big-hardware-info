"""The translation catalogs: placeholders kept, and the shipped .mo files current."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

polib = pytest.importorskip("polib")

ROOT = Path(__file__).parent.parent
CATALOGS = sorted((ROOT / "locale").glob("*.po"))
# str.format raises KeyError for a name the call does not pass, and %-format
# with a mapping does the same: a renamed placeholder breaks the dialog.
PLACEHOLDER_RES = (re.compile(r"(?<!\{)\{(\w*)\}(?!\})"), re.compile(r"%\((\w+)\)"))


@pytest.mark.parametrize("catalog", CATALOGS, ids=lambda path: path.name)
def test_translation_names_known_placeholders(catalog: Path) -> None:
    unknown = [
        (entry.linenum, name)
        for entry in polib.pofile(str(catalog))
        if entry.msgstr
        for pattern in PLACEHOLDER_RES
        for name in set(pattern.findall(entry.msgstr))
        - set(pattern.findall(entry.msgid))
    ]
    assert not unknown


def _decompiled(path: Path) -> str:
    return subprocess.run(
        ["msgunfmt", str(path)], capture_output=True, check=True, text=True, timeout=60
    ).stdout


@pytest.mark.parametrize("catalog", CATALOGS, ids=lambda path: path.name)
def test_shipped_catalog_compiled_from_source(catalog: Path, tmp_path: Path) -> None:
    fresh = tmp_path / "fresh.mo"
    subprocess.run(["msgfmt", "-o", str(fresh), str(catalog)], check=True, timeout=60)
    shipped = (
        ROOT / "usr/share/locale" / catalog.stem / "LC_MESSAGES/big-hardware-info.mo"
    )
    assert _decompiled(shipped) == _decompiled(fresh)
