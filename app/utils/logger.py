import os
import logging
from logging.handlers import RotatingFileHandler

def setup_logging(app_name="telesupport"):
    """Set up structured, CloudWatch-ready logging with distinct log files.
    
    Separates logs into app.log, error.log, and security.log.
    
    Returns:
        tuple: (app_logger, security_logger)
    """
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'logs')
    os.makedirs(log_dir, exist_ok=True)

    app_log_path = os.path.join(log_dir, 'app.log')
    error_log_path = os.path.join(log_dir, 'error.log')
    security_log_path = os.path.join(log_dir, 'security.log')

    # Standard CloudWatch-ready ISO 8601 formatting with consistent UTC timestamp formatting
    log_format = logging.Formatter(
        '[%(asctime)s] [%(levelname)s] [%(name)s] [%(module)s:%(lineno)d]: %(message)s',
        datefmt='%Y-%m-%dT%H:%M:%SZ'
    )

    # 1. Main General Application Logger Configuration
    logger = logging.getLogger(app_name)
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        # A. Info / General Rotating File Handler (captures all logs up to INFO/DEBUG)
        app_file_handler = RotatingFileHandler(
            app_log_path, maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8'
        )
        app_file_handler.setLevel(logging.DEBUG)
        app_file_handler.setFormatter(log_format)
        logger.addHandler(app_file_handler)

        # B. Error-only Rotating File Handler (captures WARNING, ERROR, CRITICAL)
        error_file_handler = RotatingFileHandler(
            error_log_path, maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8'
        )
        error_file_handler.setLevel(logging.WARNING)
        error_file_handler.setFormatter(log_format)
        logger.addHandler(error_file_handler)

        # C. Console Handler for visibility in CLI / stdout
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(log_format)
        logger.addHandler(console_handler)

    # 2. Distinct Security Events Logger Configuration
    security_logger = logging.getLogger(f"{app_name}_security")
    security_logger.setLevel(logging.INFO)
    security_logger.propagate = False # Prevent security logs from bubbling up to general app.log

    if not security_logger.handlers:
        # D. Security Specific Rotating File Handler
        security_file_handler = RotatingFileHandler(
            security_log_path, maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8'
        )
        security_file_handler.setLevel(logging.INFO)
        security_file_handler.setFormatter(log_format)
        security_logger.addHandler(security_file_handler)

        # E. Security Console Warning Handler
        console_sec_handler = logging.StreamHandler()
        console_sec_handler.setLevel(logging.WARNING)
        console_sec_handler.setFormatter(log_format)
        security_logger.addHandler(console_sec_handler)

    return logger, security_logger

# Initialize singletons for project-wide import
logger, security_logger = setup_logging()
