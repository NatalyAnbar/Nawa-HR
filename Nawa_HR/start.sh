#!/bin/sh
# Runs every time the container starts in production.

# Stop at the first failing command, so a broken migration never goes live
set -e

# Create the admin only if the environment variable is set to true
if [ "$CREATE_ADMIN" = "true" ]; then
    python manage.py setup_admin --email "your_email@example.com" --first-name "Admin" --last-name "User"
fi

# Bring the database schema up to date
python manage.py migrate --noinput

# Start the server; Render gives the port in $PORT
exec gunicorn Nawa_HR.wsgi:application --bind 0.0.0.0:${PORT:-8000}