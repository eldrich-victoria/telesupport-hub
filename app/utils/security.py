import secrets
from flask import session, request
from app.utils.errors import ForbiddenError
from app.utils.logger import logger

def generate_csrf_token():
    """Generate and store a secure random CSRF token in session if not already set."""
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(32)
    return session['csrf_token']

def validate_csrf():
    """Validates the CSRF token from form requests or JSON headers.
    
    Raises:
        ForbiddenError: If token is missing or mismatched.
    """
    # CSRF check is only applicable for modifying HTTP methods
    if request.method in ['POST', 'PUT', 'DELETE', 'PATCH']:
        # Allow disabling CSRF for testing or non-session endpoints if necessary,
        # but in standard cases enforce it.
        session_token = session.get('csrf_token')
        if not session_token:
            logger.warning("CSRF validation failed: No token found in active session.")
            raise ForbiddenError("Session CSRF token missing. Please refresh the page.")

        # Try to extract the token from form data or headers
        request_token = request.form.get('csrf_token')
        if not request_token:
            request_token = request.headers.get('X-CSRF-Token')

        if not request_token or not secrets.compare_digest(session_token, request_token):
            logger.warning(
                f"CSRF validation failed: Token mismatch. "
                f"Session token: {session_token[:6]}... | Request token: {request_token[:6] if request_token else 'None'}"
            )
            raise ForbiddenError("Invalid CSRF safety token validation failed.")
