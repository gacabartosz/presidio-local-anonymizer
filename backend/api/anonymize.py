"""
Anonymization endpoint - core functionality.
Multi-language support with backward-compatible response shape.
"""

import time
import logging
from datetime import datetime
from collections import deque

from flask import Blueprint, jsonify, request, current_app

logger = logging.getLogger(__name__)
anonymize_bp = Blueprint('anonymize', __name__)

# In-memory logs storage (max 100 entries)
anonymization_logs = deque(maxlen=100)


def _get_registry():
    """Get engine registry from app context."""
    registry = current_app.extensions.get('engine_registry')
    if registry is None:
        return None
    return registry


def _detect_language(text: str) -> str:
    """Detect language or return default."""
    try:
        from core.language import LanguageDetector
        languages = current_app.config.get('PRESIDIO_LANGUAGES', ['pl'])
        detector = LanguageDetector(languages, default=languages[0])
        return detector.detect(text)
    except Exception:
        languages = current_app.config.get('PRESIDIO_LANGUAGES', ['pl'])
        return languages[0]


@anonymize_bp.route('/anonymize', methods=['POST'])
def anonymize():
    """
    Anonymize text endpoint.

    Request JSON:
        {
            "text": "Jan Kowalski, PESEL: 92010212345",
            "language": "pl",              // Optional - auto-detect if omitted
            "entities": ["PERSON"],        // Optional filter
            "score_threshold": 0.35,       // Optional override
            "return_mapping": false        // Optional - for deanonymization
        }

    Response JSON (backward compatible):
        {
            "original_text": "...",
            "anonymized_text": "...",
            "entities_found": [...],
            "stats": { "total_entities": N, "processing_time_ms": M },
            "language": "pl",
            "mapping": {...}               // Only if return_mapping=true
        }
    """
    registry = _get_registry()
    if registry is None:
        return jsonify({
            'error': 'Service not ready',
            'message': 'Presidio Analyzer failed to initialize'
        }), 503

    data = request.get_json()
    if not data or 'text' not in data:
        return jsonify({
            'error': 'Invalid request',
            'message': 'Missing "text" field in request body'
        }), 400

    text = data.get('text', '')
    if not text or not text.strip():
        return jsonify({
            'error': 'Invalid request',
            'message': 'Text cannot be empty'
        }), 400

    # Get parameters
    language = data.get('language')
    entities_filter = data.get('entities')
    score_threshold = data.get('score_threshold')
    return_mapping = data.get('return_mapping', False)

    # Auto-detect language if not provided
    if not language:
        language = _detect_language(text)

    # Ensure language is supported
    supported = current_app.config.get('PRESIDIO_LANGUAGES', ['pl'])
    if language not in supported:
        language = supported[0]

    try:
        start_time = time.time()

        # Get enabled entities
        enabled_entities = registry.get_enabled_entities()
        if entities_filter:
            entities_to_use = list(set(entities_filter) & set(enabled_entities))
        else:
            entities_to_use = enabled_entities

        # Analyze
        results = registry.analyze(
            text=text,
            language=language,
            entities=entities_to_use,
            score_threshold=score_threshold,
        )

        # Anonymize
        anon_result = registry.anonymize(
            text=text,
            analyzer_results=results,
            return_mapping=return_mapping,
        )

        processing_time = int((time.time() - start_time) * 1000)

        # Build entity details
        entities_found = [
            {
                'type': r.entity_type,
                'start': r.start,
                'end': r.end,
                'score': round(r.score, 2),
                'text': text[r.start:r.end],
            }
            for r in results
        ]

        response = {
            'original_text': text,
            'anonymized_text': anon_result['anonymized_text'],
            'entities_found': entities_found,
            'stats': {
                'total_entities': len(results),
                'processing_time_ms': processing_time,
            },
            'language': language,
        }

        if return_mapping and 'mapping' in anon_result:
            response['mapping'] = anon_result['mapping']

        # Log
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'anonymized_text': anon_result['anonymized_text'],
            'entities_count': len(results),
            'entities_types': list({r.entity_type for r in results}),
            'processing_time_ms': processing_time,
            'language': language,
        }
        anonymization_logs.append(log_entry)

        logger.info(f"Anonymized: {len(results)} entities, {processing_time}ms, lang={language}")
        return jsonify(response), 200

    except Exception as e:
        logger.error(f"Anonymization error: {e}", exc_info=True)
        return jsonify({
            'error': 'Anonymization failed',
            'message': str(e)
        }), 500


@anonymize_bp.route('/entities/registry', methods=['GET'])
def entity_registry():
    """List all available recognizers and their supported entities."""
    registry = _get_registry()
    if registry is None:
        return jsonify({'error': 'Service not ready'}), 503

    return jsonify({
        'recognizers': registry.get_all_recognizers(),
        'enabled_entities': registry.get_enabled_entities(),
    }), 200


@anonymize_bp.route('/logs', methods=['GET'])
def get_logs():
    """Get anonymization logs."""
    try:
        limit = request.args.get('limit', 20, type=int)
        limit = min(limit, 100)

        logs_list = list(anonymization_logs)
        logs_list.reverse()
        limited_logs = logs_list[:limit]

        return jsonify({
            'logs': limited_logs,
            'total': len(anonymization_logs)
        }), 200

    except Exception as e:
        logger.error(f"Error retrieving logs: {e}", exc_info=True)
        return jsonify({
            'error': 'Failed to retrieve logs',
            'message': str(e)
        }), 500


@anonymize_bp.route('/logs/clear', methods=['POST'])
def clear_logs():
    """Clear all anonymization logs."""
    try:
        anonymization_logs.clear()
        return jsonify({'message': 'Logs cleared successfully'}), 200
    except Exception as e:
        return jsonify({
            'error': 'Failed to clear logs',
            'message': str(e)
        }), 500
