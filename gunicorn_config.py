import os
import multiprocessing

# Bind exclusively to localhost. Never expose Gunicorn publicly.
bind = "127.0.0.1:8000"

# Concurrency: Dynamic worker count calculation
workers = (multiprocessing.cpu_count() * 2) + 1

# Performance and Resource protection (prevent memory leaks and worker exhaustion)
preload_app = True
timeout = 60
graceful_timeout = 30
keepalive = 4
max_requests = 1000
max_requests_jitter = 50

# Ensure Gunicorn runtime directory exists for logs
os.makedirs("logs", exist_ok=True)

# Production Logging Configuration (Distinct Access and Error logs)
accesslog = "logs/gunicorn_access.log"
errorlog = "logs/gunicorn_error.log"
loglevel = "info"

# Log Format (incorporates client IP, request time, status, response bytes)
access_log_format = '[%(t)s] %(h)s %(l)s %(u)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'
