"""
Deanonymize endpoint - reverse anonymization using a mapping returned
earlier by /api/anonymize when called with `return_mapping=true`.
"""

import logging
from flask import Blueprint, jsonify, request

from core.anonymizer import deanonymize_text

logger = logging.getLogger(__name__)
deanonymize_bp = Blueprint('deanonymize', __name__)


@deanonymize_bp.route('/deanonymize', methods=['POST'])
def deanonymize():
    """
    Restore original PII inside an anonymized string.

    Request JSON:
        {
            "anonymized_text": "[OSOBA_1] i [OSOBA_2], PESEL: [PESEL]",
            "mapping": {
                "[OSOBA_1]": "Jan Kowalski",
                "[OSOBA_2]": "Anna Nowak",
                "[PESEL]": "92010212345"
            }
        }

    Response JSON:
        {
            "original_text": "Jan Kowalski i Anna Nowak, PESEL: 92010212345",
            "replacements_made": 3
        }
    """
    data = request.get_json(silent=True)

    if not data or 'anonymized_text' not in data or 'mapping' not in data:
        return jsonify({
            'error': 'Invalid request',
            'message': 'Missing "anonymized_text" or "mapping" fields'
        }), 400

    anonymized_text = data['anonymized_text']
    mapping = data['mapping']

    if not isinstance(anonymized_text, str):
        return jsonify({
            'error': 'Invalid request',
            'message': '"anonymized_text" must be a string'
        }), 400

    if not isinstance(mapping, dict):
        return jsonify({
            'error': 'Invalid request',
            'message': '"mapping" must be a dictionary of {mask: original}'
        }), 400

    try:
        result_text, replacements = deanonymize_text(anonymized_text, mapping)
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
