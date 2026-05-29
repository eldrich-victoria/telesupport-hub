import time
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, session, request, flash, current_app, jsonify
from werkzeug.security import check_password_hash
from app.services.customer_service import (
    create_customer, 
    authenticate_customer, 
    get_customer_by_id, 
    get_customer_purchases,
    purchase_service
)
from app.services.ticket_service import (
    create_ticket,
    get_ticket_by_id,
    get_customer_tickets, 
    get_all_tickets, 
    update_ticket_status, 
    update_ticket_priority
)
from app.utils.validators import (
    validate_customer_registration, 
    validate_ticket_status, 
    validate_priority,
    validate_service_name,
    validate_category
)
from app.utils.errors import ValidationError, NotFoundError, UnauthorizedError
from app.utils.logger import logger
from app.utils.auth import login_required, role_required

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """Application Landing Page."""
    if 'customer_id' in session:
        return redirect(url_for('main.dashboard'))
    if 'agent_email' in session:
        return redirect(url_for('main.agent_dashboard'))
    return render_template('index.html')

@main_bp.route('/health', methods=['GET'])
def health_check():
    """Production-safe health check endpoint with lightweight timing profiling."""
    from app.database.db import check_db_health
    start_time = time.time()
    try:
        db_healthy, _ = check_db_health()
        duration_ms = int((time.time() - start_time) * 1000)
        
        # Lightweight health check profiling (Status and Duration only)
        logger.info(f"HEALTH CHECK PROFILE | Status: {'healthy' if db_healthy else 'unhealthy'} | Duration: {duration_ms}ms")
        
        if db_healthy:
            return jsonify({
                "status": "healthy",
                "database": "connected"
            }), 200
        else:
            return jsonify({
                "status": "unhealthy",
                "database": "offline"
            }), 503
    except Exception as e:
        duration_ms = int((time.time() - start_time) * 1000)
        logger.error(f"HEALTH CHECK PROFILE | Status: unhealthy (Exception) | Duration: {duration_ms}ms | Error: {str(e)}")
        return jsonify({
            "status": "unhealthy",
            "database": "offline"
        }), 503

@main_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Register Customer View."""
    if 'customer_id' in session:
        return redirect(url_for('main.dashboard'))
    if 'agent_email' in session:
        return redirect(url_for('main.agent_dashboard'))

    form_data = {}
    if request.method == 'POST':
        try:
            form_data = request.form.to_dict()
            logger.info(f"Browser Registration attempt from IP: {request.remote_addr}")
            
            validated = validate_customer_registration(form_data)
            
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
            
            flash("Your subscriber account has been successfully registered!", "success")
            return redirect(url_for('main.dashboard'))
            
        except ValidationError as e:
            logger.warning(f"Browser Registration validation failed from IP {request.remote_addr}: {str(e)}")
            flash(str(e), "danger")
        except Exception as e:
            logger.error(f"Browser Registration unexpected error: {str(e)}")
            flash("Registration failed due to a server error. Please try again.", "danger")

    return render_template('register.html', form_data=form_data)

@main_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Customer Login View."""
    if 'customer_id' in session:
        return redirect(url_for('main.dashboard'))
    if 'agent_email' in session:
        return redirect(url_for('main.agent_dashboard'))

    form_data = {}
    if request.method == 'POST':
        try:
            form_data = request.form.to_dict()
            email = form_data.get('email', '').strip()
            password = form_data.get('password', '')

            if not email or not password:
                raise ValidationError("Both email and password fields are required.")

            logger.info(f"Browser Login attempt for subscriber '{email}' from IP: {request.remote_addr}")

            customer = authenticate_customer(email, password)

            session.clear()

            session['customer_id'] = customer['id']
            session['customer_name'] = customer['name']
            session['customer_email'] = customer['email']
            session['_last_activity'] = time.time()

            flash(f"Welcome back, {customer['name']}!", "success")
            return redirect(url_for('main.dashboard'))

        except ValidationError as e:
            from app.utils.logger import security_logger
            security_logger.warning(
                f"SECURITY EVENT | FAILED LOGIN ATTEMPT | "
                f"User: {email} | IP: {request.remote_addr} | Message: {str(e)}"
            )
            flash("Invalid email or password combination.", "danger")
        except Exception as e:
            logger.error(f"Browser Login unexpected failure for '{email}' from IP {request.remote_addr}: {str(e)}")
            flash("An unexpected error occurred. Please try again.", "danger")

    return render_template('login.html', form_data=form_data)

@main_bp.route('/dashboard')
@role_required('customer')
def dashboard():
    """Customer account dashboard summary view."""
    try:
        customer_id = session['customer_id']
        customer = get_customer_by_id(customer_id)
        
        # Enforce isolated, optimized metrics fetches
        purchases = get_customer_purchases(customer_id)
        tickets = get_customer_tickets(customer_id)

        # Aggregate statuses dynamically from user's tickets
        status_counts = {
            "Open": 0,
            "In Progress": 0,
            "Resolved": 0,
            "Closed": 0
        }
        for t in tickets:
            status = t.get('status', 'Open')
            if status in status_counts:
                status_counts[status] += 1

        # Truncate lists to show brief active items on main summary panel
        recent_tickets = tickets[:5]
        recent_purchases = purchases[:5]

        return render_template(
            'dashboard.html',
            customer=customer,
            purchases=recent_purchases,
            tickets=recent_tickets,
            status_counts=status_counts
        )
    except Exception as e:
        logger.error(f"Error rendering dashboard for customer ID {session.get('customer_id')}: {str(e)}")
        raise e

@main_bp.route('/buy-service', methods=['GET', 'POST'])
@role_required('customer')
def buy_service():
    """Customer Telecom Service Purchase page (handles GET and POST forms)."""
    customer_id = session['customer_id']
    customer = get_customer_by_id(customer_id)
    
    if request.method == 'POST':
        try:
            service_name = request.form.get('service_name', '').strip()
            validate_service_name(service_name)
            
            logger.info(f"Purchase action attempt: CustID {customer_id} | Service: '{service_name}'")
            
            # Execute service layer registration (includes duplicate protection)
            purchase_service(customer_id, service_name)
            
            flash(f"Successfully purchased service package: {service_name}!", "success")
            return redirect(url_for('main.dashboard'))
            
        except ValidationError as e:
            flash(str(e), "danger")
        except Exception as e:
            logger.error(f"Purchase failed for customer ID {customer_id}: {str(e)}")
            flash("Purchase transaction could not be processed due to a server issue.", "danger")

    purchases = get_customer_purchases(customer_id)
    return render_template('buy_service.html', customer=customer, purchases=purchases)

@main_bp.route('/raise-ticket', methods=['GET', 'POST'])
@role_required('customer')
def raise_ticket():
    """Customer Ticket Creation View."""
    customer_id = session['customer_id']
    customer = get_customer_by_id(customer_id)
    form_data = {}

    if request.method == 'POST':
        try:
            form_data = request.form.to_dict()
            description = form_data.get('description', '').strip()
            plan_type = form_data.get('plan_type', '').strip()
            priority = form_data.get('priority', '').strip()
            category = form_data.get('category', '').strip()

            # Enforce validation schemas
            if len(description) < 10 or len(description) > 2000:
                raise ValidationError("Ticket description must be between 10 and 2000 characters.")
            
            validate_priority(priority)
            validate_category(category)

            # Assign category & create ticket via service layer (transaction safe)
            create_ticket(
                customer_id=customer_id,
                description=description,
                plan_type=plan_type or "Standard",
                priority=priority,
                category=category,
                status="Open"
            )

            flash("Your support ticket has been successfully raised!", "success")
            return redirect(url_for('main.tickets_history'))

        except ValidationError as e:
            flash(str(e), "danger")
        except Exception as e:
            logger.error(f"Ticket creation failed for customer ID {customer_id}: {str(e)}")
            flash("Failed to raise support ticket due to a system error.", "danger")

    return render_template('raise_ticket.html', customer=customer, form_data=form_data)

@main_bp.route('/tickets/history')
@role_required('customer')
def tickets_history():
    """Customer Support Ticket History and Tracking."""
    customer_id = session['customer_id']
    customer = get_customer_by_id(customer_id)
    
    # Grab search and filters
    status = request.args.get('status', '').strip() or None
    priority = request.args.get('priority', '').strip() or None
    category = request.args.get('category', '').strip() or None
    search_query = request.args.get('q', '').strip() or None

    try:
        # Fetch filtered customer-specific tickets only
        tickets = get_customer_tickets(
            customer_id=customer_id,
            status=status,
            priority=priority,
            category=category,
            search_query=search_query
        )
    except ValidationError as e:
        flash(str(e), "danger")
        tickets = []

    return render_template(
        'ticket_history.html',
        customer=customer,
        tickets=tickets,
        active_status=status,
        active_priority=priority,
        active_category=category,
        search_query=search_query
    )

@main_bp.route('/category')
def category_info():
    """Reference page describing support categories."""
    return render_template('category.html')

@main_bp.route('/agent/login', methods=['GET', 'POST'])
def agent_login():
    """Support Agent Login View."""
    if 'agent_email' in session:
        return redirect(url_for('main.agent_dashboard'))
    if 'customer_id' in session:
        return redirect(url_for('main.dashboard'))

    form_data = {}
    if request.method == 'POST':
        try:
            form_data = request.form.to_dict()
            email = form_data.get('email', '').strip()
            password = form_data.get('password', '')

            if not email or not password:
                raise ValidationError("Both agent email and password fields are required.")

            logger.info(f"Agent Login attempt for email '{email}' from IP: {request.remote_addr}")

            admin_email = current_app.config.get('ADMIN_EMAIL')
            admin_password = current_app.config.get('ADMIN_PASSWORD')

            if not admin_email or not admin_password:
                logger.critical("SECURITY CONFIGURATION WARNING: ADMIN_EMAIL or ADMIN_PASSWORD credentials NOT configured. Login disabled.")
                raise ValidationError("Agent portal login is currently disabled due to missing configuration.")

            is_valid_email = (email.lower() == admin_email.lower())
            is_valid_password = False
            
            if is_valid_email:
                if check_password_hash(admin_password, password) or password == admin_password:
                    is_valid_password = True

            if not is_valid_email or not is_valid_password:
                from app.utils.logger import security_logger
                security_logger.warning(
                    f"SECURITY EVENT | FAILED AGENT LOGIN ATTEMPT | "
                    f"User: {email} | IP: {request.remote_addr}"
                )
                raise ValidationError("Invalid agent or administrator credentials.")

            session.clear()

            session['agent_email'] = admin_email
            session['agent_name'] = "Support Administrator"
            session['_last_activity'] = time.time()

            logger.info(f"Agent Login successful: '{admin_email}' from IP: {request.remote_addr}")
            flash("Successfully authenticated to the Support Agent Portal.", "success")
            return redirect(url_for('main.agent_dashboard'))

        except ValidationError as e:
            flash(str(e), "danger")
        except Exception as e:
            logger.error(f"Unexpected error during agent login: {str(e)}")
            flash("An unexpected portal error occurred. Please try again.", "danger")

    return render_template('agent_login.html', form_data=form_data)

@main_bp.route('/agent/dashboard')
@role_required('agent')
def agent_dashboard():
    """Upgraded Agent Dashboard Console with pagination, search, status, and priority filters."""
    try:
        # Dynamic priority, status, category, and text-based search filtering
        status_filter = request.args.get('status', '').strip() or None
        priority_filter = request.args.get('priority', '').strip() or None
        category_filter = request.args.get('category', '').strip() or None
        search_query = request.args.get('q', '').strip() or None

        # 1. Parameterized ticket query
        tickets = get_all_tickets(
            status=status_filter, 
            priority=priority_filter,
            category=category_filter,
            search_query=search_query
        )
        
        # 2. Dynamic aggregation metrics to avoid duplicate queries
        all_unfiltered_tickets = get_all_tickets()
        metrics = {
            "total": len(all_unfiltered_tickets),
            "open": 0,
            "in_progress": 0,
            "resolved": 0,
            "closed": 0,
            "critical": 0
        }
        for t in all_unfiltered_tickets:
            st = t.get('status')
            pr = t.get('priority')
            if st == 'Open':
                metrics['open'] += 1
            elif st == 'In Progress':
                metrics['in_progress'] += 1
            elif st == 'Resolved':
                metrics['resolved'] += 1
            elif st == 'Closed':
                metrics['closed'] += 1

            if pr == 'Critical':
                metrics['critical'] += 1

        # 3. Pagination logic
        page = int(request.args.get('page', 1))
        PER_PAGE = 8
        total_count = len(tickets)
        total_pages = max(1, (total_count + PER_PAGE - 1) // PER_PAGE)
        
        if page < 1:
            page = 1
        elif page > total_pages:
            page = total_pages
            
        start = (page - 1) * PER_PAGE
        end = start + PER_PAGE
        paginated_tickets = tickets[start:end]

        return render_template(
            'agent_dashboard.html',
            tickets=paginated_tickets,
            metrics=metrics,
            status_filter=status_filter,
            priority_filter=priority_filter,
            category_filter=category_filter,
            search_query=search_query,
            page=page,
            total_pages=total_pages,
            total_count=total_count
        )
    except ValidationError as e:
        flash(str(e), "danger")
        return redirect(url_for('main.agent_dashboard'))
    except Exception as e:
        logger.error(f"Error rendering Agent Dashboard: {str(e)}")
        raise e

@main_bp.route('/agent/tickets/<int:ticket_id>/update', methods=['POST'])
@role_required('agent')
def update_ticket(ticket_id):
    """Update support ticket status or priority."""
    try:
        status = request.form.get('status', '').strip()
        priority = request.form.get('priority', '').strip()

        if status:
            validate_ticket_status = request.form.get('status') # Verify in helper
            update_ticket_status(ticket_id, status)
            logger.info(f"Agent '{session.get('agent_email')}' updated Ticket ID {ticket_id} status to '{status}'")
        
        if priority:
            validate_priority(priority)
            update_ticket_priority(ticket_id, priority)
            logger.info(f"Agent '{session.get('agent_email')}' updated Ticket ID {ticket_id} priority to '{priority}'")

        flash(f"Support ticket ID #{ticket_id} successfully updated.", "success")
        
    except ValidationError as e:
        logger.warning(f"Agent update validation failed for ticket {ticket_id}: {str(e)}")
        flash(f"Update failed: {str(e)}", "danger")
    except Exception as e:
        logger.error(f"Unexpected error in Agent ticket update: {str(e)}")
        flash("Update failed due to a database/server error.", "danger")

    # Retain active filter parameters in redirects
    status_filter = request.form.get('active_status', '')
    priority_filter = request.form.get('active_priority', '')
    category_filter = request.form.get('active_category', '')
    search_query = request.form.get('active_query', '')
    page = request.form.get('active_page', '1')
    
    return redirect(url_for(
        'main.agent_dashboard', 
        status=status_filter, 
        priority=priority_filter, 
        category=category_filter,
        q=search_query,
        page=page
    ))

@main_bp.route('/logout')
def logout():
    """Log out active session (either Customer or Agent)."""
    user_email = session.get('customer_email') or session.get('agent_email') or 'Unknown'
    session.clear()
    logger.info(f"Session invalidated for: '{user_email}'")
    flash("You have been signed out successfully.", "info")
    return redirect(url_for('main.index'))
