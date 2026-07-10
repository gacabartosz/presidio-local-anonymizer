"""
Deanonymization endpoint - reverse anonymization using mapping.
"""

import logging
from flask import Blueprint, jsonify, request

logger = logging.getLogger(__name__)
deanonymize_bp = Blueprint('deanonymize', __name__)


@deanonymize_bp.route('/deanonymize', methods=['POST'])
def deanonymize():
    """
    Reverse anonymization using provided mapping.

    Request JSON:
        {
            "anonymized_text": "[OSOBA], PESEL: [PESEL]",
            "mapping": {
                "[OSOBA]": "Jan Kowalski",
                "[PESEL]": "92010212345"
            }
        }

    Response JSON:
        {
            "original_text": "Jan Kowalski, PESEL: 92010212345",
            "replacements_made": 2
        }
    """
    data = request.get_json()

    if not data or 'anonymized_text' not in data or 'mapping' not in data:
        return jsonify({
            'error': 'Invalid request',
            'message': 'Missing "anonymized_text" or "mapping" fields'
        }), 400

    anonymized_text = data['anonymized_text']
    mapping = data['mapping']

    if not isinstance(mapping, dict):
        return jsonify({
            'error': 'Invalid request',
            'message': '"mapping" must be a dictionary'
        }), 400

    try:
        result_text = anonymized_text
        replacements = 0

        # Sort by length descending to avoid partial replacements
        for mask, original in sorted(mapping.items(), key=lambda x: len(x[0]), reverse=True):
            if mask in result_text:
                result_text = result_text.replace(mask, original)
                replacements += 1

        return jsonify({
            'original_text': result_text,
            'replacements_made': replacements,
        }), 200

    except Exception as e:
        logger.error(f"Deanonymization error: {e}", exc_info=True)
        return jsonify({
            'error': 'Deanonymization failed',
            'message': str(e)
        }), 500
