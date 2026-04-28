"""
Moduł anonimizacji PII wykorzystujący Presidio AnonymizerEngine.
Zastępuje wykryte encje odpowiednimi maskami zgodnie z konfiguracją.
"""

import logging
from typing import Dict, Any, List, Tuple

from presidio_analyzer import RecognizerResult
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

logger = logging.getLogger("app.anonymizer")


def anonymize_text(
    text: str,
    analyzer_results: List[RecognizerResult],
    config: Dict[str, Any]
) -> str:
    """
    Anonimizuje tekst zastępując wykryte encje odpowiednimi maskami.

    Args:
        text: Tekst do zanonimizowania
        analyzer_results: Lista wyników z Presidio Analyzer
        config: Słownik konfiguracji z maskami dla encji

    Returns:
        str: Zanonimizowany tekst

    Example:
        >>> text = "Jan Kowalski, email: jan@example.com"
        >>> results = analyzer.analyze(text, ...)
        >>> anonymized = anonymize_text(text, results, config)
        >>> print(anonymized)
        [OSOBA], email: [EMAIL]
    """
    if not analyzer_results:
        logger.debug("Brak wykrytych encji do zanonimizowania")
        return text

    # Utwórz engine anonimizacji
    anonymizer = AnonymizerEngine()

    # Przygotuj mapowanie encji na operatory (maski)
    operators = {}
    for entity_name, entity_config in config['entities'].items():
        mask = entity_config.get('mask', f"[{entity_name}]")
        operators[entity_name] = OperatorConfig("replace", {"new_value": mask})

    # Loguj informacje o wykrytych encjach (bez wartości PII!)
    entity_counts = {}
    for result in analyzer_results:
        entity_counts[result.entity_type] = entity_counts.get(result.entity_type, 0) + 1

    logger.info(f"Wykryto encje: {entity_counts}")

    # Wykonaj anonimizację
    anonymized_result = anonymizer.anonymize(
        text=text,
        analyzer_results=analyzer_results,
        operators=operators
    )

    logger.debug(f"Anonimizacja zakończona. Długość tekstu: {len(text)} -> {len(anonymized_result.text)}")

    return anonymized_result.text


def anonymize_with_mapping(
    text: str,
    analyzer_results: List[RecognizerResult],
    config: Dict[str, Any]
) -> Tuple[str, Dict[str, str]]:
    """
    Anonimizuje tekst używając numerowanych masek (np. [OSOBA_1], [OSOBA_2])
    i zwraca mapping potrzebny do późniejszej deanonimizacji.

    Numerowanie rozwiązuje problem kolizji: jeśli dwa różne PERSON-y zostaną
    zmaskowane jako [OSOBA], straciłbyś informację który mask = który original.
    Numerowanie per-typ zachowuje pełną odwracalność.

    Returns:
        (anonymized_text, mapping) gdzie mapping = {mask: original}.
        Mapping należy traktować jak sekret — zawiera oryginalne PII.

    Example:
        >>> text, mapping = anonymize_with_mapping(
        ...     "Jan Kowalski i Anna Nowak", results, config
        ... )
        >>> text
        '[OSOBA_1] i [OSOBA_2]'
        >>> mapping
        {'[OSOBA_1]': 'Jan Kowalski', '[OSOBA_2]': 'Anna Nowak'}
    """
    if not analyzer_results:
        return text, {}

    # Posortuj malejąco po pozycji startowej, żeby zamiana od końca nie psuła indeksów wcześniejszych encji.
    sorted_results = sorted(analyzer_results, key=lambda r: r.start, reverse=True)

    counters: Dict[str, int] = {}
    mapping: Dict[str, str] = {}
    out = text

    # Najpierw policz wystąpienia per-typ, żeby wiedzieć czy w ogóle numerować.
    counts_total: Dict[str, int] = {}
    for r in analyzer_results:
        counts_total[r.entity_type] = counts_total.get(r.entity_type, 0) + 1

    # Numery przydzielamy w kolejności wystąpienia w tekście (od lewej),
    # czyli w odwrotnej kolejności do iteracji (od prawej).
    # Dlatego liczymy od total w dół.
    next_index_per_type: Dict[str, int] = {t: counts_total[t] for t in counts_total}

    for r in sorted_results:
        entity_cfg = config.get('entities', {}).get(r.entity_type, {})
        base_mask = entity_cfg.get('mask', f"[{r.entity_type}]")

        if counts_total[r.entity_type] > 1:
            idx = next_index_per_type[r.entity_type]
            next_index_per_type[r.entity_type] -= 1
            # Zamień ostatni ']' na '_N]' żeby zachować estetykę masek z konfiguracji.
            if base_mask.endswith(']'):
                mask = f"{base_mask[:-1]}_{idx}]"
            else:
                mask = f"{base_mask}_{idx}"
        else:
            mask = base_mask

        original_value = text[r.start:r.end]
        mapping[mask] = original_value
        out = out[:r.start] + mask + out[r.end:]

    logger.info(
        "Anonimizacja z mappingiem: %d encji, %d unikalnych masek",
        len(analyzer_results),
        len(mapping),
    )

    return out, mapping


def deanonymize_text(anonymized_text: str, mapping: Dict[str, str]) -> Tuple[str, int]:
    """
    Odwraca anonimizację stosując mapping. Zwraca tekst i liczbę dokonanych zamian.

    Sortujemy maski po długości malejąco, żeby `[OSOBA_10]` zostało zamienione
    przed `[OSOBA_1]` i nie złapało się jako prefiks.
    """
    if not mapping:
        return anonymized_text, 0

    out = anonymized_text
    replacements = 0
    for mask in sorted(mapping.keys(), key=len, reverse=True):
        if mask in out:
            out = out.replace(mask, mapping[mask])
            replacements += 1
    return out, replacements


def prepare_anonymization_report(
    analyzer_results: List[RecognizerResult],
    config: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Przygotowuje raport z analizy wykrytych encji (bez wartości PII).

    Args:
        analyzer_results: Lista wyników z Presidio Analyzer
        config: Słownik konfiguracji

    Returns:
        dict: Raport zawierający statystyki wykrytych encji
    """
    if not analyzer_results:
        return {"total_detections": 0, "entities": {}}

    # Zlicz wykrycia według typów
    entity_stats = {}
    for result in analyzer_results:
        entity_type = result.entity_type

        if entity_type not in entity_stats:
            entity_stats[entity_type] = {
                "count": 0,
                "mask": config['entities'].get(entity_type, {}).get('mask', f"[{entity_type}]"),
                "avg_score": 0.0,
                "scores": []
            }

        entity_stats[entity_type]["count"] += 1
        entity_stats[entity_type]["scores"].append(result.score)

    # Oblicz średnie score
    for entity_type in entity_stats:
        scores = entity_stats[entity_type]["scores"]
        entity_stats[entity_type]["avg_score"] = sum(scores) / len(scores)
        del entity_stats[entity_type]["scores"]  # Usuń szczegółowe score z raportu

    total_detections = sum(stats["count"] for stats in entity_stats.values())

    report = {
        "total_detections": total_detections,
        "entities": entity_stats,
        "threshold_used": config.get('threshold', 0.35)
    }

    logger.info(f"Wygenerowano raport: {total_detections} wykrytych encji")

    return report
