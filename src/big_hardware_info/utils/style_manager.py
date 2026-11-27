"""
Style Manager for Hardware Reporter application.

Handles loading and applying CSS stylesheets from external files,
following proper resource management patterns for GTK4/Adwaita applications.
"""

import logging
from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk

logger = logging.getLogger(__name__)


class StyleManager:
    """
    Manages CSS styling for the application.
    
    Loads CSS from external files and applies them to the application's
    display, following GNOME HIG guidelines for theming.
    """
    
    _instance: Optional["StyleManager"] = None
    _provider: Gtk.CssProvider | None = None
    
    @classmethod
    def get_default(cls) -> "StyleManager":
        """Get the one StyleManager of the process."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    @property
    def css_path(self) -> Path:
        """Get the path to the CSS file."""
        # Navigate from big_hardware_info/utils/ to app/resources/
        return Path(__file__).parent.parent / "resources" / "style.css"
    
    def load_styles(self) -> bool:
        """
        Load and apply CSS styles from the external stylesheet.
        
        Returns:
            True if styles were loaded successfully, False otherwise.
        """
        css_file = self.css_path
            
        if not css_file.exists():
            logger.warning(f"CSS file not found: {css_file}")
            return False
            
        # Create CSS provider if not exists
        if self._provider is None:
            self._provider = Gtk.CssProvider()
            
        # Load CSS from file
        self._provider.load_from_path(str(css_file))
            
        # Apply to default display
        display = Gdk.Display.get_default()
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display,
                self._provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
            logger.info(f"CSS styles loaded from: {css_file}")
            return True
        else:
            logger.error("No default display available")
            return False
                
    
