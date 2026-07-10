"""
Health check endpoint with dependency status and dynamic version.
"""

from flask import Blueprint, jsonify, current_app
from pathlib import Path

health_bp = Blueprint('health', __name__)


def _read_version() -> str:
    """Read version from VERSION file."""
    for path in [
        Path(__file__).parent.parent.parent / 'VERSION',
        Path('/app/VERSION'),
    ]:
        try:
            return path.read_text().strip()
        except FileNotFoundError:
            continue
    return 'unknown'


@health_bp.route('/health', methods=['GET'])
def health_check():
    """Health check with full dependency status."""
    registry = current_app.extensions.get('engine_registry')
    plugins = current_app.extensions.get('plugins', {})

    engines_ok = registry is not None and registry.is_healthy()
    status = 'healthy' if engines_ok else 'degraded'
    code = 200 if engines_ok else 503

    return jsonify({
        'status': status,
        'service': 'presidio-browser-anonymizer',
        'version': _read_version(),
        'engines': {
            'analyzer': registry.analyzer_status() if registry else 'not_initialized',
            'anonymizer': registry.anonymizer_status() if registry else 'not_initialized',
        },
        'languages': current_app.config.get('PRESIDIO_LANGUAGES', []),
        'plugins_loaded': len(plugins),
    }), code
