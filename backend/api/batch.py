"""
Batch anonymization endpoint - process multiple texts in one request.
"""

import time
import logging
from flask import Blueprint, jsonify, request, current_app

logger = logging.getLogger(__name__)
batch_bp = Blueprint('batch', __name__)


@batch_bp.route('/anonymize/batch', methods=['POST'])
def anonymize_batch():
    """
    Batch anonymize multiple texts.

    Request JSON:
        {
            "items": [
                {"text": "Jan Kowalski", "language": "pl"},
                {"text": "John Smith", "language": "en"}
            ],
            "entities": ["PERSON", "EMAIL_ADDRESS"]  // optional global filter
        }

    Response JSON:
        {
            "results": [
                {"original_text": "...", "anonymized_text": "...", "entities_found": [...]},
                ...
            ],
            "stats": {"total_items": 2, "total_entities": 5, "processing_time_ms": 120}
        }
    """
    registry = current_app.extensions.get('engine_registry')
    if registry is None:
        return jsonify({'error': 'Service not ready'}), 503

    data = request.get_json()
    if not data or 'items' not in data:
        return jsonify({
            'error': 'Invalid request',
            'message': 'Missing "items" field'
        }), 400

    items = data['items']
    if not isinstance(items, list) or len(items) == 0:
        return jsonify({
            'error': 'Invalid request',
            'message': '"items" must be a non-empty list'
        }), 400

    if len(items) > 100:
        return jsonify({
            'error': 'Invalid request',
            'message': 'Maximum 100 items per batch'
        }), 400

    global_entities = data.get('entities')
    enabled = registry.get_enabled_entities()
    supported_langs = current_app.config.get('PRESIDIO_LANGUAGES', ['pl'])
    default_lang = supported_langs[0]

    start_time = time.time()
    results = []
    total_entities = 0

    for item in items:
        text = item.get('text', '')
        if not text or not text.strip():
            results.append({
                'original_text': text,
                'anonymized_text': text,
                'entities_found': [],
            })
            continue

        language = item.get('language', default_lang)
        if language not in supported_langs:
            language = default_lang

        entities_filter = item.get('entities') or global_entities
        if entities_filter:
            entities_to_use = list(set(entities_filter) & set(enabled))
        else:
            entities_to_use = enabled

        try:
            analyzer_results = registry.analyze(
                text=text,
                language=language,
                entities=entities_to_use,
            )

            anon_result = registry.anonymize(text=text, analyzer_results=analyzer_results)

            entities_found = [
                {
                    'type': r.entity_type,
                    'start': r.start,
                    'end': r.end,
                    'score': round(r.score, 2),
                    'text': text[r.start:r.end],
                }
                for r in analyzer_results
            ]

            total_entities += len(analyzer_results)
            results.append({
                'original_text': text,
                'anonymized_text': anon_result['anonymized_text'],
                'entities_found': entities_found,
                'language': language,
            })
        except Exception as e:
            logger.error(f"Batch item error: {e}")
            results.append({
                'original_text': text,
                'anonymized_text': text,
                'entities_found': [],
                'error': str(e),
            })

    processing_time = int((time.time() - start_time) * 1000)

    return jsonify({
        'results': results,
        'stats': {
            'total_items': len(items),
            'total_entities': total_entities,
            'processing_time_ms': processing_time,
        }
    }), 200
