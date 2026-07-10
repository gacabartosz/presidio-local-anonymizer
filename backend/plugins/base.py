"""
Base classes for the plugin system.
Third-party plugins extend these classes to add custom recognizers, operators, or endpoints.
"""

from abc import ABC, abstractmethod
from typing import Any


class PresidioPlugin(ABC):
    """Base class for all plugins."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Plugin unique name."""
        ...

    @property
    @abstractmethod
    def version(self) -> str:
        """Plugin version string."""
        ...

    @property
    def description(self) -> str:
        """Plugin description."""
        return ""

    def on_load(self, app) -> None:
        """Called when plugin is loaded into the application."""
        pass

    def on_unload(self) -> None:
        """Called when plugin is unloaded."""
        pass


class RecognizerPlugin(PresidioPlugin):
    """Plugin that provides custom entity recognizers."""

    @abstractmethod
    def get_recognizers(self) -> list:
        """Return list of Presidio EntityRecognizer instances."""
        ...

    @abstractmethod
    def get_supported_language(self) -> str:
        """Return language code this plugin supports."""
        ...


class OperatorPlugin(PresidioPlugin):
    """Plugin that provides custom anonymization operators."""

    @abstractmethod
    def get_operators(self) -> dict[str, Any]:
        """Return dict mapping entity_type -> OperatorConfig."""
        ...


class EndpointPlugin(PresidioPlugin):
    """Plugin that provides additional API endpoints."""

    @abstractmethod
    def get_blueprint(self):
        """Return Flask Blueprint to register."""
        ...
