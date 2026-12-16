#!/bin/sh
# The data directory is often a fresh volume owned by root. Fix that, then
# drop to the app user. The index is built on startup if it is missing.
set -e
mkdir -p /app/data
chown -R appuser:appuser /app/data
cd /app
exec su -s /bin/sh appuser -c "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"
