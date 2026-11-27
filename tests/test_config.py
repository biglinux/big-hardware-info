"""AppConfig: window state saved across runs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from big_hardware_info.utils.config import AppConfig


@pytest.fixture
def config_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr("gi.repository.GLib.get_user_config_dir", lambda: str(tmp_path))
    return tmp_path / "hardware-reporter" / "config.json"


def test_values_survive_restart(config_home: Path) -> None:
    AppConfig().update({"window_width": 1500, "window_height": 900})
    assert AppConfig().get("window_width") == 1500
    assert sorted(p.name for p in config_home.parent.iterdir()) == ["config.json"]


@pytest.mark.parametrize("content", ["", '{"window_width": 15', "[1, 2]"])
def test_damaged_file_starts_empty(config_home: Path, content: str) -> None:
    config_home.parent.mkdir(parents=True)
    config_home.write_text(content, encoding="utf-8")
    assert AppConfig().get("window_width", 1100) == 1100


def test_save_keeps_unknown_keys(config_home: Path) -> None:
    config_home.parent.mkdir(parents=True)
    config_home.write_text(json.dumps({"theme": "dark"}), encoding="utf-8")
    AppConfig().update({"window_maximized": True})
    assert json.loads(config_home.read_text(encoding="utf-8")) == {
        "theme": "dark",
        "window_maximized": True,
    }


def test_failed_save_keeps_file(config_home: Path) -> None:
    config = AppConfig()
    config.update({"window_width": 1500})
    config_home.parent.chmod(0o500)
    try:
        assert not config.update({"window_width": 1700})
    finally:
        config_home.parent.chmod(0o700)
    assert config.get("window_width") == 1700
    assert json.loads(config_home.read_text(encoding="utf-8")) == {"window_width": 1500}
