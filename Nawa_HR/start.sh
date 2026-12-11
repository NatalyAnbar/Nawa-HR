#!/bin/sh
# Runs every time the container starts in production.

# Stop at the first failing command, so a broken migration never goes live
set -e

# Bring the database schema up to date
python manage.py migrate --noinput

# Start the server; Render gives the port in $PORT
exec gunicorn Nawa_HR.wsgi:application --bind 0.0.0.0:${PORT:-8000}