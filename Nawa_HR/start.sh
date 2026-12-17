#!/bin/sh
# Runs every time the container starts in production.

# Stop at the first failing command, so a broken migration never goes live
set -e

# Create the admin only if the environment variable is set to true
if [ "$CREATE_ADMIN" = "true" ]; then
    python manage.py setup_admin --email "natalyalanbar7@gmail.com" --first-name "Nataly" --last-name "Alanbar"
fi

# Run seed only if CREATE_LEAVE_ALLOWANCE_SEED=true (first deploy / manual trigger).
if [ "$CREATE_LEAVE_ALLOWNCE_SEED" = "true" ]; then
    python manage.py seed_leave_allowances
fi

# Bring the database schema up to date
python manage.py migrate --noinput

# Start the server; Render gives the port in $PORT
exec gunicorn Nawa_HR.wsgi:application --bind 0.0.0.0:${PORT:-8000}