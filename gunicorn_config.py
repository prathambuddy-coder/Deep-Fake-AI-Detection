# gunicorn_config.py
# ------------------
# Gunicorn configuration for production deployment (Render, Railway, Docker, etc.).
# Run with: gunicorn -c gunicorn_config.py app:app

import os

# Render and most PaaS providers inject PORT dynamically
_port = os.environ.get("PORT", "8000")
bind = os.environ.get("BIND") or f"0.0.0.0:{_port}"
backlog = 2048

# Default to 2 workers so 512 MB PaaS containers (e.g. Render free tier) do not OOM
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
worker_class = "sync"
worker_connections = 1000

# Timeouts
timeout = 120   # seconds (video frame analysis)
keepalive = 5
graceful_timeout = 30

# Logging
loglevel = os.environ.get("LOG_LEVEL", "info")
accesslog = "-"
errorlog = "-"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'

# Security
limit_request_line = 8190
limit_request_fields = 100

# Reload on code change (disable in production)
reload = os.environ.get("GUNICORN_RELOAD", "0") == "1"
