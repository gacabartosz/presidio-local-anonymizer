"""
Plugin management API endpoints.
"""

import logging
from flask import Blueprint, jsonify, current_app

logger = logging.getLogger(__name__)
plugins_bp = Blueprint('plugins', __name__)


@plugins_bp.route('/plugins', methods=['GET'])
def list_plugins():
    """List all discovered and loaded plugins."""
    plugins = current_app.extensions.get('plugins', {})

    plugin_list = []
    for name, plugin in plugins.items():
        plugin_list.append({
            'name': plugin.name,
            'version': plugin.version,
            'description': plugin.description,
            'type': type(plugin).__bases__[0].__name__ if type(plugin).__bases__ else 'Unknown',
            'loaded': True,
        })

    # Also show discovered but not loaded
    loader = current_app.extensions.get('plugin_loader')
    if loader:
        try:
            discovered = loader.discover_plugins()
            for name in discovered:
                if name not in plugins:
                    plugin_list.append({
                        'name': name,
                        'version': 'unknown',
                        'description': '',
                        'type': 'Unknown',
                        'loaded': False,
                    })
        except Exception:
            pass

    return jsonify({
        'plugins': plugin_list,
        'total': len(plugin_list),
    }), 200


@plugins_bp.route('/plugins/<name>/enable', methods=['POST'])
def enable_plugin(name):
    """Enable a specific plugin."""
    loader = current_app.extensions.get('plugin_loader')
    plugins = current_app.extensions.get('plugins', {})

    if name in plugins:
        return jsonify({'message': f'Plugin {name} is already loaded'}), 200

    if not loader:
        return jsonify({'error': 'Plugin system not available'}), 503

    try:
        discovered = loader.discover_plugins()
        if name not in discovered:
            return jsonify({'error': f'Plugin {name} not found'}), 404

        plugin = loader.load_plugin(name, discovered[name], current_app._get_current_object())

        # Register recognizers if applicable
        registry = current_app.extensions.get('engine_registry')
        if registry and hasattr(plugin, 'get_recognizers'):
            for recognizer in plugin.get_recognizers():
                registry.register_recognizer(recognizer)

        plugins[name] = plugin
        return jsonify({'message': f'Plugin {name} enabled'}), 200

    except Exception as e:
        logger.error(f"Failed to enable plugin {name}: {e}")
        return jsonify({'error': f'Failed to enable plugin: {e}'}), 500


@plugins_bp.route('/plugins/<name>/disable', methods=['POST'])
def disable_plugin(name):
    """Disable a specific plugin."""
    plugins = current_app.extensions.get('plugins', {})

    if name not in plugins:
        return jsonify({'error': f'Plugin {name} not loaded'}), 404

    try:
        plugin = plugins.pop(name)
        plugin.on_unload()
        return jsonify({'message': f'Plugin {name} disabled'}), 200
    except Exception as e:
        logger.error(f"Failed to disable plugin {name}: {e}")
        return jsonify({'error': f'Failed to disable plugin: {e}'}), 500
