# Production Deployment Manual - AWS EC2 & Amazon RDS (MySQL)

This manual provides the complete, copy-paste ready, step-by-step operations required to deploy **TeleSupport Hub** to a production environment using **AWS EC2 (Ubuntu Linux)**, **Amazon RDS (MySQL)**, **Gunicorn WSGI**, **Nginx Reverse Proxy**, and **Systemd Service Supervision**.

---

## 🌐 1. AWS Infrastructure Setup

### A. Amazon RDS MySQL Database Setup
1. Create a MySQL Amazon RDS instance using MySQL engine version `8.0` or higher.
2. **Network Accessibility**:
   - **MANDATORY**: Ensure the RDS database is in a **Private Subnet** without a public IP address.
   - Set the RDS inbound Security Group rules to **ONLY allow port 3306** traffic from the Security Group of your EC2 instance. Do NOT allow global access (`0.0.0.0/0`).
3. Take note of the RDS endpoint hostname, database name, master username, and master password.

### B. AWS EC2 Instance Launch
1. Launch an **AWS EC2** instance running **Ubuntu Server 22.04 LTS** (t3.micro or larger is recommended).
2. **Security Group Configuration**:
   - Allow **Port 22 (SSH)** strictly from your secure administrator IP address.
   - Allow **Port 80 (HTTP)** globally (`0.0.0.0/0` and `::/0`) for web client access.
   - If SSL/TLS is enabled later, allow **Port 443 (HTTPS)** globally.

---

## 🛠️ 2. Linux Server Environment Setup

Connect to your EC2 instance via SSH:
```bash
ssh -i /path/to/your-key.pem ubuntu@your-ec2-public-ip
```

### A. System Update & Dependencies Installation
Update the system apt repository packages and install Python 3 pip, virtual environment libraries, Git, Nginx, and core packages:
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install python3-pip python3-venv git nginx build-essential libmysqlclient-dev -y
```

### B. Application Repository Cloning
Clone the TeleSupport Hub repository to the standard home directory `/home/ubuntu/` and enter the folder:
```bash
cd /home/ubuntu
git clone https://github.com/your-username/TeleSupportHub.git
cd TeleSupportHub
```

---

## ⚙️ 3. Production Environment & Security Configurations

### A. Create the Production Environment File
Copy the example template to create a live `.env` file:
```bash
cp .env.example .env
```
Open the `.env` file with a text editor (e.g., `nano`) and configure the actual production keys:
```bash
nano .env
```
Ensure all variables are populated:
- `SECRET_KEY`: A cryptographically strong, random key.
- `DB_HOST`: Your Amazon RDS endpoint hostname (e.g. `telesupport-db.xxxx.us-east-1.rds.amazonaws.com`).
- `DB_PORT`: `3306`.
- `DB_USER` and `DB_PASSWORD`: Your RDS credentials.
- `DB_NAME`: `telesupport_db`.
- `ADMIN_EMAIL` and `ADMIN_PASSWORD`: Configure strong credentials (do NOT use defaults).
- `SESSION_TIMEOUT_SECONDS`: `900`.

### B. Harden File Permissions
Protect the environment file to prevent other system users or processes from reading database credentials or secret keys:
```bash
chmod 600 .env
```

### C. Create Logs Directory
Create the dedicated logging directory. Our Flask application and Gunicorn will automatically direct error and tracking output logs here:
```bash
mkdir -p logs
chmod 775 logs
```

---

## 📦 4. Virtual Environment & Dependencies

### A. Setup Python Virtual Environment
Initialize a clean Python virtual environment named `venv` in the project root:
```bash
python3 -m venv venv
```

### B. Activate Virtual Environment & Install Dependencies
Activate the virtual environment and install all packages recorded in `requirements.txt`:
```bash
source venv/activate
pip install --upgrade pip
pip install -r requirements.txt
```

---

## ⚡ 5. WSGI Server & Systemd Service Configuration

### A. Test Gunicorn Startup
Run a quick, manual test run of the Gunicorn configuration to verify that virtualenv dependencies are loaded and database connections are validated cleanly:
```bash
/home/ubuntu/TeleSupportHub/venv/bin/gunicorn --config gunicorn_config.py run:app
```
*Note: If the database is unreachable, the startup verification will cleanly throw a `SystemExit` and exit. If it boots successfully, stop the test process by hitting `Ctrl + C`.*

### B. Register Gunicorn Systemd Unit Daemon
Copy our systemd configuration file `telesupport.service` to the standard Linux daemon location:
```bash
sudo cp telesupport.service /etc/systemd/system/telesupport.service
```

### C. Enable and Start the TeleSupport Service
Reload the systemd manager, enable the service so it automatically boots during server restarts, and execute the daemon:
```bash
sudo systemctl daemon-reload
sudo systemctl enable telesupport
sudo systemctl start telesupport
```

### D. Verify Service Status
Ensure Gunicorn is active and running cleanly:
```bash
sudo systemctl status telesupport
```

---

## 🖥️ 6. Nginx Web Server Configuration

Nginx acts as the reverse proxy, forwarding internet port 80 traffic to Gunicorn's local socket `127.0.0.1:8000`, and serving all stylesheet, scripts, and media assets directly without touching Flask.

### A. Deploy Nginx Configuration Block
Copy our Nginx configuration file to the Nginx server directory:
```bash
sudo cp nginx.conf /etc/nginx/sites-available/telesupport
```

### B. Enable Site Configuration Link
Create a symlink pointing to the Nginx active site directory:
```bash
sudo ln -s /etc/nginx/sites-available/telesupport /etc/nginx/sites-enabled/
```

### C. Disable default Nginx Configuration
Remove the default server profile to avoid port conflicts:
```bash
sudo rm -f /etc/nginx/sites-enabled/default
```

### D. Verify Nginx Syntax & Reload
Check Nginx configuration syntax for any typos:
```bash
sudo nginx -t
```
*If Nginx reports "syntax is ok", reload Nginx to apply changes:*
```bash
sudo systemctl restart nginx
```

---

## 🔒 7. Linux Firewall Configurations (UFW)

Harden the operating system firewall to block direct ports exposure, allowing strictly web traffic (port 80) and secure SSH (port 22):
```bash
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw enable
```

---

## 📊 8. Production Diagnostics & Logs Auditing

Audit your production application using standard logging tools:

### A. Real-Time Application & Transaction logs
```bash
tail -f /home/ubuntu/TeleSupportHub/logs/app.log
```

### B. Real-Time Security & Critical Error logs
```bash
tail -f /home/ubuntu/TeleSupportHub/logs/error.log
```

### C. Gunicorn WSGI Thread logs
```bash
tail -f /home/ubuntu/TeleSupportHub/logs/gunicorn_access.log
tail -f /home/ubuntu/TeleSupportHub/logs/gunicorn_error.log
```

### D. Systemd Unit Daemon logs
```bash
sudo journalctl -u telesupport.service -f
```

### E. Nginx Access & Error logs
```bash
sudo tail -f /var/log/nginx/telesupport_access.log
sudo tail -f /var/log/nginx/telesupport_error.log
```

---

## 🔄 9. Service Control & Rollback Manual

Use these standard commands during deployment updates or server reloads:

### A. Graceful Reload (Zero-Downtime Code Update)
If you update the python files or static directories, pull changes from Git and tell Gunicorn to reload workers gracefully (without losing active client connections):
```bash
git pull origin main
sudo systemctl reload telesupport
sudo systemctl restart nginx
```

### B. Safe Stop / Invalidation
```bash
sudo systemctl stop telesupport
```

### C. Safe Full Restart
```bash
sudo systemctl restart telesupport
```

### D. Troubleshooting Protocol
If the health status checker (`http://your-ec2-ip/health`) reports unhealthy:
1. **Unreachable Database**:
   - Check if RDS is active in the AWS Console.
   - Run a direct database connection check using the MySQL command-line client from the EC2 terminal:
     ```bash
     mysql -h your-rds-endpoint.amazonaws.com -u telesupport_admin -p
     ```
   - Verify that the RDS Security Group allows inbound port 3306 from the EC2 Security Group.
2. **Systemd Gunicorn Crash**:
   - Check `sudo journalctl -u telesupport -n 50` to inspect Gunicorn boot trace logs.
   - Verify that all environment variables are correctly populated in `/home/ubuntu/TeleSupportHub/.env` with no trailing spaces.
