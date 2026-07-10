"""
Multi-language engine registry for Presidio Analyzer and Anonymizer.
Replaces the single-language build_analyzer() approach.
"""

import logging
from pathlib import Path
from typing import Any

import yaml
from presidio_analyzer import AnalyzerEngine, PatternRecognizer, Pattern
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

logger = logging.getLogger("app.engine_registry")

# Default SpaCy models per language
DEFAULT_MODELS = {
    "pl": "pl_core_news_md",
    "en": "en_core_web_lg",
    "de": "de_core_news_md",
    "es": "es_core_news_md",
    "fr": "fr_core_news_md",
    "it": "it_core_news_md",
    "nl": "nl_core_news_md",
    "pt": "pt_core_news_md",
    "ru": "ru_core_news_md",
    "ja": "ja_core_news_md",
    "zh": "zh_core_web_md",
    "uk": "uk_core_news_md",
}


class EngineRegistry:
    """Manages Presidio analyzer and anonymizer engines with multi-language support."""

    def __init__(
        self,
        languages: list[str],
        config_dir: str,
        nlp_engine_name: str = "spacy",
        custom_models: dict[str, str] | None = None,
    ):
        self.languages = languages
        self.config_dir = Path(config_dir)
        self.nlp_engine_name = nlp_engine_name
        self.custom_models = custom_models or {}

        self._analyzer: AnalyzerEngine | None = None
        self._anonymizer: AnonymizerEngine | None = None
        self._config: dict[str, Any] = {}
        self._healthy = False

        self._initialize()

    def _initialize(self) -> None:
        """Initialize all engines."""
        try:
            self._load_config()
            self._build_analyzer()
            self._anonymizer = AnonymizerEngine()
            self._healthy = True
            logger.info(
                "EngineRegistry initialized",
                extra={"languages": self.languages},
            )
        except Exception as e:
            logger.error(f"Failed to initialize EngineRegistry: {e}")
            self._healthy = False
            raise

    def _load_config(self) -> None:
        """Load entity configuration from YAML."""
        config_path = self.config_dir / "entities.yaml"
        if not config_path.exists():
            raise FileNotFoundError(f"Config not found: {config_path}")

        with open(config_path, "r", encoding="utf-8") as f:
            self._config = yaml.safe_load(f)

        logger.info(f"Loaded config from: {config_path}")

    def _build_analyzer(self) -> None:
        """Build AnalyzerEngine with multi-language NLP support."""
        models = []
        for lang in self.languages:
            model_name = self.custom_models.get(lang) or DEFAULT_MODELS.get(lang)
            if model_name:
                models.append({"lang_code": lang, "model_name": model_name})
            else:
                logger.warning(f"No SpaCy model found for language: {lang}")

        if not models:
            raise RuntimeError(f"No NLP models available for languages: {self.languages}")

        nlp_configuration = {
            "nlp_engine_name": self.nlp_engine_name,
            "models": models,
        }

        try:
            nlp_engine = NlpEngineProvider(
                nlp_configuration=nlp_configuration
            ).create_engine()
        except Exception as e:
            logger.error(f"Failed to create NLP engine: {e}")
            raise RuntimeError(
                f"Failed to initialize NLP engine. "
                f"Ensure SpaCy models are installed: "
                f"{', '.join(m['model_name'] for m in models)}"
            ) from e

        self._analyzer = AnalyzerEngine(
            nlp_engine=nlp_engine,
            supported_languages=self.languages,
        )

        # Add custom pattern recognizers from config
        self._add_pattern_recognizers()

        logger.info(
            f"Analyzer built with {len(models)} language(s): "
            f"{', '.join(m['lang_code'] for m in models)}"
        )

    def _add_pattern_recognizers(self) -> None:
        """Add regex-based pattern recognizers from entity config."""
        for entity_name, entity_config in self._config.get("entities", {}).items():
            patterns = entity_config.get("patterns")
            if not patterns:
                continue

            pattern_list = [
                Pattern(
                    name=p["name"],
                    regex=p["regex"],
                    score=p["score"],
                )
                for p in patterns
            ]

            # Register for each supported language
            for lang in self.languages:
                recognizer = PatternRecognizer(
                    supported_entity=entity_name,
                    patterns=pattern_list,
                    supported_language=lang,
                )
                self._analyzer.registry.add_recognizer(recognizer)

            logger.debug(f"Added pattern recognizer: {entity_name} ({len(pattern_list)} patterns)")

    def register_recognizer(self, recognizer) -> None:
        """Register an additional recognizer (used by plugins)."""
        if self._analyzer:
            self._analyzer.registry.add_recognizer(recognizer)
            logger.info(f"Registered recognizer: {recognizer.name}")

    def analyze(self, text: str, language: str, entities: list[str] | None = None,
                score_threshold: float | None = None) -> list:
        """Analyze text for PII entities."""
        if not self._analyzer:
            raise RuntimeError("Analyzer not initialized")

        threshold = score_threshold or self._config.get("threshold", 0.35)

        kwargs = {
            "text": text,
            "language": language,
            "score_threshold": threshold,
        }
        if entities:
            kwargs["entities"] = entities

        return self._analyzer.analyze(**kwargs)

    def anonymize(self, text: str, analyzer_results: list,
                  return_mapping: bool = False) -> dict[str, Any]:
        """Anonymize text based on analyzer results."""
        if not self._anonymizer:
            raise RuntimeError("Anonymizer not initialized")

        if not analyzer_results:
            result = {"anonymized_text": text}
            if return_mapping:
                result["mapping"] = {}
            return result

        # Build operators from config
        operators = {}
        for entity_name, entity_config in self._config.get("entities", {}).items():
            mask = entity_config.get("mask", f"[{entity_name}]")
            operators[entity_name] = OperatorConfig("replace", {"new_value": mask})

        anonymized = self._anonymizer.anonymize(
            text=text,
            analyzer_results=analyzer_results,
            operators=operators,
        )

        result = {"anonymized_text": anonymized.text}

        if return_mapping:
            mapping = {}
            for ar in analyzer_results:
                mask_value = operators.get(ar.entity_type)
                if mask_value:
                    key = mask_value.params.get("new_value", f"[{ar.entity_type}]")
                    original_value = text[ar.start : ar.end]
                    mapping[key] = original_value
            result["mapping"] = mapping

        return result

    def get_enabled_entities(self) -> list[str]:
        """Return list of enabled entity names."""
        return [
            name
            for name, cfg in self._config.get("entities", {}).items()
            if cfg.get("enabled", True)
        ]

    def get_all_recognizers(self) -> list[dict]:
        """Return info about all registered recognizers."""
        if not self._analyzer:
            return []

        return [
            {
                "name": r.name,
                "supported_entities": r.supported_entities,
                "supported_language": getattr(r, "supported_language", "any"),
            }
            for r in self._analyzer.registry.recognizers
        ]

    def is_healthy(self) -> bool:
        return self._healthy

    def analyzer_status(self) -> str:
        return "ready" if self._analyzer else "not_initialized"

    def anonymizer_status(self) -> str:
        return "ready" if self._anonymizer else "not_initialized"

    @property
    def config(self) -> dict[str, Any]:
        return self._config
