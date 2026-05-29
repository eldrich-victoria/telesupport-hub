import os
import time
from flask import Flask, request, g, session
from app.config import config_by_name
from app.database.db import init_db_pool, check_db_health
from app.utils.logger import logger
from app.utils.errors import register_error_handlers

def create_app(config_name=None):
    """Application factory function to compile the Flask application.
    Configures environments, validates logs and configs, sets up connection pooling,
    binds routes, and registers custom error structures.
    """
    app = Flask(__name__)

    # 1. Determine environment configurations
    if not config_name:
        config_name = os.environ.get('FLASK_ENV', 'development')
    
    app_config = config_by_name.get(config_name, config_by_name['default'])
    app.config.from_object(app_config)

    # Startup Validation Suite (enforces production reliability and prevents half-running states)
    # A. Validate all critical configuration parameters exist
    missing_configs = []
    required_keys = ['SECRET_KEY', 'DB_HOST', 'DB_PORT', 'DB_USER', 'DB_PASSWORD', 'DB_NAME']
    for key in required_keys:
        val = app.config.get(key)
        if not val or val == 'super-secret-tele-support-key-change-in-production':
            missing_configs.append(key)
    if missing_configs:
        msg = f"CRITICAL STARTUP FAILURE: Mandatory configuration variables are missing or insecure: {', '.join(missing_configs)}"
        logger.critical(msg)
        raise SystemExit(msg)

    # B. Validate log directory is writable
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs')
    try:
        os.makedirs(log_dir, exist_ok=True)
        test_file = os.path.join(log_dir, '.write_test')
        with open(test_file, 'w') as f:
            f.write('write_test')
        os.remove(test_file)
    except Exception as e:
        msg = f"CRITICAL STARTUP FAILURE: Logs directory is not writable. Details: {str(e)}"
        logger.critical(msg)
        raise SystemExit(msg)

    # 2. Initialize the Database Connection Pool & Validate Connectivity
    db_success = init_db_pool(app_config)
    if not db_success:
        msg = "CRITICAL STARTUP FAILURE: Database connection pool could not be initialized at startup."
        logger.critical(msg)
        raise SystemExit(msg)
    else:
        # Run startup database migrations ONLY ONCE here
        from app.database.db import run_migrations
        try:
            run_migrations()
        except Exception as e:
            logger.critical(f"CRITICAL STARTUP FAILURE: Database migration crashed during boot: {str(e)}")
            raise SystemExit(f"Database migration crashed: {str(e)}")

    # 3. Security & Logging Middleware (adds CSRF check, session timeout, and trace logging)
    from app.utils.security import generate_csrf_token, validate_csrf

    @app.before_request
    def security_and_logging_middleware():
        # Start timer for performance tracking
        g.start_time = time.time()
        # Enforce secure session lifetime
        session.permanent = True
        
        # Enforce server-side inactivity timeout (15 minutes)
        if 'customer_id' in session or 'agent_email' in session:
            last_activity = session.get('_last_activity')
            now = time.time()
            timeout = app.config.get('SESSION_TIMEOUT_SECONDS', 900)
            
            if last_activity and (now - last_activity > timeout):
                from app.utils.logger import security_logger
                user_desc = session.get('customer_email') or session.get('agent_email') or 'Unknown'
                security_logger.info(
                    f"SECURITY EVENT | SESSION EXPIRED | "
                    f"Type: {'Customer' if 'customer_id' in session else 'Agent/Admin'} | "
                    f"User: {user_desc} | IP: {request.remote_addr}"
                )
                session.clear()
                # Create a fresh CSRF token so subsequent requests aren't immediately blocked by missing CSRF
                generate_csrf_token()
                if not request.path.startswith('/api') and request.endpoint != 'main.index':
                    flash("Your session has expired due to inactivity. Please sign in again.", "warning")
            else:
                session['_last_activity'] = now
        
        # Enforce CSRF token protection on modifying requests
        validate_csrf()

    @app.after_request
    def after_request_logging(response):
        if hasattr(g, 'start_time'):
            duration = time.time() - g.start_time
            # Format elapsed duration in milliseconds
            duration_ms = int(duration * 1000)
        else:
            duration_ms = 0

        # Log request details with IP, route info, status, and response duration
        logger.info(
            f"Method: {request.method} | "
            f"Path: {request.path} | "
            f"IP: {request.remote_addr} | "
            f"Status: {response.status_code} | "
            f"Duration: {duration_ms}ms"
        )
        
        # Slow request warning profiling (threshold: 1500ms)
        if duration_ms > 1500:
            logger.warning(
                f"SLOW REQUEST | {request.method} {request.path} | {duration_ms}ms | {response.status_code}"
            )
        return response

    # 4. Global Template Context Processors
    @app.context_processor
    def inject_global_vars():
        """Provides real-time database metrics and CSRF tokens to templates."""
        db_healthy, db_message = check_db_health()
        return {
            "db_healthy": db_healthy,
            "db_message": db_message,
            "flask_env": config_name,
            "csrf_token": generate_csrf_token()
        }

    # 5. Register Custom Exception Handlers
    register_error_handlers(app)

    # 6. Import and Register Blueprints
    from app.routes.main import main_bp
    from app.routes.api import api_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix='/api')

    logger.info(f"TeleSupport Hub Application Factory initialized in '{config_name}' environment.")
    return app
