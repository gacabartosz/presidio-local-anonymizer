"""
Batch anonymization - process up to 100 texts in one request.
Lets clients amortize HTTP overhead when anonymizing many short strings
(form fields, table rows, chat history).
"""

import time
import logging
from flask import Blueprint, jsonify, request

from core.analyzer import get_supported_entities
from core.anonymizer import anonymize_text

logger = logging.getLogger(__name__)
batch_bp = Blueprint('batch', __name__)

MAX_ITEMS_PER_BATCH = 100


@batch_bp.route('/anonymize/batch', methods=['POST'])
def anonymize_batch():
    """
    Batch-anonymize multiple texts.

    Request JSON:
        {
            "items": [
                {"text": "Jan Kowalski"},
                {"text": "PESEL: 92010212345"}
            ],
            "entities": ["PERSON", "PL_PESEL"]   // optional, applies to all items
        }

    Response JSON:
        {
            "results": [
                {"original_text": "...", "anonymized_text": "...", "entities_found": [...]},
                ...
            ],
            "stats": {
                "total_items": 2,
                "total_entities": 2,
                "processing_time_ms": 84
            }
        }

    Rate-limited indirectly: items capped at MAX_ITEMS_PER_BATCH and the whole
    request is bounded by app.MAX_CONTENT_LENGTH.
    """
    # Late import to avoid pulling Presidio at module import time during tests
    # that don't need it.
    from api.anonymize import analyzer, config

    if analyzer is None or config is None:
        return jsonify({
            'error': 'Service not ready',
            'message': 'Presidio Analyzer failed to initialize'
        }), 503

    data = request.get_json(silent=True)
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

    if len(items) > MAX_ITEMS_PER_BATCH:
        return jsonify({
            'error': 'Invalid request',
            'message': f'Maximum {MAX_ITEMS_PER_BATCH} items per batch'
        }), 400

    enabled = get_supported_entities(config)
    global_entities = data.get('entities')

    start = time.time()
    results = []
    total_entities = 0

    for item in items:
        if not isinstance(item, dict):
            results.append({'error': 'Item must be an object', 'original_text': '', 'anonymized_text': '', 'entities_found': []})
            continue

        text = item.get('text', '')
        if not text or not text.strip():
            results.append({
                'original_text': text,
                'anonymized_text': text,
                'entities_found': [],
            })
            continue

        per_item_filter = item.get('entities') or global_entities
        if per_item_filter:
            entities_to_use = list(set(per_item_filter) & set(enabled))
        else:
            entities_to_use = enabled

        try:
            analyzer_results = analyzer.analyze(
                text=text,
                language='pl',
                entities=entities_to_use,
            )
            anonymized = anonymize_text(text, analyzer_results, config)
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
                'anonymized_text': anonymized,
                'entities_found': entities_found,
            })
        except Exception as e:
            logger.error(f"Batch item failed: {e}")
            results.append({
                'original_text': text,
                'anonymized_text': text,
                'entities_found': [],
                'error': str(e),
            })

    elapsed = int((time.time() - start) * 1000)
    return jsonify({
        'results': results,
        'stats': {
            'total_items': len(items),
            'total_entities': total_entities,
            'processing_time_ms': elapsed,
        }
    }), 200
