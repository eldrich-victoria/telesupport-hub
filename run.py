import os
from app import create_app
from app.utils.logger import logger

# Retrieve configurations from environment
flask_env = os.environ.get('FLASK_ENV', 'development')

# Initialize the Flask application through the factory pattern
app = create_app(config_name=flask_env)

if __name__ == '__main__':
    # Retrieve port binding or default to 5000
    try:
        port_num = int(os.environ.get('FLASK_RUN_PORT', 5000))
    except ValueError:
        port_num = 5000

    # Retrieve host binding or default to localhost
    host_ip = os.environ.get('FLASK_RUN_HOST', '127.0.0.1')

    # Determine debug state
    debug_state = app.config.get('DEBUG', True)

    logger.info(f"Starting TeleSupport Hub web server on http://{host_ip}:{port_num} in '{flask_env}' mode.")
    
    app.run(
        host=host_ip,
        port=port_num,
        debug=debug_state
    )
