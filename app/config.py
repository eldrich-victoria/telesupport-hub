import os
import secrets
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Base Configuration Class"""
    # Security
    SECRET_KEY = os.environ.get('SECRET_KEY')
    if not SECRET_KEY:
        # Generate a secure fallback key for development, but log a warning
        SECRET_KEY = secrets.token_hex(32)
        # We will log this warning during app startup in the factory
    
    # Cookie security settings
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # Session Timeout (15 minutes)
    SESSION_TIMEOUT_SECONDS = 900
    
    # Environment-only Admin/Agent credentials (NO hardcoded fallbacks allowed)
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL')
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD')
    
    # Database Settings
    DB_HOST = os.environ.get('DB_HOST')
    DB_PORT = os.environ.get('DB_PORT', '3306')
    DB_USER = os.environ.get('DB_USER')
    DB_PASSWORD = os.environ.get('DB_PASSWORD')
    DB_NAME = os.environ.get('DB_NAME')
    
    # Pooling
    DB_POOL_NAME = os.environ.get('DB_POOL_NAME', 'telesupport_pool')
    try:
        DB_POOL_SIZE = int(os.environ.get('DB_POOL_SIZE', '5'))
    except ValueError:
        DB_POOL_SIZE = 5

    @classmethod
    def validate(cls):
        """Validate critical configuration parameters.
        Raises ValueError if mandatory configurations are completely missing.
        """
        missing_db_configs = []
        if not cls.DB_HOST:
            missing_db_configs.append('DB_HOST')
        if not cls.DB_USER:
            missing_db_configs.append('DB_USER')
        if not cls.DB_PASSWORD:
            missing_db_configs.append('DB_PASSWORD')
        if not cls.DB_NAME:
            missing_db_configs.append('DB_NAME')

        if missing_db_configs:
            raise ValueError(
                f"Missing critical database configuration variables: {', '.join(missing_db_configs)}. "
                "Please configure them in your .env file or environment."
            )

        try:
            int(cls.DB_PORT)
        except ValueError:
            raise ValueError(f"Invalid DB_PORT: {cls.DB_PORT}. Port must be a numeric integer value.")

class DevelopmentConfig(Config):
    """Development Configuration"""
    DEBUG = True
    SESSION_COOKIE_SECURE = False  # Allow HTTP sessions in development

class ProductionConfig(Config):
    """Production Configuration"""
    DEBUG = False
    
    # Enforce strict secret check in production
    @classmethod
    def validate(cls):
        super().validate()
        secret = os.environ.get('SECRET_KEY')
        if not secret or secret == 'super-secret-tele-support-key-change-in-production':
            raise ValueError(
                "CRITICAL: INSECURE SECRET_KEY DETECTED. "
                "A strong custom SECRET_KEY must be set in the production environment."
            )

class TestingConfig(Config):
    """Testing Configuration"""
    TESTING = True
    DEBUG = True
    SESSION_COOKIE_SECURE = False
    DB_NAME = "telesupport_test_db"

config_by_name = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
