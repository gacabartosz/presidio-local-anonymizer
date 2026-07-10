"""
Plugin discovery and loading via setuptools entry_points.
"""

import importlib.metadata
import logging

from plugins.base import PresidioPlugin, RecognizerPlugin

logger = logging.getLogger("app.plugins")

PLUGIN_GROUP = "presidio_local_anonymizer.plugins"


class PluginLoader:
    """Discovers and loads plugins via entry_points and local directory."""

    def __init__(self):
        self._plugins: dict[str, PresidioPlugin] = {}

    def discover_plugins(self) -> dict[str, type]:
        """Discover all installed plugins via entry_points."""
        discovered = {}

        try:
            eps = importlib.metadata.entry_points()
            if hasattr(eps, 'select'):
                group_eps = eps.select(group=PLUGIN_GROUP)
            else:
                group_eps = eps.get(PLUGIN_GROUP, [])

            for ep in group_eps:
                try:
                    plugin_class = ep.load()
                    discovered[ep.name] = plugin_class
                    logger.info(f"Discovered plugin: {ep.name} ({ep.value})")
                except Exception as e:
                    logger.error(f"Failed to discover plugin {ep.name}: {e}")
        except Exception as e:
            logger.warning(f"Entry point discovery failed: {e}")

        return discovered

    def load_plugin(self, name: str, plugin_class: type, app=None) -> PresidioPlugin:
        """Instantiate and initialize a plugin."""
        instance = plugin_class()
        if app is not None:
            instance.on_load(app)

        # If it's a recognizer plugin, register recognizers with engine
        if isinstance(instance, RecognizerPlugin) and app is not None:
            registry = app.extensions.get('engine_registry') if hasattr(app, 'extensions') else None
            if registry:
                for recognizer in instance.get_recognizers():
                    registry.register_recognizer(recognizer)
                logger.info(f"Registered recognizers from plugin: {name}")

        self._plugins[name] = instance
        return instance

    def get_loaded_plugins(self) -> dict[str, PresidioPlugin]:
        """Return all loaded plugins."""
        return self._plugins
