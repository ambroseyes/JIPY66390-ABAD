# JIPY66390-ABAD (XXL WEBDESIGN CREATION)

Première version Django de la plateforme immobilière (remplacée par xxl-lockimmo + xxl-lockimmo-backend).

## Démarrage
```
cp .env.example .env     # puis exporter les variables (ou utiliser direnv)
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```
`requirements.txt` : `uv export --no-hashes --no-dev --no-emit-project -o requirements.txt`.
