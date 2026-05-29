import time
from flask import Blueprint, request, jsonify, session
from app.utils.validators import (
    validate_customer_registration, 
    validate_ticket_payload, 
    validate_plan_type,
    validate_service_name,
    validate_category
)
from app.services.customer_service import (
    create_customer, 
    authenticate_customer, 
    purchase_service,
    get_customer_purchases
)
from app.services.ticket_service import (
    create_ticket,
    get_customer_tickets,
    get_all_tickets
)
from app.database.db import check_db_health
from app.utils.errors import ValidationError, UnauthorizedError
from app.utils.logger import logger
from app.utils.auth import login_required, role_required

api_bp = Blueprint('api', __name__)

@api_bp.route('/db-ping', methods=['GET'])
def db_ping():
    """Endpoint for RDS Health-Checks and system monitoring."""
    db_healthy, db_message = check_db_health()
    status_code = 200 if db_healthy else 503
    return jsonify({
        "success": db_healthy,
        "message": db_message
    }), status_code

@api_bp.route('/register', methods=['POST'])
def handle_register():
    """REST API endpoint for customer registration."""
    data = request.get_json() or request.form.to_dict()
    logger.info(f"API Registration attempt from IP: {request.remote_addr}")
    
    validated = validate_customer_registration(data)

    customer_id = create_customer(
        name=validated['name'],
        email=validated['email'],
        mobile=validated['mobile'],
        password=validated['password'],
        address=validated['address']
    )

    session.clear()
    
    session['customer_id'] = customer_id
    session['customer_name'] = validated['name']
    session['customer_email'] = validated['email']
    session['_last_activity'] = time.time()

    logger.info(f"API Register: Customer '{validated['email']}' registered successfully from IP: {request.remote_addr}")
    return jsonify({
        "success": True,
        "message": "Account created successfully.",
        "data": {
            "customer_id": customer_id
        }
    }), 201

@api_bp.route('/login', methods=['POST'])
def handle_login():
    """REST API endpoint for customer credentials authentication."""
    data = request.get_json() or request.form.to_dict()
    
    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        from app.utils.logger import security_logger
        security_logger.warning(f"SECURITY EVENT | FAILED API LOGIN ATTEMPT | Missing credentials from IP: {request.remote_addr}")
        raise ValidationError("Both email and password fields are required.")

    logger.info(f"Login attempt for subscriber '{email}' from IP: {request.remote_addr}")

    try:
        customer = authenticate_customer(email, password)
    except ValidationError as e:
        from app.utils.logger import security_logger
        security_logger.warning(f"SECURITY EVENT | FAILED API LOGIN ATTEMPT | User: {email} | IP: {request.remote_addr} | Message: {str(e)}")
        raise e

    session.clear()

    session['customer_id'] = customer['id']
    session['customer_name'] = customer['name']
    session['customer_email'] = customer['email']
    session['_last_activity'] = time.time()

    logger.info(f"API Login: Customer ID {customer['id']} logged in successfully from IP: {request.remote_addr}")
    return jsonify({
        "success": True,
        "message": "Login successful",
        "data": {
            "customer": customer
        }
    }), 200

@api_bp.route('/purchase', methods=['POST'])
@api_bp.route('/services/purchase', methods=['POST'])
@role_required('customer')
def handle_purchase():
    """REST API endpoint to purchase a telecom support/service plan with duplicate protection."""
    data = request.get_json() or request.form.to_dict()
    service_name = data.get('service_name')
    
    validate_service_name(service_name)
    customer_id = session['customer_id']

    # Log purchase attempt
    logger.info(f"API Purchase attempt: CustID {customer_id} | Service: '{service_name}'")

    # Record purchase transaction (inside service layer, rolls back on duplicate/failure)
    purchase_id = purchase_service(customer_id, service_name)
    
    return jsonify({
        "success": True,
        "message": f"Successfully purchased service package: {service_name}",
        "data": {
            "purchase_id": purchase_id,
            "service_name": service_name
        }
    }), 201

@api_bp.route('/tickets', methods=['POST'])
@api_bp.route('/tickets/create', methods=['POST'])
@role_required('customer')
def handle_create_ticket():
    """REST API endpoint to raise a support ticket (undergoes CSRF check natively)."""
    data = request.get_json() or request.form.to_dict()
    customer_id = session['customer_id']
    
    payload = {
        "customer_id": customer_id,
        "description": data.get('description'),
        "plan_type": data.get('plan_type', 'Standard'),
        "priority": data.get('priority'),
        "category": data.get('category'),
        "status": 'Open'
    }

    validated = validate_ticket_payload(payload)

    # Save to database inside service layer
    ticket_id = create_ticket(
        customer_id=validated['customer_id'],
        description=validated['description'],
        plan_type=validated['plan_type'],
        priority=validated['priority'],
        category=validated['category'],
        status=validated['status']
    )

    logger.info(f"API Ticket: CustID {customer_id} raised support ticket ID #{ticket_id}.")
    return jsonify({
        "success": True,
        "message": "Ticket created successfully",
        "data": {
            "ticket_id": ticket_id
        }
    }), 201

@api_bp.route('/logout', methods=['POST'])
def handle_api_logout():
    """REST API endpoint to log out the active session."""
    user_email = session.get('customer_email') or session.get('agent_email') or 'Unknown'
    session.clear()
    logger.info(f"API Logout: User '{user_email}' logged out successfully.")
    return jsonify({
        "success": True,
        "message": "Signed out successfully."
    }), 200

@api_bp.route('/session-validate', methods=['GET'])
def handle_session_validate():
    """Validate if the current session is active and authenticated."""
    if 'customer_id' in session:
        return jsonify({
            "success": True,
            "message": "Session is active and authenticated.",
            "role": "customer",
            "user": {
                "id": session['customer_id'],
                "name": session['customer_name'],
                "email": session['customer_email']
            }
        }), 200
    elif 'agent_email' in session:
        return jsonify({
            "success": True,
            "message": "Session is active and authenticated.",
            "role": "agent",
            "user": {
                "email": session['agent_email'],
                "name": session['agent_name']
            }
        }), 200
    else:
        return jsonify({
            "success": False,
            "message": "No active session found."
        }), 401

@api_bp.route('/metrics', methods=['GET'])
@login_required
def handle_metrics():
    """API endpoint returning structured ticket metrics for active user."""
    # Enforces role protection and isolates customer vs agent view
    if 'agent_email' in session:
        # Agent: global metrics
        tickets = get_all_tickets()
        scope = "global"
    else:
        # Customer: client-specific metrics
        customer_id = session['customer_id']
        tickets = get_customer_tickets(customer_id)
        scope = f"customer_{customer_id}"

    metrics = {
        "Open": 0,
        "In Progress": 0,
        "Resolved": 0,
        "Closed": 0,
        "Critical": 0,
        "Total": len(tickets)
    }

    for t in tickets:
        status = t.get('status')
        priority = t.get('priority')
        if status in metrics:
            metrics[status] += 1
        if priority == 'Critical':
            metrics['Critical'] += 1

    return jsonify({
        "success": True,
        "message": f"Metrics retrieved successfully for scope: {scope}",
        "data": {
            "metrics": metrics,
            "scope": scope
        }
    }), 200

@api_bp.route('/tickets/filter', methods=['GET'])
@login_required
def handle_tickets_filter():
    """API endpoint to filter and search tickets with length bounds checking."""
    status = request.args.get('status', '').strip() or None
    priority = request.args.get('priority', '').strip() or None
    category = request.args.get('category', '').strip() or None
    search_query = request.args.get('q', '').strip() or None

    try:
        if 'agent_email' in session:
            # Enforce global agent ticket search
            tickets = get_all_tickets(
                status=status,
                priority=priority,
                category=category,
                search_query=search_query
            )
        else:
            # Enforce isolated customer ticket search
            customer_id = session['customer_id']
            tickets = get_customer_tickets(
                customer_id=customer_id,
                status=status,
                priority=priority,
                category=category,
                search_query=search_query
            )
    except ValidationError as e:
        raise e

    # Format datetime strings for clean JSON serialization
    serialized_tickets = []
    for t in tickets:
        ticket_data = {
            "id": t.get("id"),
            "customer_id": t.get("customer_id"),
            "customer_name": t.get("customer_name", session.get("customer_name")),
            "description": t.get("description"),
            "plan_type": t.get("plan_type"),
            "priority": t.get("priority"),
            "category": t.get("category"),
            "status": t.get("status"),
            "date_raised": t.get("date_raised").strftime('%Y-%m-%d %H:%M:%S') if t.get("date_raised") else None
        }
        serialized_tickets.append(ticket_data)

    return jsonify({
        "success": True,
        "message": f"Filtered tickets query successful. Matches: {len(serialized_tickets)}",
        "data": {
            "tickets": serialized_tickets
        }
    }), 200
