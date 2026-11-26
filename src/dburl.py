"""Analyse de DJANGO_DATABASE_URL, partagée par les réglages Django et les scripts d'exploitation.

Aucun message d'erreur ne reproduit l'URL : elle contient le mot de passe. Aucune dépendance à Django, pour que
`scripts/with_pg_env.py` puisse l'utiliser sans configurer l'application.
"""
import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

_SSL_MODES = {'disable', 'allow', 'prefer', 'require', 'verify-ca', 'verify-full'}
_LOCAL_HOSTS = {'', 'localhost', '127.0.0.1', '::1'}


def database_from_env(debug, base_dir, environ=None):
    """Base choisie par l'environnement : DJANGO_DATABASE_URL (postgresql://, sqlite:///), sinon le fichier SQLite local.

    Aucun message d'erreur ne reproduit l'URL : elle contient le mot de passe.
    """
    environ = os.environ if environ is None else environ
    url = environ.get('DJANGO_DATABASE_URL', '').strip()
    if not url:
        # DJANGO_SQLITE_PATH : migrations depuis une base vide en CI, sans toucher à la base locale.
        return {'ENGINE': 'django.db.backends.sqlite3', 'NAME': environ.get('DJANGO_SQLITE_PATH') or Path(base_dir) / 'db.sqlite3'}
    return database_from_url(url, debug, base_dir)


def database_from_url(url, debug, base_dir):
    problem = "DJANGO_DATABASE_URL invalide ({}). Formes acceptées : postgresql://utilisateur:motdepasse@hôte:port/base, sqlite:///fichier."
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise RuntimeError(problem.format("adresse ou port illisible")) from None
    scheme = parts.scheme.lower()
    if scheme == 'sqlite':
        path = unquote(parts.path)
        # sqlite:////chemin/absolu  ou  sqlite:///relatif/au/projet
        name = path[1:] if path.startswith('//') else str(Path(base_dir) / path.lstrip('/'))
        if not name:
            raise RuntimeError(problem.format("chemin SQLite manquant"))
        return {'ENGINE': 'django.db.backends.sqlite3', 'NAME': name}
    if scheme not in ('postgres', 'postgresql'):
        raise RuntimeError(problem.format("schéma non pris en charge"))
    name = unquote(parts.path.lstrip('/'))
    if not name or '/' in name:
        raise RuntimeError(problem.format("nom de base manquant"))
    query = parse_qs(parts.query, keep_blank_values=True)
    unknown = set(query) - {'sslmode'}
    if unknown:
        raise RuntimeError(problem.format("paramètre non pris en charge : " + ", ".join(sorted(unknown))))
    sslmode = query.get('sslmode', [None])[0]
    if sslmode is not None and sslmode not in _SSL_MODES:
        raise RuntimeError(problem.format("sslmode inconnu"))
    host = parts.hostname or ''
    # Base distante en production : chiffrement exigé. `prefer` (TLS facultatif) est la valeur que fournit Scalingo, pas un
    # choix de renoncer au chiffrement : il est relevé à `require`. `disable` et `allow`, choix explicites, sont respectés.
    if sslmode in (None, 'prefer') and not debug and host not in _LOCAL_HOSTS:
        sslmode = 'require'
    conf = {
        'ENGINE': 'django.db.backends.postgresql', 'NAME': name,
        'USER': unquote(parts.username or ''), 'PASSWORD': unquote(parts.password or ''),
        'HOST': host, 'PORT': str(port) if port else '',
        'CONN_MAX_AGE': 60, 'CONN_HEALTH_CHECKS': True,
    }
    if sslmode:
        conf['OPTIONS'] = {'sslmode': sslmode}
    return conf
