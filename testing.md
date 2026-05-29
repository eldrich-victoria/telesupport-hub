# Production Testing & Reliability Verification Suite

This document outlines the complete testing workflows, manual verification checks, and expected responses for **TeleSupport Hub** to guarantee zero-downtime production stability.

---

## 🔒 1. Authentication & Session Hardening Tests

### Test Case 1.1: Subscriber Registration & Hashing Validation
- **Action**: Open `/register` in the browser. Input full demographic fields with a password matching constraints (e.g. `TeleSupport123!`). Submit the form.
- **Expected Outcome**:
  - The client is registered, the password is encrypted using `generate_password_hash`, the active session is established, and the client redirects to `/dashboard` with a success flash message.
  - Check `logs/app.log`: `Customer 'email@example.com' registered successfully...`

### Test Case 1.2: Password Strength Check Rejection
- **Action**: Attempt to register a user with password `weak`.
- **Expected Outcome**:
  - Registration is blocked immediately.
  - The browser displays validation warning: `Password must contain at least 8 characters, one uppercase, one lowercase, one numeric digit, and one special character.`

### Test Case 1.3: Subscriber Login (Native POST & AJAX)
- **Action**: Load `/login`, enter valid email and password, and submit.
- **Expected Outcome**:
  - Authenticates securely.
  - Clears previous session cookie (session fixation protection).
  - Initializes `_last_activity = time.time()` and redirects to `/dashboard`.

### Test Case 1.4: Invalid Credentials (No Email Leakage)
- **Action**: Submit `/login` using a non-existent email address.
- **Expected Outcome**:
  - Login fails with generic flash: `Invalid email or password combination.` (Does NOT reveal that the email does not exist).
  - Check `logs/security.log`: `SECURITY EVENT | FAILED LOGIN ATTEMPT | User: invalid@domain.com | IP: 127.0.0.1`

### Test Case 1.5: Inactivity Invalidation (15-Minute Timeout)
- **Action**: Log in as a customer. Modify session cookie expiration time or manually spoof `_last_activity` in the session object to > 15 minutes ago. Make any request.
- **Expected Outcome**:
  - The inactivity timeout middleware intercepts the request, clears all session pools dynamically, and redirects to `/` with flash: `Your session has expired due to inactivity. Please sign in again.`
  - Check `logs/security.log`: `SECURITY EVENT | SESSION EXPIRED | Type: Customer | User: email@domain.com | IP: 127.0.0.1`

### Test Case 1.6: CSRF Token Rejection & Validation
- **Action**: Use a client tool (e.g. Postman) to submit a `POST` modifying request to `/raise-ticket` without providing the `csrf_token` in headers or payload body.
- **Expected Outcome**:
  - The CSRF middleware halts the request, invalidating it safely.
  - Browser route redirects cleanly back to referrer with a flashed warning message.
  - Check `logs/security.log`: `SECURITY EVENT | CSRF/FORBIDDEN VIOLATION | Method: POST | Path: /raise-ticket | IP: 127.0.0.1 | Message: Session CSRF token missing.`

### Test Case 1.7: Role Separation & Isolated Views
- **Action**: Authenticate as a standard customer session. Attempt to open `/agent/dashboard` in the browser.
- **Expected Outcome**:
  - The route decorator `@role_required('agent')` intercepts the request and blocks access immediately.
  - Redirects to `/agent/login` with flash: `This page is reserved for agents and administrators.`
  - Check `logs/security.log`: `SECURITY EVENT | UNAUTHORIZED ACCESS ATTEMPT | Method: GET | Path: /agent/dashboard | IP: 127.0.0.1`

---

## 🎟️ 2. Telecom Support Tickets Tests

### Test Case 2.1: Raise Ticket (With 7 Categories)
- **Action**: Navigate to `/raise-ticket`. Submit the form selecting `Broadband Issues` category, `High` priority level, and an explicit description.
- **Expected Outcome**:
  - Enforces description minimum length check (>= 10, <= 2000 chars).
  - Transaction-safe insert saves details successfully.
  - Redirects to `/tickets/history` displaying the new ticket log with status `Open`.
  - Check `logs/app.log`: `Support ticket registered successfully with ID: X...`

### Test Case 2.2: Invalid Status Transitions Check
- **Action**: Log in as an Agent. Locate a ticket row in `/agent/dashboard` that is currently in a `Closed` state. Attempt to change its status to `Resolved`.
- **Expected Outcome**:
  - The update action is rejected dynamically.
  - Flashes warning: `Cannot transition a closed ticket directly to Resolved. Please reopen the ticket to In Progress first.`
  - Check `logs/app.log`: `Failed update transition: Invalid jump from 'Closed' to 'Resolved' for ticket ID X.`

### Test Case 2.3: Parameterized Keyword Text Search
- **Action**: Load `/agent/dashboard`. Enter a search term `Modem` in the search bar and submit.
- **Expected Outcome**:
  - Instantly filters the live queue using safe, parameterized `LIKE` operators to match description, subscriber name, or category.
  - Limits search keyword length to a **100-character max** to prevent query execution timeouts.
  - Excludes raw SQL concatenation, preventing database injection attempts.

---

## 💳 3. Telecom Service Purchase Tests

### Test Case 3.1: Package Purchases & Duplicate Protection
- **Action**: Load `/buy-service`. Choose `Broadband Plan` and click purchase. Double-click the purchase submit button immediately.
- **Expected Outcome**:
  - The first click executes, saves the transaction, and updates the customer's purchase log.
  - The second click is intercepted by the customer-specific duplicate check.
  - The duplicate request is rejected cleanly with a flashed message: `A purchase for 'Broadband Plan' was already processed in the last 60 seconds.`
  - Check `logs/security.log`: `Duplicate purchase attempt blocked. Customer ID: X | Service: 'Broadband Plan'`

### Test Case 3.2: Transaction Rollback Safety
- **Action**: Force an database exception during a purchase write operation (e.g. mock DB disconnect).
- **Expected Outcome**:
  - The transaction manager `TransactionContext` catches the failure, issues a full `rollback()` immediately, and safely releases the pooled connection back to the MySQL pool.
  - Check `logs/error.log` for complete rollback confirmation and exception trace log.

---

## 🖥️ 4. WSGI, Proxy, & Deployment Tests

### Test Case 4.1: Root-Level Health Checker
- **Action**: Run `curl -i http://127.0.0.1/health` (or check via browser).
- **Expected Outcome**:
  - Returns `Status: 200 OK` and exact JSON:
    ```json
    {
      "status": "healthy",
      "database": "connected"
    }
    ```
  - Exposes no secrets, passwords, or system path traces.
  - Check `logs/app.log`: `HEALTH CHECK PROFILE | Status: healthy | Duration: Xms`

### Test Case 4.2: Direct Static Asset serving (Nginx Alias)
- **Action**: Fetch a static file using direct Nginx routing (e.g. `http://your-ip/static/css/style.css`). Inspect headers.
- **Expected Outcome**:
  - Nginx serves the file directly without hitting Gunicorn/Flask threads.
  - Headers show `Server: nginx` and `Cache-Control: public, no-transform`.

### Test Case 4.3: Systemd Crash Recovery
- **Action**: Check telesupport status: `sudo systemctl status telesupport`. Find Gunicorn PID and kill it: `sudo kill -9 <PID>`. Check service status again.
- **Expected Outcome**:
  - Systemd registers the crash, reloads workers in 5 seconds (`RestartSec=5`), and restores Gunicorn back to `active (running)` state seamlessly.
