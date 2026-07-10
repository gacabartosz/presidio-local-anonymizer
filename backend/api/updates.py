"""
Update checking endpoint - checks PyPI for newer Presidio versions.
"""

import logging
from flask import Blueprint, jsonify

logger = logging.getLogger(__name__)
updates_bp = Blueprint('updates', __name__)


@updates_bp.route('/updates/check', methods=['GET'])
def check_updates():
    """Check for available updates to Presidio and dependencies."""
    try:
        from scripts.check_updates import get_update_report
        report = get_update_report()
        has_updates = any(r['update_available'] for r in report)
        return jsonify({
            'has_updates': has_updates,
            'packages': report,
        }), 200
    except Exception as e:
        logger.error(f"Update check failed: {e}")
        return jsonify({
            'error': 'Update check failed',
            'message': str(e)
        }), 500
