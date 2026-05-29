from werkzeug.security import generate_password_hash, check_password_hash
from app.database.db import execute_query, TransactionContext
from app.utils.errors import ValidationError, NotFoundError
from app.utils.logger import logger

def create_customer(name, email, mobile, password, address):
    """Register a new customer account in the database.
    
    Args:
        name (str): Customer's name.
        email (str): Cleaned unique email.
        mobile (str): Cleaned mobile number.
        password (str): Plain-text password (will be hashed).
        address (str): Billing/support address.
        
    Returns:
        int: The newly generated customer primary key ID.
        
    Raises:
        ValidationError: If email is already registered.
    """
    # 1. Double check email uniqueness inside database
    existing_user = execute_query(
        "SELECT id FROM customers WHERE email = %s", 
        (email,), 
        fetch='one'
    )
    if existing_user:
        logger.warning(f"Registration rejected: Email '{email}' already exists.")
        raise ValidationError("An account is already registered with this email address.")

    # 2. Securely hash the password using Werkzeug
    hashed_password = generate_password_hash(password)

    # 3. Insert customer inside transaction block
    insert_query = """
        INSERT INTO customers (name, email, mobile, password, address)
        VALUES (%s, %s, %s, %s, %s)
    """
    customer_id = execute_query(
        insert_query,
        (name, email, mobile, hashed_password, address)
    )
    
    logger.info(f"Customer successfully registered with ID: {customer_id}")
    return customer_id

def authenticate_customer(email, password):
    """Authenticate customer credentials.
    
    Args:
        email (str): Account email.
        password (str): Plain password.
        
    Returns:
        dict: Customer details (id, name, email) if valid.
        
    Raises:
        ValidationError: If authentication fails.
    """
    query = "SELECT id, name, email, password FROM customers WHERE email = %s"
    customer = execute_query(query, (email,), fetch='one')
    
    if not customer:
        logger.warning(f"Authentication failed: Email '{email}' not found.")
        raise ValidationError("Invalid email or password combination.")

    # Verify password hash
    if not check_password_hash(customer['password'], password):
        logger.warning(f"Authentication failed: Incorrect password for '{email}'.")
        raise ValidationError("Invalid email or password combination.")

    logger.info(f"Customer authenticated successfully: ID {customer['id']} ({customer['email']})")
    
    return {
        "id": customer['id'],
        "name": customer['name'],
        "email": customer['email']
    }

def get_customer_by_id(customer_id):
    """Retrieve customer demographic details by primary key."""
    query = "SELECT id, name, email, mobile, address FROM customers WHERE id = %s"
    customer = execute_query(query, (customer_id,), fetch='one')
    if not customer:
        raise NotFoundError(f"Customer account with ID {customer_id} not found.")
    return customer

def purchase_service(customer_id, service_name):
    """Log a service plan purchase transaction for a customer with duplicate prevention."""
    # Ensure customer exists first
    get_customer_by_id(customer_id)

    # 1. Customer-specific duplicate check: same customer, same service within 1 minute
    recent_query = """
        SELECT id FROM purchases 
        WHERE customer_id = %s AND service_name = %s 
          AND purchase_date >= NOW() - INTERVAL 1 MINUTE
    """
    recent = execute_query(recent_query, (customer_id, service_name), fetch='one')
    if recent:
        logger.warning(
            f"Duplicate purchase attempt blocked. "
            f"Customer ID: {customer_id} | Service: '{service_name}'"
        )
        raise ValidationError(
            f"A purchase for '{service_name}' was already processed in the last 60 seconds. "
            f"To prevent accidental duplicate charges, please wait a moment."
        )

    # 2. Log purchase action and execute SQL insert
    logger.info(f"Processing purchase: Customer ID {customer_id} | Service: '{service_name}'")
    insert_query = """
        INSERT INTO purchases (customer_id, service_name)
        VALUES (%s, %s)
    """
    purchase_id = execute_query(insert_query, (customer_id, service_name))
    logger.info(f"Purchase processed successfully. Customer ID {customer_id} | Service: '{service_name}' | Record: {purchase_id}")
    return purchase_id

def get_customer_purchases(customer_id):
    """Retrieve a chronological list of purchases for a customer."""
    # Ensure customer exists
    get_customer_by_id(customer_id)

    query = """
        SELECT id, service_name, purchase_date 
        FROM purchases 
        WHERE customer_id = %s 
        ORDER BY purchase_date DESC
    """
    return execute_query(query, (customer_id,), fetch='all')
