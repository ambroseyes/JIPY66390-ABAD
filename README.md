# JIPY66390-ABAD (XXL WEBDESIGN CREATION)

Base Django de la plateforme immobilière : base unique retenue (REQ-DEC-09). Les dépôts xxl-lockimmo (Vue) et xxl-lockimmo-backend (FastAPI) sont gelés.

## Démarrage
```
cp .env.example .env     # puis exporter les variables (ou utiliser direnv)
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```
`requirements.txt` : `uv export --no-hashes --no-dev --no-emit-project -o requirements.txt`.
