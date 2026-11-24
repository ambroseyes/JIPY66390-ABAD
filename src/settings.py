import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!

# SECURITY WARNING: don't run with debug turned on in production!
def _env_bool(name: str, default: str) -> bool:
    value = os.environ.get(name, default).strip().lower()
    if value not in ('true', 'false'):
        raise RuntimeError(f"{name} doit valoir 'true' ou 'false' (reçu : {value!r}).")
    return value == 'true'


DEBUG = _env_bool('DJANGO_DEBUG', 'false')

# Pas de clé par défaut : en production la variable est obligatoire.
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("DJANGO_SECRET_KEY est obligatoire quand DJANGO_DEBUG n'est pas 'true'.")
    # Développement local uniquement : clé aléatoire éphémère (sessions perdues au redémarrage).
    from django.core.management.utils import get_random_secret_key
    SECRET_KEY = get_random_secret_key()

ALLOWED_HOSTS = [h for h in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h]


# Application definition

INSTALLED_APPS = [

    #=================XXL-IMMO APPS
    'accounts.apps.AccountsConfig',

    #====================DJANGO DEFAULT PACKAGE
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    #=================XXL-IMMO LIBRARY
    'widget_tweaks',
    "phonenumber_field",
    #=================XXL-IMMO APPS
    'core.apps.CoreConfig',
    'audit.apps.AuditConfig',
    'annonces.apps.AnnoncesConfig',
    'md_reg.apps.MdRegConfig',
    'md_cptable.apps.MdCptableConfig',
    'md_etat_lieu.apps.MdEtatLieuConfig',
    'md_extranet.apps.MdExtranetConfig',
    'md_GED.apps.MdGedConfig',
    'md_finance.apps.MdFinanceConfig',
    'md_travaux.apps.MdTravauxConfig',
    'md_transaction.apps.MdTransactionConfig',
    'md_syndic.apps.MdSyndicConfig',
    'md_locative.apps.MdLocativeConfig',
]



AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'accounts.authentication.EmailAuthBackend',
]


EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
EMAIL_PORT = 587
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = os.environ.get('DJANGO_DEFAULT_FROM_EMAIL') or EMAIL_HOST_USER or 'webmaster@localhost'



MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'audit.middleware.AuditContextMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'core.middleware.RolesMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

if not DEBUG:
    # Fichiers statiques servis par l'application elle-même (conteneur sans serveur web devant).
    # Juste après SecurityMiddleware, comme le demande WhiteNoise.
    MIDDLEWARE.insert(MIDDLEWARE.index('django.middleware.security.SecurityMiddleware') + 1,
                      'whitenoise.middleware.WhiteNoiseMiddleware')

ROOT_URLCONF = 'src.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'src.wsgi.application'


# Database

_SSL_MODES = {'disable', 'allow', 'prefer', 'require', 'verify-ca', 'verify-full'}
_LOCAL_HOSTS = {'', 'localhost', '127.0.0.1', '::1'}


def _database_from_env(debug):
    """Base choisie par l'environnement : DJANGO_DATABASE_URL (postgresql://, sqlite:///), sinon le fichier SQLite local.

    Aucun message d'erreur ne reproduit l'URL : elle contient le mot de passe.
    """
    url = os.environ.get('DJANGO_DATABASE_URL', '').strip()
    if not url:
        # DJANGO_SQLITE_PATH : migrations depuis une base vide en CI, sans toucher à la base locale.
        return {'ENGINE': 'django.db.backends.sqlite3', 'NAME': os.environ.get('DJANGO_SQLITE_PATH') or BASE_DIR / 'db.sqlite3'}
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
        name = path[1:] if path.startswith('//') else str(BASE_DIR / path.lstrip('/'))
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
    if sslmode is None and not debug and host not in _LOCAL_HOSTS:
        sslmode = 'require'  # base distante en production : chiffrement exigé sauf choix explicite
    conf = {
        'ENGINE': 'django.db.backends.postgresql', 'NAME': name,
        'USER': unquote(parts.username or ''), 'PASSWORD': unquote(parts.password or ''),
        'HOST': host, 'PORT': str(port) if port else '',
        'CONN_MAX_AGE': 60, 'CONN_HEALTH_CHECKS': True,
    }
    if sslmode:
        conf['OPTIONS'] = {'sslmode': sslmode}
    return conf


DATABASES = {'default': _database_from_env(DEBUG)}


# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


#=================================== Internationalization

LANGUAGE_CODE = 'fr-fr'

TIME_ZONE = 'UTC'

USE_I18N = True


USE_TZ = True


#=================================== Static files (CSS, JavaScript, Images)

STATIC_URL = '/static/'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
STATIC_ROOT = Path(os.environ.get('DJANGO_STATIC_ROOT') or BASE_DIR / 'staticfiles')

MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.environ.get('DJANGO_MEDIA_ROOT') or BASE_DIR / 'media')

#=================================== Default primary key field type

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# Durcissement en production (DJANGO_DEBUG=false)
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = _env_bool('DJANGO_SSL_REDIRECT', 'true')
    # Le contrôle de santé interne arrive en HTTP simple : sans exemption, il serait redirigé et échouerait.
    SECURE_REDIRECT_EXEMPT = [r'^healthz/$']
    try:
        SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_HSTS_SECONDS', '0'))
    except ValueError as exc:
        raise RuntimeError("DJANGO_HSTS_SECONDS doit être un entier (secondes).") from exc
    # Choix irréversibles (tous les sous-domaines ; liste de préchargement des navigateurs) : jamais par défaut.
    SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool('DJANGO_HSTS_INCLUDE_SUBDOMAINS', 'false')
    SECURE_HSTS_PRELOAD = _env_bool('DJANGO_HSTS_PRELOAD', 'false')
    # Derrière un proxy qui termine le TLS, sans cet en-tête SECURE_SSL_REDIRECT redirige en boucle.
    # Désactivé par défaut : l'en-tête est forgeable si l'application est joignable sans le proxy.
    if _env_bool('DJANGO_BEHIND_TLS_PROXY', 'false'):
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Journalisation : sortie standard (collectée par Docker/systemd), jamais de corps de requête ni de mot de passe.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {'format': '%(asctime)s %(levelname)s %(name)s %(message)s'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'standard'},
    },
    'root': {'handlers': ['console'], 'level': os.environ.get('DJANGO_LOG_LEVEL', 'WARNING')},
    'loggers': {
        'django.security': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
    },
}


# Documents (GED) : stockés hors de MEDIA_ROOT, jamais servis directement par une URL publique.
PRIVATE_MEDIA_ROOT = Path(os.environ.get('DJANGO_PRIVATE_MEDIA_ROOT', BASE_DIR / 'private_media'))
GED_TAILLE_MAX_OCTETS = 10 * 1024 * 1024
GED_EXTENSIONS_AUTORISEES = ('pdf', 'png', 'jpg', 'jpeg', 'doc', 'docx', 'xls', 'xlsx', 'odt', 'ods', 'txt', 'csv')
