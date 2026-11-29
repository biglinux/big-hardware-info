"""The compiled catalogs the package ships match their .po sources."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
CATALOGS = sorted((ROOT / "locale").glob("*.po"))


def _decompiled(path: Path) -> str:
    return subprocess.run(
        ["msgunfmt", str(path)], capture_output=True, check=True, text=True, timeout=60
    ).stdout


def test_catalogs_found() -> None:
    assert len(CATALOGS) == 29


@pytest.mark.parametrize("catalog", CATALOGS, ids=lambda path: path.name)
def test_shipped_catalog_compiled_from_source(catalog: Path, tmp_path: Path) -> None:
    fresh = tmp_path / "fresh.mo"
    subprocess.run(["msgfmt", "-o", str(fresh), str(catalog)], check=True, timeout=60)
    shipped = (
        ROOT / "usr/share/locale" / catalog.stem / "LC_MESSAGES/big-hardware-info.mo"
    )
    assert _decompiled(shipped) == _decompiled(fresh)
