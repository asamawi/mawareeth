web: gunicorn mawareeth.wsgi:application --bind 0.0.0.0:${PORT:-8000} --access-logfile - --logger-class mawareeth.gunicorn_logging.RedactingLogger --log-file -
