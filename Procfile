web: gunicorn src.wsgi:application --bind 0.0.0.0:$PORT --logger-class src.journal_gunicorn.Logger --access-logfile - --access-logformat '%(h)s %(t)s %(m)s %(U)s %(s)s %(b)s %(L)s'
postdeploy: python manage.py migrate --noinput
