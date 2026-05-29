from functools import wraps
from flask import session, redirect, url_for, flash, request, jsonify
from app.utils.logger import logger

def login_required(f):
    """Ensure that either a customer or an agent is logged in."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'customer_id' not in session and 'agent_email' not in session:
            logger.warning(f"Access blocked to protected route (not logged in): {request.path}")
            if request.path.startswith('/api'):
                return jsonify({"success": False, "error": "Authentication required."}), 401
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for('main.login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(role):
    """Enforce specific role credentials ('customer' or 'agent').
    
    Prevents role cross-talk and unauthorized escalation.
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if role == 'customer':
                if 'customer_id' not in session:
                    logger.warning(f"Role unauthorized: Expected customer role for path: {request.path}")
                    if request.path.startswith('/api'):
                        return jsonify({"success": False, "error": "Customer role required."}), 403
                    flash("This page is reserved for customers.", "danger")
                    return redirect(url_for('main.login'))
            elif role == 'agent':
                if 'agent_email' not in session:
                    logger.warning(f"Role unauthorized: Expected agent/admin role for path: {request.path}")
                    if request.path.startswith('/api'):
                        return jsonify({"success": False, "error": "Agent/Admin role required."}), 403
                    flash("This page is reserved for agents and administrators.", "danger")
                    return redirect(url_for('main.agent_login'))
            else:
                logger.error(f"Unknown authorization role check requested: {role}")
                if request.path.startswith('/api'):
                    return jsonify({"success": False, "error": "Invalid role configuration."}), 500
                flash("An authorization error occurred.", "danger")
                return redirect(url_for('main.index'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator
