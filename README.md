# <center>TeleAssist</center>

**<center>Telecom Customer Support Platform</center>**

A production-grade telecom customer support platform built with Python, Flask, and MySQL. It provides secure dual-role web portals (Customer and Support Agent) backed by connection pooling, custom database transaction management, and a robust security middleware layer.

## Overview

TeleAssist streamlines telecom customer support operations by separating public-facing and administrative concerns. It features a self-service customer portal where users can register, purchase telecom service plans, and raise/track support tickets. Simultaneously, it provides an isolated, secure administrative agent console to track, filter, and resolve those tickets globally. 

Built specifically to emulate a production environment, the project intentionally avoids heavy ORMs (like SQLAlchemy). Instead, it emphasizes explicit database control, fail-hard startup configurations, continuous query profiling, and rigorous request-level security, making it highly suitable for scalable, real-world deployment.

## Key Features

* **Dual-Role Authorization:** Distinct, strictly partitioned routing and session storage for Customers and Support Agents.
* **Customer Self-Service:** Registration, plan purchasing with duplicate-protection, and ticket creation/tracking.
* **Global Agent Dashboard:** Dynamic, paginated ticket queue with multi-filter search capabilities (by status, priority, category) and real-time aggregation metrics.
* **REST API Layer:** Parallel API layer (`/api`) providing JSON endpoints for all core operations, decoupling the backend logic from the Jinja2 frontend.
* **Security Middleware:** Native CSRF token generation/validation, strict 15-minute server-side session timeouts, and role-based access control.
* **Fail-Hard Boot Sequence:** Application initialization explicitly halts if critical environment variables are missing, secret keys are insecure, or the database pool fails to connect.

## Architecture 

The application follows a monolithic, service-oriented architecture designed for maintainability and clear separation of concerns:

* **Routing Layer:** Implemented via Flask Blueprints (`main_bp` for HTML views, `api_bp` for REST endpoints).
* **Service Layer:** Business logic is entirely isolated (`app/services/customer_service.py`, `app/services/ticket_service.py`), preventing business rules from leaking into HTTP route handlers.
* **Database Layer:** Raw parameterized SQL execution is wrapped in a custom `TransactionContext` manager leveraging a persistent `mysql-connector-python` connection pool.
* **Infrastructure Topology:** Client requests hit an Nginx reverse proxy (handling static caching and security headers), which forwards application traffic to a Gunicorn WSGI server managed by Systemd.

## Tech Stack

* **Backend Framework:** Python 3.8+, Flask 3.0.3
* **Database Engine:** MySQL 8.0+
* **Database Driver:** `mysql-connector-python` 8.4.0
* **Security & Auth:** Werkzeug 3.0.3 (Password Hashing), Python `secrets`
* **Deployment Stack:** Gunicorn >=22.0.0, Nginx, Systemd, AWS EC2 / RDS (Target)
* **Frontend:** HTML5, Jinja2 Templates, Vanilla CSS, Bootstrap 5.3 (via CDN)

## External Resources & References

- [Flask](https://flask.palletsprojects.com/)
- [Python](https://www.python.org/)
- [MySQL](https://www.mysql.com/)
- [MySQL Connector/Python](https://dev.mysql.com/doc/connector-python/en/)
- [Gunicorn](https://gunicorn.org/)
- [Nginx](https://nginx.org/)
- [Bootstrap](https://getbootstrap.com/)
- [AWS EC2](https://aws.amazon.com/ec2/)
- [AWS RDS](https://aws.amazon.com/rds/)
- [Python Werkzeug](https://werkzeug.palletsprojects.com/)

## Project Structure

```text
TeleSupportHub/
├── .env
├── .env.example
├── .git/
├── .gitignore
├── README.md
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── database/
│   │   ├── __init__.py
│   │   ├── db.py
│   │   └── schema.sql
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── api.py
│   │   └── main.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── customer_service.py
│   │   └── ticket_service.py
│   ├── static/
│   │   └── css/
│   │       └── style.css
│   ├── templates/
│   │   ├── agent_dashboard.html
│   │   ├── agent_login.html
│   │   ├── base.html
│   │   ├── buy_service.html
│   │   ├── category.html
│   │   ├── dashboard.html
│   │   ├── error.html
│   │   ├── index.html
│   │   ├── login.html
│   │   ├── raise_ticket.html
│   │   ├── register.html
│   │   └── ticket_history.html
│   └── utils/
│       ├── __init__.py
│       ├── auth.py
│       ├── errors.py
│       ├── logger.py
│       ├── security.py
│       └── validators.py
├── deployment.md
├── gunicorn_config.py
├── logs/
│   ├── app.log
│   ├── error.log
│   └── security.log
├── nginx.conf
├── requirements.txt
├── run.py
├── screenshots/
│   ├── Admin-dashboard.png
│   ├── Home-page-1.png
│   ├── Home-page-2.png
│   ├── Home-page-3.png
│   ├── User-dashboard-1.png
│   └── User-dashboard-2.png
├── telesupport.service
├── testing.md
├── troubleshooting.md
└── venv/
```

- `.env` — Environment variables configuration.
- `.env.example` — Template for environment variables.
- `.gitignore` — Files and directories to ignore in Git.
- `app/` — Main application package containing routing, business logic, templates, and utilities.
- `app/config.py` — Application configuration settings.
- `app/database/` — Database interaction logic, custom `TransactionContext` manager, and `schema.sql`.
- `app/routes/` — Flask blueprints to manage backend API endpoints and frontend routes.
- `app/services/` — Core business rules completely decoupled from HTTP views and directly managing transactions.
- `app/static/` — Static frontend assets (e.g., CSS styles).
- `app/templates/` — Jinja2 HTML templates for the UI dashboards.
- `app/utils/` — Helper scripts containing authentication decorators, centralized logging, CSRF generation, and validators.
- `deployment.md` — Deployment guides and information.
- `gunicorn_config.py` — WSGI web server configurations for Gunicorn.
- `logs/` — Directory tracking runtime application, security, and error logs.
- `nginx.conf` — Reverse proxy and web server configuration.
- `requirements.txt` — Python dependencies list.
- `run.py` — The core application entry point which creates and binds the Flask app instances.
- `screenshots/` — Storage for UI previews and documentation images.
- `telesupport.service` — Systemd service definition for deploying the application daemon.
- `testing.md` — Guide documenting testing approaches and manual test validation.
- `troubleshooting.md` — Assistance file mapping common errors with their fixes.

## Core Workflow

1. **Authentication:** Users register and log in. Passwords are securely hashed via `pbkdf2:sha256`. Role-based server-side sessions are established.
2. **Action Dispatch:** Customers navigate their dashboard to purchase telecom services or raise support tickets. Agents access a globally aggregated ticket queue.
3. **Validation:** Input is passed through custom validators (`utils/validators.py`) to enforce string lengths, valid categories, and transition states.
4. **Service Execution:** The route layer calls functions in the service layer (`purchase_service`, `create_ticket`).
5. **Database Transaction:** The service layer executes database queries within a `TransactionContext` that inherently guarantees a safe `commit()` or `rollback()` operation, automatically recycling the MySQL connection.

## Implementation Details

* **Application Factory Pattern:** The `create_app()` function handles dynamic configuration injection, blueprint registration, and middleware setup depending on the runtime environment (development vs. production).
* **Self-Healing Schema Migrations:** During server startup, `run_migrations()` queries `INFORMATION_SCHEMA.COLUMNS` to verify schema integrity. It automatically executes safe `ALTER TABLE` and `CREATE INDEX` commands to append missing columns (e.g., the `category` field) without requiring manual DBA intervention.
* **Content-Negotiated Error Handling:** A centralized custom error hierarchy (e.g., `ValidationError`, `DatabaseError`) intercepts application faults, dynamically returning JSON payloads for `/api` requests or rendering structured `error.html` templates for browser-based requests.

## Data / Database

The system relies on a strictly typed InnoDB relational schema for ACID compliance and referential integrity:

* **`customers`:** Stores subscriber profiles, hashed passwords, and unique email constraints.
* **`purchases`:** Tracks telecom service purchases linked via `ON DELETE CASCADE` foreign keys.
* **`tickets`:** Tracks support requests with multiple `CHECK` constraints (`chk_ticket_plan_type`, `chk_ticket_priority`, `chk_ticket_status`) ensuring invalid data states cannot be persisted at the database level.
* **Indexes:** 7 dedicated B-Tree indexes (e.g., `idx_tickets_status`, `idx_purchases_service`, `idx_tickets_category`) are defined to specifically optimize the agent dashboard's multi-filter aggregations.

## Security

* **Cross-Site Request Forgery (CSRF):** Cryptographically secure tokens are generated using Python's `secrets` module, enforced globally on all state-mutating requests (`POST`) via `validate_csrf` middleware hook.
* **Session Protections:** 15-minute server-side inactivity timeouts are strictly enforced in `before_request`. Explicit `session.clear()` calls during login and logout mitigate session fixation attacks.
* **Role-Based Access Control (RBAC):** Custom `@role_required('customer')` and `@role_required('agent')` decorators prevent horizontal and vertical privilege escalation across route boundaries.
* **Agent Authentication:** Agent administrative credentials (`ADMIN_EMAIL`, `ADMIN_PASSWORD`) are loaded strictly from environment variables, preventing hardcoded backdoor vulnerabilities.

## Performance / Optimization

* **Connection Pooling:** Eliminates per-request TCP handshake overhead by maintaining a persistent pool of 5-10 database connections.
* **Query Profiling:** Execution times are measured natively. Any database query exceeding 500ms or HTTP request exceeding 1500ms is intercepted and flagged in a dedicated, rotating performance log.
* **Efficient Aggregation:** Instead of firing massive count queries repeatedly, dashboard metrics dynamically aggregate results in-memory from a single comprehensive ticket fetch.

## Testing

* **Manual Validation:** Comprehensive manual testing protocols are documented in `testing.md`, defining test scenarios for account isolation, CSRF rejection, session expiry, and invalid state transitions.
* **Automated Setup:** While automated `pytest` suites are slated for future iterations, the application is strictly architected using the Factory Pattern to easily accommodate mock database fixtures.

## Deployment 

The repository provides full production artifacts targeting Linux (Ubuntu) environments:

* **Nginx (`nginx.conf`):** Configures reverse proxying, gzip compression for JSON payloads, and long-lived caching headers for static assets.
* **Gunicorn (`gunicorn_config.py`):** Allocates multiple synchronous worker processes and defines timeout thresholds.
* **Systemd (`telesupport.service`):** Manages the WSGI application lifecycle as a background daemon with automatic restart capabilities upon process failure.

## Challenges & Engineering Decisions

* **Decision (Raw SQL over ORM):** Chose the native `mysql-connector-python` instead of an ORM like SQLAlchemy to avoid abstraction overhead and maintain absolute, explicit control over transaction boundaries, locking, and complex database aggregations.
* **Challenge:** Preventing unreleased database connections and memory leaks under heavy concurrent load or application exceptions.
* **Solution:** Designed the custom `TransactionContext` manager (`db.py`). By leveraging Python's `__enter__` and `__exit__` dunder methods, it ensures every database operation inherently receives a healthy connection, commits on success, rolls back on exceptions, and safely recycles the connection back to the pool regardless of application crashes.

## Future Improvements

* Refactor the agent ticket queue to utilize SQL-level pagination for improved query scalability with millions of records.
* Implement comprehensive automated test suites using `pytest` and database fixtures.
* Integrate containerization via Docker and `docker-compose.yml` for unified local development and CI/CD pipelines.

## How to Run

```bash
# 1. Clone repository
git clone <repository>
cd TeleSupportHub

# 2. Setup Virtual Environment
python3 -m venv venv
source venv/bin/activate

# 3. Install Dependencies
pip install -r requirements.txt

# 4. Initialize Database
mysql -u root -p -e "CREATE DATABASE telesupport_db;"
mysql -u root -p telesupport_db < app/database/schema.sql

# 5. Configure Environment
cp .env.example .env
# Edit .env to include your DB credentials and Secret Keys

# 6. Run Application
python run.py
```

## Project Highlights

* **Production-Oriented:** Eliminates common shortcuts by enforcing fail-hard boot validations, continuous profiling, and strict connection pooling.
* **Robust Security:** Implements CSRF tokens, strict session timeouts, and role-based wrappers natively without relying on external bloatware.
* **Service-Layer Architecture:** Demonstrates a clean separation of concerns, ensuring business logic, routing, and database execution remain tightly decoupled.
* **Self-Healing Mechanics:** Incorporates database auto-migrations at startup, showcasing foresight in application lifecycle management.

## Summary

**TeleSupport Hub** is a robust, production-ready telecom customer support platform demonstrating strong architectural patterns and advanced system design. 

Rather than relying on heavy abstractions like SQLAlchemy, the project showcases explicit backend engineering through a custom connection-pooling transaction manager and highly optimized, parameterized raw SQL. By incorporating advanced enterprise concepts—such as auto-healing schema migrations, fail-hard boot validations, native CSRF middleware, real-time query profiling, and full EC2 deployment configurations (Nginx/Gunicorn/Systemd)—it proves a deep understanding of full-stack development, database optimization, and modern DevOps principles. The codebase reflects a mature engineer capable of building secure, scalable, and highly structured production systems.
