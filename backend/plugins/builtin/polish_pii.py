"""
Built-in plugin for Polish PII recognition.
Extracted from original analyzer.py PolishSpacyRecognizer.
"""

from presidio_analyzer import RecognizerResult
from presidio_analyzer.entity_recognizer import EntityRecognizer
from plugins.base import RecognizerPlugin


class PolishSpacyRecognizer(EntityRecognizer):
    """Maps Polish SpaCy NER labels to Presidio entity types."""

    POLISH_TO_PRESIDIO_MAPPING = {
        "persName": "PERSON",
        "placeName": "LOCATION",
        "geogName": "LOCATION",
        "orgName": "ORGANIZATION",
    }

    def __init__(self):
        supported_entities = list(set(self.POLISH_TO_PRESIDIO_MAPPING.values()))
        super().__init__(
            supported_entities=supported_entities,
            supported_language="pl",
            name="PolishSpacyRecognizer",
        )

    def load(self) -> None:
        pass

    def analyze(self, text: str, entities: list, nlp_artifacts=None):
        results = []

        if not nlp_artifacts or not hasattr(nlp_artifacts, 'entities'):
            return results

        for ent in nlp_artifacts.entities:
            presidio_entity = self.POLISH_TO_PRESIDIO_MAPPING.get(ent.label_)
            if presidio_entity and presidio_entity in entities:
                result = RecognizerResult(
                    entity_type=presidio_entity,
                    start=ent.start_char,
                    end=ent.end_char,
                    score=0.85,
                )
                results.append(result)

        return results


class PolishPiiPlugin(RecognizerPlugin):
    """Built-in Polish PII recognition plugin."""

    @property
    def name(self) -> str:
        return "polish_pii"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def description(self) -> str:
        return "Polish PII recognition with SpaCy NER label mapping (persName, placeName, orgName)"

    def get_recognizers(self) -> list:
        return [PolishSpacyRecognizer()]

    def get_supported_language(self) -> str:
        return "pl"
