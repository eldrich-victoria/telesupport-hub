# 🎟️ TeleSupport Hub — High-Performance Telecom Ticketing & Support Engine

TeleSupport Hub is an enterprise-grade, high-performance customer relationship management (CRM) and support ticketing platform engineered specifically for modern telecommunications operators. 

Designed for high reliability, zero-downtime deployments, and defense-in-depth security, the platform is architected as an **AWS EC2-deployable, MySQL RDS-compatible** web application using **Flask, Gunicorn, and Nginx**.

---

## 🏗️ AWS Deployment Architecture

The platform uses a production-ready, secure, multi-tier infrastructure topology designed to prevent external threats from accessing sensitive database layers while maximizing performance and caching efficiency:

```
                  ┌──────────────────────────────────────────────┐
                  │                 VPC Network                  │
                  │                                              │
                  │  ┌────────────────────────────────────────┐  │
                  │  │             Public Subnet              │  │
                  │  │                                        │  │
  HTTPS (443) ───┼─┼─► [ Internet Ingress (Port 80/443) ]    │  │
  HTTP (80)       │  │                     │                  │  │
                  │  │                     ▼                  │  │
                  │  │            [ Nginx Reverse Proxy ]     │  │
                  │  │             (Serves static assets      │  │
                  │  │              directly & TLS termination)│  │
                  │  │                     │                  │  │
                  │  └─────────────────────┼──────────────────┘  │
                  │                        │ (UNIX Socket/TCP 8000)
                  │  ┌─────────────────────▼──────────────────┐  │
                  │  │             Private Subnet             │  │
                  │  │                                        │  │
                  │  │         [ Gunicorn WSGI Server ]       │  │
                  │  │          (Preloaded workers spawn)     │  │
                  │  │                     │                  │  │
                  │  │         [ Flask Core Application ]     │  │
                  │  │                     │                  │  │
                  │  └─────────────────────┼──────────────────┘  │
                  │                        │ (TCP Port 3306)     │
                  │  ┌─────────────────────▼──────────────────┐  │
                  │  │         Isolated Database Subnet       │  │
                  │  │                                        │  │
                  │  │          [ Amazon RDS (MySQL) ]        │  │
                  │  │       (Private IP, SG restricts port)  │  │
                  │  │                                        │  │
                  │  └────────────────────────────────────────┘  │
                  └──────────────────────────────────────────────┘
```

### ⚡ The Production Stack Components

1. **Nginx Web Server**: Acts as the system ingress. It terminates SSL/TLS connections, enforces request rate limits, and serves all stylesheet and javascript assets directly from disk cache without forwarding traffic to Python execution threads.
2. **Gunicorn WSGI Container**: Manages the application runtime process. It runs multi-worker configurations (`(CPU cores * 2) + 1`) with preloaded state capabilities to maximize concurrency and ensure high execution speeds.
3. **Flask Core Application**: Employs modular design principles, grouping operations into Clean Blueprints, Service Layers, and database-safe Transactions managers.
4. **Amazon RDS MySQL Database**: Operates inside an isolated private subnet. Security group rules are locked down to strictly accept port 3306 traffic originating from the EC2 instance's private security group identifier.

---

## 📈 Telecom Support Workflow

TeleSupport Hub models realistic telecom operational lifecycles through automated business logic rules:

```
  [ Register Subscriber ] ──► [ Buy Service Package ] ──► [ Raise Category Ticket ]
          │                           │                            │
          ▼                           ▼                            ▼
   Password Hashed             Double-Purchase            Description Bounds Check
  Regex Inputs Validation     Prevention Lock (60s)       Assigned to 1 of 7 Areas
```

1. **Subscriber Registration & Validation**: Customers register by providing demographic data. Validation scripts verify that emails, active mobile numbers, and password strengths meet operational specifications. Passwords undergo high-strength hashing (`PBKDF2/SHA256`) before being written to disk.
2. **Double-Purchase Protection**: Subscribers can purchase active service tiers (e.g. *Broadband Core*, *5G Unlimited*, *SmartHome Secure*). To prevent accidental double billing caused by browser double clicks or API racing, the service layer implements an active concurrency lock, rejecting duplicate purchases of the same tier within a 60-second window.
3. **Categorized Support Ticketing**: When experiencing service issues, subscribers can raise tickets under one of **7 dedicated support categories**:
   - 🌐 `Broadband & Fiber Diagnostics`
   - 📱 `Mobile Network & 5G Access`
   - 💳 `Billing & Account Queries`
   - 📺 `IPTV & Streaming Services`
   - 📶 `eSIM & Device Roaming`
   - 🏠 `Smart Home Connectivity`
   - 🔒 `Security & Cyber Security`
4. **Agent Queue Operations**: Support agents manage a prioritized work queue. Features include dynamic query filters, text-based search, page-based queue traversal, and status transition rules (e.g. preventing closed tickets from jumping directly to resolved status).

---

## 🔒 Session & Security Features

The platform is designed with a defense-in-depth security model:

- **Middleware Session Lifecycle**: Every client interaction updates an inactivity timer. If a user remains idle for longer than **15 minutes (900 seconds)**, the system automatically invalidates the session, clears session cookies, and logs the expiration to the security audit logs.
- **Session-Bound CSRF Token Validation**: High-risk mutating routes (`POST`/`PUT`/`DELETE`) undergo automated server-side Cross-Site Request Forgery (CSRF) token checks, mitigating session-hijacking threat models.
- **Dedicated Security Event Logging**: Security events (failed login attempts, CSRF failures, role authorization violations) bypass the standard logs and write directly to an isolated `/logs/security.log` file. Log propagation is disabled to keep audit logs clean and secure.
- **Role-Based Routing Isolation**: Decorated route structures (`@role_required('agent')`) isolate subscriber views from agent consoles, returning styled errors or JSON API responses depending on context.
- **Credential Safety Protection**: Raw SQL parameters, database secrets, and session tokens are scrubbed from logs. No fallback admin passwords exist; all administrative settings are loaded through secure environment variables (`.env`).

---

## 📊 Monitoring & Telemetry Systems

TeleSupport Hub features a built-in, CloudWatch-ready performance and database profiling suite:

```
[ HTTP Ingress ] ──► [ Request Middleware ] ──► [ SQL Profiler ] ──► [ Health Endpoints ]
  IP traced         Timings profiled (>1500ms)   Slow Query Alert (>500ms)  Timings logged
```

### 1. Database Query Profiling
All database queries are executed inside a safe, transaction-bound `TransactionContext` helper that records execution times.
- **Zero SQL Leakage**: The profiler parses query types (e.g. `SELECT`) and target tables (e.g. `tickets`) dynamically in memory, logging metadata rather than raw SQL parameters to prevent sensitive data leaks.
- **Slow Query Alerts**: Any database operation exceeding **500ms** triggers a `WARNING` level log, while normal queries are recorded at `INFO` level.

### 2. Request Timing Middleware
A global request interceptor profiles all HTTP traffic:
- Timings are converted to milliseconds and logged alongside the request method, path, IP, and status code.
- Requests exceeding **1500ms** trigger an active `SLOW REQUEST` warning in the system log directory.

### 3. Lightweight Health Check
The `/health` endpoint serves as a production monitoring target:
- Profiles database connectivity speeds and returns structured health details (`healthy` or `unhealthy`).
- To prevent configuration or database leaks, only execution times and database state flags are exposed.

---

## 📂 System Directory Structure

```
TeleSupportHub/
├── app/
│   ├── __init__.py           # Flask Application Factory & Middleware
│   ├── config.py             # System Environment Settings
│   │
│   ├── database/
│   │   ├── db.py             # Connection Pool, Profiler & Migration Engines
│   │   └── schema.sql        # MySQL InnoDB Schema Definition
│   │
│   ├── routes/
│   │   ├── main.py           # Web Views and Dashboard Routings
│   │   └── api.py            # REST JSON Web Services
│   │
│   ├── services/
│   │   ├── customer_service.py # Concurrency-safe purchasing & authentication
│   │   └── ticket_service.py # Queue filter services & validation rules
│   │
│   ├── static/
│   │   └── css/style.css     # UI Layout & Telecom Themes
│   │
│   └── utils/
│       ├── logger.py         # Rotational CloudWatch Log Systems
│       ├── validators.py     # Regex input schemas and strength check scripts
│       ├── security.py       # CSRF tokens validations
│       └── errors.py         # Global Exceptions mapping engine
│
├── .env.example              # Sample configuration settings template
├── requirements.txt          # Python dependency libraries
├── run.py                    # Production system runner script
├── gunicorn_config.py        # Gunicorn process manager rules
├── nginx.conf                # Nginx proxy deployment rules
├── telesupport.service       # Systemd unit daemon rule
│
├── testing.md                # Interactive manual verification manual
└── troubleshooting.md        # Operations & Database recovery runbook
```

---

## ⚡ Quick Deployment Guide

To deploy TeleSupport Hub to an AWS EC2 instance running Ubuntu Linux:

```bash
# 1. Update package managers and install dependencies
sudo apt update && sudo apt upgrade -y
sudo apt install python3-pip python3-venv git nginx libmysqlclient-dev -y

# 2. Clone application repository
cd /home/ubuntu
git clone https://github.com/your-username/TeleSupportHub.git
cd TeleSupportHub

# 3. Initialize secure virtual environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 4. Configure environmental variables
cp .env.example .env
nano .env # populate secret keys, DB RDS hosts, and credentials
chmod 600 .env

# 5. Link and start Gunicorn systemd service
sudo cp telesupport.service /etc/systemd/system/telesupport.service
sudo systemctl daemon-reload
sudo systemctl enable telesupport && sudo systemctl start telesupport

# 6. Deploy Nginx reverse proxy
sudo cp nginx.conf /etc/nginx/sites-available/telesupport
sudo ln -s /etc/nginx/sites-available/telesupport /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx
```

For detailed deployment procedures, refer to [deployment.md](file:///d:/TeleSupportHub/deployment.md).

---

## 🔬 Testing & Diagnostics Resources

- For comprehensive testing workflows, test data, and expected outcomes, see [testing.md](file:///d:/TeleSupportHub/testing.md).
- To troubleshoot Nginx routing issues, Gunicorn crashes, RDS database connectivity errors, or file permission locks, refer to [troubleshooting.md](file:///d:/TeleSupportHub/troubleshooting.md).
