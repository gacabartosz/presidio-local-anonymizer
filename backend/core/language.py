"""
Language detection for multi-language anonymization.
"""

import logging

logger = logging.getLogger("app.language")


class LanguageDetector:
    """Detect text language with fallback to default."""

    def __init__(self, supported_languages: list[str], default: str = "pl"):
        self.supported = supported_languages
        self.default = default
        self._detect_fn = None

        try:
            from langdetect import detect
            self._detect_fn = detect
            logger.info("langdetect available - auto language detection enabled")
        except ImportError:
            logger.info("langdetect not installed - using default language only")

    def detect(self, text: str) -> str:
        """Detect language of text. Returns default if detection unavailable or fails."""
        if self._detect_fn is None:
            return self.default

        if not text or len(text.strip()) < 20:
            return self.default

        try:
            detected = self._detect_fn(text)
            if detected in self.supported:
                return detected
            logger.debug(f"Detected '{detected}' not in supported languages, using default")
            return self.default
        except Exception:
            return self.default
