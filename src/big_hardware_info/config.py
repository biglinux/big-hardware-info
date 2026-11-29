"""
Application configuration management.
"""

import json
import logging
import os
import tempfile
from typing import Any

from gi.repository import GLib

logger = logging.getLogger(__name__)


class AppConfig:
    """Window state kept in config.json; a value missing from it takes the caller's default."""

    def __init__(self):
        """Load the configuration file, or start empty when it is missing or unreadable."""
        self.config_dir = os.path.join(GLib.get_user_config_dir(), "hardware-reporter")
        self.config_file = os.path.join(self.config_dir, "config.json")
        self.config = self.load_config()

    def load_config(self) -> dict:
        """Return the saved settings; an empty dict when there are none or they cannot be parsed."""
        try:
            with open(self.config_file, encoding="utf-8") as f:
                config = json.load(f)
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            logger.error(
                "Ignoring unreadable configuration %s: %s", self.config_file, e
            )
            return {}
        if not isinstance(config, dict):
            logger.error(
                f"Ignoring configuration {self.config_file}: not a JSON object"
            )
            return {}
        return config

    def save_config(self) -> bool:
        """Replace the configuration file atomically; on failure the values stay in memory."""
        try:
            os.makedirs(self.config_dir, exist_ok=True)
            fd, temp_path = tempfile.mkstemp(
                dir=self.config_dir, prefix=".config.json."
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(self.config, f, indent=2)
                os.replace(temp_path, self.config_file)
            except BaseException:
                os.unlink(temp_path)
                raise
        except OSError as e:
            logger.error("Error saving configuration: %s", e)
            return False
        return True

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self.config.get(key, default)

    def update(self, values: dict[str, Any]) -> bool:
        """Set several values and save them in one write."""
        self.config.update(values)
        return self.save_config()
