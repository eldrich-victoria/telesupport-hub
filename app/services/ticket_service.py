from app.database.db import execute_query
from app.utils.errors import NotFoundError, ValidationError
from app.utils.logger import logger
from app.services.customer_service import get_customer_by_id

def create_ticket(customer_id, description, plan_type, priority, category, status='Open'):
    """Create a new support ticket in the database.
    
    Args:
        customer_id (int): Associated customer primary key.
        description (str): Description of the telecom issue.
        plan_type (str): Service tier (Standard, Premium, Enterprise).
        priority (str): Severity level (Low, Medium, High, Critical).
        category (str): Ticket category choice.
        status (str): Initial ticket status (defaults to 'Open').
        
    Returns:
        int: The newly generated ticket ID.
    """
    # Enforce customer existence
    get_customer_by_id(customer_id)

    logger.info(f"Processing Ticket Creation: Customer ID {customer_id} | Category: '{category}' | Priority: '{priority}'")

    insert_query = """
        INSERT INTO tickets (customer_id, description, plan_type, priority, category, status)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
    ticket_id = execute_query(
        insert_query,
        (customer_id, description, plan_type, priority, category, status)
    )
    
    logger.info(f"Support ticket registered successfully with ID: {ticket_id} for Customer ID: {customer_id}")
    return ticket_id

def get_ticket_by_id(ticket_id):
    """Retrieve detailed information of a support ticket by primary key."""
    query = """
        SELECT t.id, t.customer_id, t.description, t.plan_type, t.priority, t.category, t.status, t.date_raised, c.name as customer_name
        FROM tickets t
        JOIN customers c ON t.customer_id = c.id
        WHERE t.id = %s
    """
    ticket = execute_query(query, (ticket_id,), fetch='one')
    if not ticket:
        raise NotFoundError(f"Support ticket with ID {ticket_id} not found.")
    return ticket

def get_customer_tickets(customer_id, status=None, priority=None, category=None, search_query=None):
    """Retrieve all tickets raised by a specific customer with optional search and filters.
    
    Ensures that customer ID bounds are strictly enforced.
    """
    # Validate customer existence
    get_customer_by_id(customer_id)

    query = """
        SELECT id, description, plan_type, priority, category, status, date_raised
        FROM tickets
        WHERE customer_id = %s
    """
    params = [customer_id]

    if status:
        query += " AND status = %s"
        params.append(status)
    if priority:
        query += " AND priority = %s"
        params.append(priority)
    if category:
        query += " AND category = %s"
        params.append(category)
    if search_query:
        search_query = search_query.strip()
        if len(search_query) > 100:
            logger.warning(f"Invalid Search Attempt: Search length too long ({len(search_query)})")
            raise ValidationError("Search query must be 100 characters or less.")
        query += " AND (description LIKE %s OR category LIKE %s)"
        like_param = f"%{search_query}%"
        params.extend([like_param, like_param])

    query += " ORDER BY date_raised DESC"
    return execute_query(query, tuple(params), fetch='all')

def get_all_tickets(status=None, priority=None, category=None, search_query=None):
    """Retrieve all tickets in the system, with optional filters and parameterized text search.
    
    Args:
        status (str, optional): Filter by Open, In Progress, Resolved, or Closed.
        priority (str, optional): Filter by Low, Medium, High, or Critical.
        category (str, optional): Filter by support category name.
        search_query (str, optional): Safe parameterized search string.
    """
    query = """
        SELECT t.id, t.customer_id, t.description, t.plan_type, t.priority, t.category, t.status, t.date_raised, c.name as customer_name
        FROM tickets t
        JOIN customers c ON t.customer_id = c.id
    """
    params = []
    conditions = []

    if status:
        conditions.append("t.status = %s")
        params.append(status)
    if priority:
        conditions.append("t.priority = %s")
        params.append(priority)
    if category:
        conditions.append("t.category = %s")
        params.append(category)
    if search_query:
        search_query = search_query.strip()
        if len(search_query) > 100:
            logger.warning(f"Invalid Search Attempt: Search length too long ({len(search_query)})")
            raise ValidationError("Search query must be 100 characters or less.")
        conditions.append("(t.description LIKE %s OR c.name LIKE %s OR t.category LIKE %s)")
        like_param = f"%{search_query}%"
        params.extend([like_param, like_param, like_param])

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY t.date_raised DESC"
    return execute_query(query, tuple(params), fetch='all')

def update_ticket_status(ticket_id, status):
    """Update progress status of a customer support ticket with transition validations."""
    ticket = get_ticket_by_id(ticket_id)
    current_status = ticket['status']

    # 1. Enforce status transition validations
    if current_status == status:
        return True

    # Validate transition path (e.g. a closed ticket cannot jump directly back to Resolved)
    if current_status == 'Closed' and status == 'Resolved':
        logger.warning(f"Failed update transition: Invalid jump from 'Closed' to 'Resolved' for ticket ID {ticket_id}")
        raise ValidationError("Cannot transition a closed ticket directly to Resolved. Please reopen the ticket to In Progress first.")

    # 2. Execute transaction-safe SQL update
    update_query = "UPDATE tickets SET status = %s WHERE id = %s"
    rowcount = execute_query(update_query, (status, ticket_id))
    logger.info(f"Ticket ID {ticket_id} status updated from '{current_status}' to '{status}' (Affected rows: {rowcount})")
    return True

def update_ticket_priority(ticket_id, priority):
    """Update priority level of a customer support ticket."""
    # Ensure ticket exists
    get_ticket_by_id(ticket_id)

    # 1. Log priority escalations
    if priority == 'Critical':
        logger.warning(f"CRITICAL ESCALATION: Ticket ID {ticket_id} has been escalated to Critical status!")

    # 2. Execute transaction-safe SQL update
    update_query = "UPDATE tickets SET priority = %s WHERE id = %s"
    rowcount = execute_query(update_query, (priority, ticket_id))
    logger.info(f"Ticket ID {ticket_id} priority updated to '{priority}' (Affected rows: {rowcount})")
    return True
