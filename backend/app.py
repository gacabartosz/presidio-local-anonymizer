#!/usr/bin/env python3
"""
Presidio Browser Anonymizer - Backend API Server
Localhost service for real-time text anonymization in browser

Author: Bartosz Gaca
License: MIT
"""

import os
import sys
import logging
from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

# Add backend directory to path for imports
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))


def create_app(config_override: dict | None = None) -> Flask:
    """Application factory - creates and configures Flask app."""

    app = Flask(__name__, static_folder='../web-ui', static_url_path='')
    app.config['JSON_AS_ASCII'] = False

    # Load config from environment
    app.config['PRESIDIO_HOST'] = os.getenv('PRESIDIO_HOST', '127.0.0.1')
    app.config['PRESIDIO_PORT'] = int(os.getenv('PRESIDIO_PORT', '4222'))
    app.config['PRESIDIO_LOG_LEVEL'] = os.getenv('PRESIDIO_LOG_LEVEL', 'INFO')
    app.config['PRESIDIO_LANGUAGES'] = os.getenv('PRESIDIO_LANGUAGES', 'pl').split(',')
    app.config['PRESIDIO_CONFIG_DIR'] = os.getenv(
        'PRESIDIO_CONFIG_DIR',
        str(Path(__file__).parent / 'config')
    )
    app.config['PRESIDIO_PLUGINS_DIR'] = os.getenv('PRESIDIO_PLUGINS_DIR', '')

    if config_override:
        app.config.update(config_override)

    # Configure logging
    _configure_logging(app.config['PRESIDIO_LOG_LEVEL'])
    logger = logging.getLogger(__name__)

    # CORS
    CORS(app, resources={
        r"/*": {
            "origins": [
                "http://localhost:*",
                "http://127.0.0.1:*",
                "chrome-extension://*",
                "moz-extension://*"
            ]
        }
    })

    # Register blueprints
    from api.health import health_bp
    from api.anonymize import anonymize_bp
    from api.config import config_bp
    from api.setup import setup_bp
    from api.batch import batch_bp
    from api.plugins import plugins_bp
    from api.updates import updates_bp
    from api.deanonymize import deanonymize_bp

    app.register_blueprint(health_bp, url_prefix='/api')
    app.register_blueprint(anonymize_bp, url_prefix='/api')
    app.register_blueprint(config_bp, url_prefix='/api')
    app.register_blueprint(setup_bp, url_prefix='/api/setup')
    app.register_blueprint(batch_bp, url_prefix='/api')
    app.register_blueprint(plugins_bp, url_prefix='/api')
    app.register_blueprint(updates_bp, url_prefix='/api')
    app.register_blueprint(deanonymize_bp, url_prefix='/api')

    # Initialize engines
    with app.app_context():
        _initialize_engines(app, logger)
        _load_plugins(app, logger)

    # Root routes
    @app.route('/')
    @app.route('/dashboard')
    @app.route('/setup')
    def index():
        return send_from_directory('../web-ui', 'app.html')

    # Error handlers
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            'error': 'Not found',
            'message': 'The requested endpoint does not exist'
        }), 404

    @app.errorhandler(500)
    def internal_error(error):
        logger.error(f"Internal server error: {error}")
        return jsonify({
            'error': 'Internal server error',
            'message': 'An unexpected error occurred'
        }), 500

    logger.info("Presidio Browser Anonymizer initialized")
    return app


def _configure_logging(level: str) -> None:
    """Configure structured logging."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    try:
        import structlog
        structlog.configure(
            processors=[
                structlog.contextvars.merge_contextvars,
                structlog.processors.add_log_level,
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.dev.ConsoleRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(log_level),
        )
    except ImportError:
        pass

    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def _initialize_engines(app: Flask, logger: logging.Logger) -> None:
    """Initialize Presidio engines and store on app."""
    try:
        from core.engine_registry import EngineRegistry
        registry = EngineRegistry(
            languages=app.config['PRESIDIO_LANGUAGES'],
            config_dir=app.config['PRESIDIO_CONFIG_DIR'],
        )
        app.extensions['engine_registry'] = registry
        logger.info(
            f"EngineRegistry ready: languages={app.config['PRESIDIO_LANGUAGES']}"
        )
    except Exception as e:
        logger.error(f"Failed to initialize EngineRegistry: {e}")
        app.extensions['engine_registry'] = None


def _load_plugins(app: Flask, logger: logging.Logger) -> None:
    """Discover and load plugins."""
    try:
        from plugins.loader import PluginLoader
        loader = PluginLoader()
        discovered = loader.discover_plugins()
        loaded = {}

        for name, plugin_class in discovered.items():
            try:
                plugin = loader.load_plugin(name, plugin_class, app)
                loaded[name] = plugin
                logger.info(f"Loaded plugin: {name} v{plugin.version}")
            except Exception as e:
                logger.error(f"Failed to load plugin {name}: {e}")

        app.extensions['plugins'] = loaded
        app.extensions['plugin_loader'] = loader
    except Exception as e:
        logger.warning(f"Plugin system unavailable: {e}")
        app.extensions['plugins'] = {}
        app.extensions['plugin_loader'] = None


def main():
    """Start the Flask server (development mode)."""
    app = create_app()

    logger = logging.getLogger(__name__)
    logger.info("=" * 60)
    logger.info("Presidio Browser Anonymizer - Backend Service")
    logger.info("=" * 60)

    host = app.config['PRESIDIO_HOST']
    port = app.config['PRESIDIO_PORT']

    logger.info(f"Backend URL: http://{host}:{port}")
    logger.info(f"Dashboard: http://{host}:{port}/dashboard")
    logger.info("=" * 60)

    app.run(
        host=host,
        port=port,
        debug=False,
        threaded=True,
    )


if __name__ == '__main__':
    main()
