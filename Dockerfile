# Image d'exécution de l'application (R4.2). Aucun secret dans l'image : tout vient de l'environnement au lancement.
# Épingler l'image de base par empreinte (digest) avant un usage sensible : la version ci-dessous n'est qu'un tag.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_DEBUG=false \
    DJANGO_STATIC_ROOT=/app/staticfiles \
    DJANGO_MEDIA_ROOT=/data/media \
    DJANGO_PRIVATE_MEDIA_ROOT=/data/private_media \
    WEB_CONCURRENCY=2

RUN groupadd --system --gid 10001 abad \
 && useradd --system --uid 10001 --gid abad --home-dir /app --shell /usr/sbin/nologin abad

WORKDIR /app

# Dépendances d'abord : cette couche ne change que si requirements.txt change.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Collecte des fichiers statiques à la construction. Le mode « développement » suffit pour cette commande :
# il génère lui-même une clé éphémère, donc aucun secret n'entre dans l'image.
RUN DJANGO_DEBUG=true python manage.py collectstatic --noinput \
 && mkdir -p /data/media /data/private_media \
 && chown -R abad:abad /data /app/staticfiles

USER abad

# Fichiers téléversés et documents privés : hors de l'image, sur un volume.
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD ["python", "scripts/healthcheck.py"]

# Les migrations ne sont PAS lancées au démarrage (plusieurs instances se marcheraient dessus, et le rôle
# d'exécution ne migre pas) : `docker run ... python manage.py migrate`, voir docs/ops/CONTENEUR.md.
CMD ["gunicorn", "src.wsgi:application", "--bind", "0.0.0.0:8000", "--logger-class", "src.journal_gunicorn.Logger", "--access-logfile", "-", "--access-logformat", "%(h)s %(t)s %(m)s %(U)s %(s)s %(b)s %(L)s"]
