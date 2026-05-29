# Production Diagnostics & Troubleshooting Runbook

This diagnostics manual provides step-by-step resolution pathways, log inspection commands, and recovery procedures for the **TeleSupport Hub** application deployment environment.

---

## 📂 Quick-Reference Log Locations & Inspection Commands

To troubleshoot any service degraded state, inspect the following distinct log files:

### Log Files Directory Map

| Component | Log File Path | Purpose |
| :--- | :--- | :--- |
| **Flask App** | `/home/ubuntu/TeleSupportHub/logs/app.log` | General application runtime profiling, requests timing, and SQL metrics |
| **Flask App** | `/home/ubuntu/TeleSupportHub/logs/error.log` | Warning alerts and exceptions tracebacks |
| **Flask App** | `/home/ubuntu/TeleSupportHub/logs/security.log` | Security audit alerts (failed logins, CSRF violations, unauthorized attempts) |
| **Gunicorn** | `/home/ubuntu/TeleSupportHub/logs/gunicorn_access.log` | WSGI worker request processing history |
| **Gunicorn** | `/home/ubuntu/TeleSupportHub/logs/gunicorn_error.log` | Gunicorn process management, worker life cycles, and failures |
| **Nginx** | `/var/log/nginx/telesupport_access.log` | HTTP reverse proxy ingress requests and response codes |
| **Nginx** | `/var/log/nginx/telesupport_error.log` | Nginx reverse-proxy configuration errors, upstream failures, and drops |

### Real-Time Diagnostics commands

```bash
# 1. Watch Flask general runtime logging and database queries
tail -f /home/ubuntu/TeleSupportHub/logs/app.log

# 2. Monitor security breach events, expired sessions, and CSRF rejects
tail -f /home/ubuntu/TeleSupportHub/logs/security.log

# 3. Monitor runtime errors and database stack tracebacks
tail -f /home/ubuntu/TeleSupportHub/logs/error.log

# 4. Audit real-time Gunicorn WSGI thread events
tail -f /home/ubuntu/TeleSupportHub/logs/gunicorn_error.log

# 5. Follow live Nginx proxy connection requests
sudo tail -f /var/log/nginx/telesupport_access.log

# 6. Stream live Systemd unit daemon events
sudo journalctl -u telesupport.service -f -n 100
```

---

## ⚡ 1. Gunicorn WSGI crashes

### Symptoms
- Nginx returns a `502 Bad Gateway` error.
- Direct query to the application socket (`127.0.0.1:8000`) times out or drops.
- Systemd service reports `failed` or `activating (start-limit-hit)`.

### Diagnostic & Inspection Steps
1. **Check Service Status**:
   ```bash
   sudo systemctl status telesupport
   ```
2. **Review Crash Stacktrace**:
   ```bash
   sudo journalctl -u telesupport.service -n 50 --no-pager
   ```
3. **Verify Configuration Integrity**:
   Inspect Gunicorn configuration file `/home/ubuntu/TeleSupportHub/gunicorn_config.py`. Ensure the following bindings are correct:
   - `bind = "127.0.0.1:8000"` (Never bind to a public interface directly).
   - Ensure the workers expression is mathematically valid (`(multiprocessing.cpu_count() * 2) + 1`).

### Common Root Causes & Resolutions
- **Missing or Insecure Environment Variables**:
  If the Gunicorn process logs `CRITICAL STARTUP FAILURE: Mandatory configuration variables are missing or insecure`, inspect `/home/ubuntu/TeleSupportHub/.env`. Ensure all database and security keys are present, and that values do not contain trailing whitespaces or fallback parameters. Refer to **Section 5** for recovery.
- **Port Collision**:
  Another process may already be listening on port 8000. Inspect and kill the stale process:
  ```bash
  sudo lsof -i :8000
  sudo kill -9 <PID>
  ```
- **Virtual Environment Path Errors**:
  Inspect `/etc/systemd/system/telesupport.service`. Ensure `ExecStart` points to the correct virtual environment path: `/home/ubuntu/TeleSupportHub/venv/bin/gunicorn`.

---

## 🖥️ 2. Nginx failures

### Symptoms
- Browser returns `502 Bad Gateway`, `504 Gateway Timeout`, or `403 Forbidden`.
- Connecting to the EC2 server IP address times out entirely.
- Attempting to restart Nginx throws an error.

### Diagnostic & Inspection Steps
1. **Verify Nginx Syntax**:
   ```bash
   sudo nginx -t
   ```
2. **Check Nginx Status**:
   ```bash
   sudo systemctl status nginx
   ```
3. **Inspect Nginx Error Logs**:
   ```bash
   sudo tail -n 50 /var/log/nginx/telesupport_error.log
   ```

### Common Root Causes & Resolutions
- **502 Bad Gateway**:
  Nginx is running successfully, but cannot establish communication with Gunicorn on port 8000.
  - *Resolution*: Gunicorn is down. Follow Gunicorn WSGI crash steps to restore the service.
- **403 Forbidden (Static Assets Access)**:
  Nginx cannot serve the static styles or javascript files due to system-level permissions block.
  - *Resolution*: Ensure Nginx's worker user (`www-data`) has executable traversal rights down to the static directory path:
    ```bash
    chmod +x /home/ubuntu
    chmod +x /home/ubuntu/TeleSupportHub
    chmod -R 755 /home/ubuntu/TeleSupportHub/app/static
    ```
- **Default Port Conflict**:
  Nginx fails to launch because the default configurations are binding to port 80.
  - *Resolution*: Remove default profiles and reload Nginx:
    ```bash
    sudo rm -f /etc/nginx/sites-enabled/default
    sudo systemctl restart nginx
    ```

---

## 🛢️ 3. Database Connectivity & RDS Security Group Problems

### Symptoms
- Application startup fails immediately with error: `CRITICAL STARTUP FAILURE: Database connection pool could not be initialized at startup`.
- Check `logs/error.log` reports `Database Connection Timeout/Failure`.
- User dashboards display database connection errors or offline state triggers.

### Diagnostic & Inspection Steps
1. **Trace Connection Errors**:
   Verify pool failures in `logs/app.log`. Look for connection retry logs prefixed with: `DB RECONNECT ATTEMPT:`.
2. **Execute Interactive Diagnostics**:
   Attempt to manually ping and open a connection to the RDS endpoint directly from the EC2 terminal (requires MySQL client tool installed):
   ```bash
   mysql -h your-rds-endpoint.us-east-1.rds.amazonaws.com -P 3306 -u your_db_user -p
   ```

### Common Root Causes & Resolutions
- **RDS Security Group Rules Misconfigured**:
  The database refuses to negotiate connection requests on port 3306, resulting in a timeout.
  - *Resolution*: Open the AWS EC2 Console, navigate to RDS Security Groups, and configure **Inbound Rules**:
    - **Port**: `3306` (MySQL)
    - **Source Type**: Custom
    - **Source IP/Security Group**: Select the **exact Security Group ID of the EC2 Instance**. Do NOT allow global access (`0.0.0.0/0`).
- **Amazon RDS Network Isolation**:
  The RDS database is configured with Public Accessibility enabled, placing it outside the secure subnet structure.
  - *Resolution*: For production reliability, ensure Amazon RDS is inside a Private Subnet and access is strictly routed through internal VPC peering.
- **Database Connection Pool Exhaustion**:
  Too many open database connections are active, causing RDS to drop new connection pings.
  - *Resolution*: The application limits database pooling to `DB_POOL_SIZE = 10` inside `app/config.py`. Ensure that Gunicorn workers do not exceed calculations (`workers = (cores * 2) + 1`) to keep overall connections well within RDS capacity limits.

---

## 🔄 4. Migration failures

### Symptoms
- Application boot loops continuously, reporting database migration exceptions.
- Checking `logs/error.log` shows errors like: `Table 'tickets' already exists`, `Duplicate column name 'category'`, or `Information Schema Lock timeout`.

### Diagnostic & Inspection Steps
1. **Audit Schema Tracelogs**:
   Check `logs/error.log` and search for migration markers: `Database Migration Failed! Rolling back changes.`

### Common Root Causes & Resolutions
- **Self-Healing Run-Once Guard Collisions**:
  The migration checks database schema column properties during boot using the metadata table `INFORMATION_SCHEMA.COLUMNS`. If the DB user lacks `SELECT` authorization on `INFORMATION_SCHEMA` metadata, the column-presence check fails and tries to execute `ALTER TABLE`, throwing duplicate key warnings.
  - *Resolution*: Grant explicit metadata access privileges to the database application user inside MySQL:
    ```sql
    GRANT SELECT, ALTER, INDEX ON telesupport_db.* TO 'telesupport_user'@'%';
    FLUSH PRIVILEGES;
    ```
- **Uncommitted Transaction Structural Locks**:
  A previous failed migration statement did not close its connection block, locking the `tickets` table metadata.
  - *Resolution*: Identify and kill the locked thread in MySQL:
    ```sql
    SHOW FULL PROCESSLIST;
    KILL <thread_id>;
    ```

---

## 🔒 5. Permission & Directory Access Issues

### Symptoms
- Flask fails to boot with: `CRITICAL STARTUP FAILURE: Logs directory is not writable`.
- User attachments or files fail to write to the filesystem.

### Diagnostic & Inspection Steps
1. Check path owner and permissions recursively:
   ```bash
   ls -la /home/ubuntu/TeleSupportHub
   ```

### Common Root Causes & Resolutions
- **Directory Owner Misconfiguration**:
  The `logs/` directory belongs to a root shell or an alternate system user, preventing Gunicorn workers (running as `ubuntu`) from accessing or writing files.
  - *Resolution*: Reset folder owner to the primary EC2 service user and web worker group recursively:
    ```bash
    sudo chown -R ubuntu:www-data /home/ubuntu/TeleSupportHub
    ```
- **Restricted Read/Write Permissions**:
  Directory permissions are set too restrictively (e.g. `chmod 600`).
  - *Resolution*: Enforce directory permissions:
    ```bash
    # Set logs folder to allow app write operations
    chmod -R 775 /home/ubuntu/TeleSupportHub/logs
    # Restrict read privileges on critical production configuration keys
    chmod 600 /home/ubuntu/TeleSupportHub/.env
    ```

---

## 🛠️ 6. Missing Environment Variables

### Symptoms
- Application startup validation stops and blocks Gunicorn execution, throwing:
  `CRITICAL STARTUP FAILURE: Mandatory configuration variables are missing or insecure: SECRET_KEY, DB_HOST...`

### Diagnostic & Inspection Steps
1. Print active system configurations inside the EC2 environment (without printing secret credentials):
   ```bash
   cat /home/ubuntu/TeleSupportHub/.env | grep -E "HOST|PORT|USER|NAME"
   ```

### Common Root Causes & Resolutions
- **Default Production Secret Key Violation**:
  The application factory detects that the configured `SECRET_KEY` equals the fallback string `'super-secret-tele-support-key-change-in-production'`.
  - *Resolution*: Open `/home/ubuntu/TeleSupportHub/.env` using a command line editor, generate a secure random hex key using Python, and update the variable:
    ```bash
    python3 -c "import secrets; print(secrets.token_hex(24))"
    ```
- **Trailing Spaces in `.env` Configuration Values**:
  Copying values from configuration dashboards can introduce trailing spaces or special characters, breaking parsing functions.
  - *Resolution*: Open `.env` and strip trailing spaces or tabs from all values.

---

## 🔄 7. Quick-Reference Recovery & Service Control Commands

Use the following commands to safely restart, reload, or halt system processes:

### Standard Restart Suite
```bash
# 1. Reload Systemd Configurations after editing unit service files
sudo systemctl daemon-reload

# 2. Gracefully restart Gunicorn WSGI application
sudo systemctl restart telesupport

# 3. Reload Nginx reverse proxy
sudo systemctl restart nginx

# 4. Combined safe restart stack
sudo systemctl restart telesupport && sudo systemctl restart nginx
```

### Zero-Downtime Reload Stack (Safe for Production)
```bash
# Pull stable updates and trigger zero-downtime worker replacement
git pull origin main
sudo systemctl reload telesupport
sudo systemctl restart nginx
```

### Hard Termination & System Diagnostics
```bash
# Stop all active Web and Application services
sudo systemctl stop telesupport
sudo systemctl stop nginx

# Start services
sudo systemctl start telesupport
sudo systemctl start nginx
```
