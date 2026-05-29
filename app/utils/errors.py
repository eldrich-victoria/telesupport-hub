import traceback
from flask import jsonify, render_template, request
from app.utils.logger import logger

class AppError(Exception):
    """Base application exception class for all custom errors."""
    def __init__(self, message, status_code=500, details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}

class ValidationError(AppError):
    """Raised when request validation checks fail (Status 400)."""
    def __init__(self, message, details=None):
        super().__init__(message, status_code=400, details=details)

class UnauthorizedError(AppError):
    """Raised when credentials or session validation fails (Status 401)."""
    def __init__(self, message="Authentication required.", details=None):
        super().__init__(message, status_code=401, details=details)

class ForbiddenError(AppError):
    """Raised when access is denied for an authenticated user (Status 403)."""
    def __init__(self, message="Access denied.", details=None):
        super().__init__(message, status_code=403, details=details)

class NotFoundError(AppError):
    """Raised when a requested resource is missing (Status 404)."""
    def __init__(self, message="Resource not found.", details=None):
        super().__init__(message, status_code=404, details=details)

class DatabaseError(AppError):
    """Raised when database query execution, connections, or pool operations fail (Status 500)."""
    def __init__(self, message="A database operation error occurred.", details=None):
        super().__init__(message, status_code=500, details=details)


def register_error_handlers(app):
    """Registers global error handlers on the Flask app.
    Translates standard errors and custom exceptions into unified HTML or JSON structures.
    """

    def is_api_request():
        """Helper to determine if request expects JSON response."""
        return request.path.startswith('/api/') or request.accept_mimetypes.best == 'application/json'

    def handle_error_response(message, status_code, details=None):
        """Format the response based on the request type (API vs HTML)."""
        if is_api_request():
            payload = {
                "success": False,
                "error": message,
                "status": status_code
            }
            if details:
                payload["details"] = details
            return jsonify(payload), status_code
        else:
            return render_template(
                'error.html',
                message=message,
                status_code=status_code,
                details=details
            ), status_code

    @app.errorhandler(AppError)
    def handle_app_error(err):
        # Specific custom application error handling
        logger.warning(
            f"AppError Handled: Status {err.status_code} | "
            f"Path: {request.method} {request.path} | Message: {err.message}"
        )
        
        # Security Event Logging
        if isinstance(err, ForbiddenError):
            from app.utils.logger import security_logger
            security_logger.warning(
                f"SECURITY EVENT | CSRF/FORBIDDEN VIOLATION | "
                f"Method: {request.method} | Path: {request.path} | "
                f"IP: {request.remote_addr} | Message: {err.message}"
            )
        elif isinstance(err, UnauthorizedError):
            from app.utils.logger import security_logger
            security_logger.warning(
                f"SECURITY EVENT | UNAUTHORIZED ACCESS ATTEMPT | "
                f"Method: {request.method} | Path: {request.path} | "
                f"IP: {request.remote_addr} | Message: {err.message}"
            )

        if isinstance(err, ForbiddenError) and not is_api_request():
            from flask import flash, redirect, url_for
            flash(err.message, "danger")
            ref = request.referrer
            if not ref or ref == request.url:
                ref = url_for('main.index')
            return redirect(ref)
        return handle_error_response(err.message, err.status_code, err.details)

    @app.errorhandler(400)
    def handle_bad_request(err):
        logger.warning(f"400 Bad Request: Path {request.method} {request.path}")
        return handle_error_response("Bad request: The server could not understand the request.", 400)

    @app.errorhandler(401)
    def handle_unauthorized(err):
        logger.warning(f"401 Unauthorized: Path {request.method} {request.path}")
        return handle_error_response("Unauthorized: Authentication is required to access this resource.", 401)

    @app.errorhandler(403)
    def handle_forbidden(err):
        logger.warning(f"403 Forbidden: Path {request.method} {request.path}")
        return handle_error_response("Forbidden: You do not have permissions to access this resource.", 403)

    @app.errorhandler(404)
    def handle_not_found(err):
        logger.warning(f"404 Not Found: Path {request.method} {request.path}")
        return handle_error_response("Resource not found: The requested URL does not exist.", 404)

    @app.errorhandler(500)
    @app.errorhandler(Exception)
    def handle_internal_server_error(err):
        # Capture full traceback and log it to error.log
        tb_str = traceback.format_exc()
        logger.error(
            f"CRITICAL: Unhandled Exception on {request.method} {request.path}\n"
            f"Error: {str(err)}\nTraceback:\n{tb_str}"
        )
        
        # In production/recruiter-quality, never expose direct traceback to client for security
        user_message = "An internal server error occurred. Please contact the administrator or try again later."
        return handle_error_response(user_message, 500)
