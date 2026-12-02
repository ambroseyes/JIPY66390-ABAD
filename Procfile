web: gunicorn src.wsgi:application --bind 0.0.0.0:$PORT --access-logfile -
postdeploy: python manage.py migrate --noinput
