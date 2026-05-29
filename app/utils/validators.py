import re
from app.utils.errors import ValidationError

# Regex Patterns
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
# Standard international format or 10-digit format (allows leading + and digits)
MOBILE_REGEX = re.compile(r"^\+?[0-9]{10,15}$")

def validate_name(name):
    """Validate customer name constraint."""
    if not name or not isinstance(name, str):
        raise ValidationError("Name is required and must be a valid text string.")
    
    cleaned = name.strip()
    if len(cleaned) < 2 or len(cleaned) > 100:
        raise ValidationError("Name must be between 2 and 100 characters in length.")
    return cleaned

def validate_email(email):
    """Validate customer email format constraint."""
    if not email or not isinstance(email, str):
        raise ValidationError("Email is required and must be a valid text string.")
    
    cleaned = email.strip().lower()
    if not EMAIL_REGEX.match(cleaned):
        raise ValidationError("Invalid email address format. Example: user@example.com")
    return cleaned

def validate_mobile(mobile):
    """Validate customer mobile number format constraint."""
    if not mobile or not isinstance(mobile, str):
        raise ValidationError("Mobile number is required and must be a valid text string.")
    
    cleaned = mobile.strip()
    if not MOBILE_REGEX.match(cleaned):
        raise ValidationError("Invalid mobile number format. Must contain between 10 to 15 digits (e.g., +1234567890).")
    return cleaned

def validate_password(password):
    """Validate customer password strength constraint."""
    if not password or not isinstance(password, str):
        raise ValidationError("Password is required and must be a valid text string.")
    
    if len(password) < 8:
        raise ValidationError("Password must be at least 8 characters in length.")
    
    # Check for complexity (at least one number, one upper, one lower, one special character)
    if not any(char.isdigit() for char in password):
        raise ValidationError("Password must contain at least one numeric digit.")
    if not any(char.isupper() for char in password):
        raise ValidationError("Password must contain at least one uppercase letter.")
    if not any(char.islower() for char in password):
        raise ValidationError("Password must contain at least one lowercase letter.")
    if not any(not char.isalnum() and not char.isspace() for char in password):
        raise ValidationError("Password must contain at least one special character (e.g., !, @, #, $, etc.).")
    
    return password

def validate_address(address):
    """Validate customer address constraint."""
    if not address or not isinstance(address, str):
        raise ValidationError("Address is required and must be a valid text string.")
    
    cleaned = address.strip()
    if len(cleaned) < 5 or len(cleaned) > 500:
        raise ValidationError("Address must be between 5 and 500 characters in length.")
    return cleaned

def validate_plan_type(plan_type):
    """Validate ticket plan type constraint."""
    valid_plans = {'Standard', 'Premium', 'Enterprise'}
    if not plan_type or plan_type not in valid_plans:
        raise ValidationError(f"Invalid plan type. Must be one of: {', '.join(valid_plans)}")
    return plan_type

def validate_priority(priority):
    """Validate ticket priority levels constraint."""
    valid_priorities = {'Low', 'Medium', 'High', 'Critical'}
    if not priority or priority not in valid_priorities:
        raise ValidationError(f"Invalid ticket priority. Must be one of: {', '.join(valid_priorities)}")
    return priority

def validate_ticket_status(status):
    """Validate ticket status levels constraint."""
    valid_statuses = {'Open', 'In Progress', 'Resolved', 'Closed'}
    if not status or status not in valid_statuses:
        raise ValidationError(f"Invalid ticket status. Must be one of: {', '.join(valid_statuses)}")
    return status

def validate_category(category):
    """Validate ticket support category choice."""
    valid_categories = {
        'Network Issues',
        'Recharge Problems',
        'Billing Support',
        'Technical Support',
        'SIM Activation',
        'Broadband Issues',
        'Service Upgrade'
    }
    if not category or category not in valid_categories:
        raise ValidationError(f"Invalid support category. Must be one of: {', '.join(valid_categories)}")
    return category

def validate_service_name(service_name):
    """Validate telecom service choice."""
    valid_services = {
        'Prepaid Recharge',
        'Postpaid Plan',
        'Broadband Plan',
        'OTT Bundle',
        'International Roaming'
    }
    if not service_name or service_name not in valid_services:
        raise ValidationError(f"Invalid telecom service choice. Must be one of: {', '.join(valid_services)}")
    return service_name

def validate_customer_registration(data):
    """Validate complete customer registration payload."""
    if not data or not isinstance(data, dict):
        raise ValidationError("Invalid payload structure. Data must be a dictionary.")

    validated = {
        "name": validate_name(data.get("name")),
        "email": validate_email(data.get("email")),
        "mobile": validate_mobile(data.get("mobile")),
        "password": validate_password(data.get("password")),
        "address": validate_address(data.get("address"))
    }
    return validated

def validate_ticket_payload(data):
    """Validate complete ticket creation payload."""
    if not data or not isinstance(data, dict):
        raise ValidationError("Invalid payload structure. Data must be a dictionary.")

    customer_id = data.get("customer_id")
    if not customer_id:
        raise ValidationError("Customer ID is required to associate and raise a support ticket.")
    try:
        validated_customer_id = int(customer_id)
    except (ValueError, TypeError):
        raise ValidationError("Customer ID must be a numeric integer value.")

    description = data.get("description")
    if not description or not isinstance(description, str):
        raise ValidationError("Ticket description is required.")
    
    cleaned_desc = description.strip()
    if len(cleaned_desc) < 10 or len(cleaned_desc) > 2000:
        raise ValidationError("Ticket description must be between 10 and 2000 characters in length.")

    validated = {
        "customer_id": validated_customer_id,
        "description": cleaned_desc,
        "plan_type": validate_plan_type(data.get("plan_type")),
        "priority": validate_priority(data.get("priority")),
        "status": validate_ticket_status(data.get("status", "Open")),
        "category": validate_category(data.get("category"))
    }
    return validated
