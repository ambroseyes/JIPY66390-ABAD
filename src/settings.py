import os
from pathlib import Path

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

# Un proxy qui termine le TLS (kit de déploiement) est la seule porte d'entrée : on lui fait alors confiance pour le schéma
# HTTPS et pour l'adresse du client (dernière valeur de X-Forwarded-For, celle qu'il a ajoutée lui-même).
BEHIND_TLS_PROXY = _env_bool('DJANGO_BEHIND_TLS_PROXY', 'false')

# Pas de clé par défaut : en production la variable est obligatoire.
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("DJANGO_SECRET_KEY est obligatoire quand DJANGO_DEBUG n'est pas 'true'.")
    # Développement local uniquement : clé aléatoire éphémère (sessions perdues au redémarrage).
    from django.core.management.utils import get_random_secret_key
    SECRET_KEY = get_random_secret_key()

if DEBUG:
    ALLOWED_HOSTS = [h for h in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h]
else:
    # SEC-03 : hôtes, base et clé obligatoires et sans valeur d'exemple ; sinon le démarrage échoue (src/controles_demarrage.py).
    from src import controles_demarrage
    controles_demarrage.verifier_cle_secrete(SECRET_KEY)
    controles_demarrage.verifier_choix_base(os.environ)
    ALLOWED_HOSTS = controles_demarrage.hotes_autorises(os.environ.get('DJANGO_ALLOWED_HOSTS'))


def _csrf_trusted_origins() -> list:
    """Origines (https://nom) dont les formulaires sont acceptés derrière un proxy ; rien par défaut.

    Refusées au démarrage : sans schéma (Django les ignorerait), en http hors développement, avec joker (la confiance
    s'étendrait à tous les sous-domaines).
    """
    origins = [o.strip() for o in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]
    for origin in origins:
        if '*' in origin:
            raise RuntimeError(f"DJANGO_CSRF_TRUSTED_ORIGINS : le joker n'est pas accepté ({origin!r}).")
        if not origin.startswith(('https://', 'http://')):
            raise RuntimeError(f"DJANGO_CSRF_TRUSTED_ORIGINS : un schéma est exigé, par exemple https://nom ({origin!r}).")
        if origin.startswith('http://') and not DEBUG:
            raise RuntimeError(f"DJANGO_CSRF_TRUSTED_ORIGINS : https est exigé hors développement ({origin!r}).")
    return origins


CSRF_TRUSTED_ORIGINS = _csrf_trusted_origins()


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
    'md_conformite.apps.MdConformiteConfig',
    'abonnements.apps.AbonnementsConfig',
    'profils.apps.ProfilsConfig',
    'identites.apps.IdentitesConfig',
    'comptes.apps.ComptesConfig',
    'securite.apps.SecuriteConfig',   # SEC-13/SEC-19 : MFA, administration sécurisée, journal ; en dernier, après l'auto-découverte de l'administration
]



# Route nommée de la connexion : sans elle, `login_required` nu et `LoginRequiredMixin` renvoient vers /accounts/login/ (404).
LOGIN_URL = "accounts_login"

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'accounts.authentication.EmailAuthBackend',
]


# Mode démonstration : plateforme d'essai sur données FICTIVES (voir docs/DEMO.md). Jamais en production réelle.
DEMO_MODE = _env_bool('DJANGO_DEMO_MODE', 'false')

# Inscription publique (création libre d'une agence depuis la page de connexion). FERMÉE par défaut en production : elle crée
# pour n'importe qui une agence vide, acceptable seulement sur une plateforme de démonstration ou en développement local.
# Les comptes se créent alors par invitation. Le réglage explicite l'emporte toujours sur ce défaut.
# Profils de l'entreprise sur les réseaux sociaux (pied de page des pages d'accès) : adresses https fournies par l'environnement, aucune par défaut.
from core.reseaux_sociaux import liens_depuis_environnement  # noqa: E402
RESEAUX_SOCIAUX = liens_depuis_environnement(os.environ)
PUBLIC_SIGNUP = _env_bool('DJANGO_PUBLIC_SIGNUP', 'true' if (DEMO_MODE or DEBUG) else 'false')
# Le moteur d'e-mail se choisit par l'environnement ; en démo, par défaut, les e-mails (liens d'invitation) s'affichent
# dans la console du serveur plutôt que de partir vers de vraies boîtes.
EMAIL_BACKEND = os.environ.get('DJANGO_EMAIL_BACKEND') or (
    'django.core.mail.backends.console.EmailBackend' if DEMO_MODE else 'django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = os.environ.get('DJANGO_EMAIL_HOST') or 'smtp.gmail.com'
EMAIL_TIMEOUT = 10  # secondes : un serveur de messagerie muet ne doit jamais garder une transaction (et son verrou) ouverte sans limite
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
try:
    EMAIL_PORT = int(os.environ.get('DJANGO_EMAIL_PORT') or '587')
except ValueError as exc:
    raise RuntimeError("DJANGO_EMAIL_PORT doit être un entier (numéro de port).") from exc
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = os.environ.get('DJANGO_DEFAULT_FROM_EMAIL') or EMAIL_HOST_USER or 'webmaster@localhost'

# Relances de loyer : l'envoi réel par e-mail à un locataire est DÉSACTIVÉ par défaut (tant que la rotation des secrets
# SEC-04 n'est pas faite, aucun message ne doit partir vers de vraies boîtes). Sans lui, une relance se télécharge en PDF.
RENT_REMINDER_EMAIL_ENABLED = _env_bool('DJANGO_RENT_REMINDER_EMAIL', 'false')
# Phase 7 (P7.1) : proposition automatique de relances EN BROUILLON (jamais envoyées, validation humaine obligatoire). Désactivée par défaut.
RELANCES_AUTOMATIQUES_ACTIVES = _env_bool('DJANGO_PROPOSER_RELANCES', 'false')



MIDDLEWARE = [
    'core.observabilite.ObservabiliteMiddleware',
    'core.sondes.SondesMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'core.limite_corps.LimiteCorpsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'src.middleware_inactivite.InactiviteSessionMiddleware',
    'securite.middleware.AdministrationSecuriseeMiddleware',
    'core.middleware.AgenceActiveMiddleware',
    'isolation_rls.middleware.ContexteRLSMiddleware',
    'audit.middleware.AuditContextMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'abonnements.middleware.AbonnementMiddleware',
    'core.middleware.RolesMiddleware',
    'core.reacceptation.ReacceptationMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'src.middleware_en_tetes.EnTetesSecuriteMiddleware',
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
                'core.context_processors.demo',
                'core.context_processors.public_signup',
                'core.context_processors.droit_de_suppression',
                'core.context_processors.droits_d_ecriture',
                'core.context_processors.reseaux_sociaux',
                'core.context_processors.documents_juridiques',
            ],
        },
    },
]

WSGI_APPLICATION = 'src.wsgi.application'


# Database

from src.dburl import database_from_env


DATABASES = {'default': database_from_env(DEBUG, BASE_DIR)}

# Row-Level Security PostgreSQL (SEC-04, docs : XXL-Lockimmo_Security/08_DATA_ISOLATION_RLS.md). COUPÉ par défaut : tant qu'il n'est pas validé en
# recette, rien ne change. Pour l'activer : RLS_ENABLED=true PUIS `manage.py rls activer` (propriétaire) ; retour arrière dans l'ordre inverse.
RLS_ENABLED = _env_bool('DJANGO_RLS_ENABLED', 'false')


# Essai par défaut de 45 jours pour toutes les agences (D-SAAS-2, décision du 2026-12-02) : début de la politique, pour qu'une agence existante ne soit pas
# fermée le jour du déploiement (son essai implicite court à partir de cette date au plus tôt).
import datetime as _dt

ABONNEMENTS_ESSAI_DEPUIS = _dt.date.fromisoformat(os.environ.get('DJANGO_ABONNEMENTS_ESSAI_DEPUIS', '2026-12-02'))

# Systèmes de paiement interchangeables (D-SAAS-1) : fournisseurs actifs (chemins `module.Classe`, séparés par des virgules). Par défaut, le seul paiement manuel.
# Le secret du fournisseur signé vient de l'environnement, jamais du code ; sans lui, aucune notification n'est acceptée.
ABONNEMENTS_FOURNISSEURS = [c.strip() for c in os.environ.get('DJANGO_ABONNEMENTS_FOURNISSEURS', 'abonnements.paiement.FournisseurManuel').split(',') if c.strip()]
ABONNEMENTS_WEBHOOK_SECRET = os.environ.get('DJANGO_ABONNEMENTS_WEBHOOK_SECRET', '')

# Cache serveur et sessions (D-QA-2) : Redis si DJANGO_REDIS_URL est défini, sinon sessions en base comme avant.
from src.cacheurl import session_et_cache_depuis_env

CACHES, _MOTEUR_SESSION = session_et_cache_depuis_env()
if _MOTEUR_SESSION:
    SESSION_ENGINE = _MOTEUR_SESSION

# SEC-10 : sessions. Inactivité 30 min, administration 15 min, durée absolue 12 h (l'activité ne la prolonge pas) ; 0 explicite = désactivé.
# Valeurs initiales proposées par la mission : à confirmer par le propriétaire (variables DJANGO_SESSION_*).
from src.reglages_session import delai_depuis_env, delai_inactivite_depuis_env, domaine_public_depuis_env, duree_depuis_env, entier_positif_depuis_env

SESSION_INACTIVITE_SECONDES = delai_inactivite_depuis_env(defaut=1800)
SESSION_INACTIVITE_ADMIN_SECONDES = delai_depuis_env('DJANGO_SESSION_INACTIVITE_ADMIN_SECONDES', 900)
SESSION_DUREE_ABSOLUE_SECONDES = delai_depuis_env('DJANGO_SESSION_DUREE_ABSOLUE_SECONDES', 43200)
SESSION_COOKIE_AGE = SESSION_DUREE_ABSOLUE_SECONDES or 14 * 24 * 3600     # le cookie ne survit pas à la durée absolue
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'

# SEC-11 : le lien de réinitialisation vaut 30 minutes (Django : 3 jours par défaut) ; le lien d'activation d'un gérant créé en ligne de commande garde sa propre durée.
PASSWORD_RESET_TIMEOUT = duree_depuis_env('DJANGO_PASSWORD_RESET_TIMEOUT', 1800)
ACTIVATION_TIMEOUT = duree_depuis_env('DJANGO_ACTIVATION_TIMEOUT', 3 * 24 * 3600)
# Domaine de confiance des liens envoyés par e-mail ; vide = l'hôte de la requête, déjà validé par ALLOWED_HOSTS (jamais X-Forwarded-Host).
DOMAINE_PUBLIC = domaine_public_depuis_env()

# SEC-07 : plafond d'échecs par compte visé (identifiant normalisé, haché), toutes adresses clientes confondues, sur une fenêtre glissante.
IDENTITES_LIMITE_COMPTE = entier_positif_depuis_env('IDENTITES_LIMITE_COMPTE', 20)
IDENTITES_FENETRE_COMPTE = entier_positif_depuis_env('IDENTITES_FENETRE_COMPTE', 3600)


# Password validation

from src.reglages_mots_de_passe import hacheurs_depuis_env

PASSWORD_HASHERS = hacheurs_depuis_env()

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
        # SEC-09 : l'inscription transmet les champs du profil (particulier, professionnel, entreprise) en plus des attributs du modèle User.
        'OPTIONS': {'user_attributes': (
            'username', 'first_name', 'last_name', 'email',
            'nom', 'prenom', 'nom_entreprise', 'nom_representant', 'nom_etabl', 'nom_representant_etabl',
        )},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 12},       # ASVS 2.1.1 : 12 caractères au moins
    },
    {
        'NAME': 'accounts.validateurs.LongueurMaximaleValidator',
        'OPTIONS': {'max_length': 128},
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

# Analyse antivirale (SEC-12) : DÉSACTIVÉE par défaut, aucun moteur n'est livré. Voir core/antivirus.py.
ANTIVIRUS_BACKEND = os.environ.get('DJANGO_ANTIVIRUS', '')            # '', 'clamd' ou 'clamscan'
ANTIVIRUS_FAIL_SECURE = _env_bool('DJANGO_ANTIVIRUS_FAIL_SECURE', 'true')
ANTIVIRUS_CLAMD_HOTE = os.environ.get('DJANGO_CLAMD_HOST', '127.0.0.1')
ANTIVIRUS_CLAMD_PORT = int(os.environ.get('DJANGO_CLAMD_PORT', '3310'))
ANTIVIRUS_CLAMD_SOCKET = os.environ.get('DJANGO_CLAMD_SOCKET', '')

MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.environ.get('DJANGO_MEDIA_ROOT') or BASE_DIR / 'media')

# Fichiers téléversés : disque local par défaut, ou stockage objet S3 (D4, Scalingo : le disque d'un conteneur est éphémère).
from src.stockage import sorte_de_stockage, stockages_depuis_env

FICHIERS_STOCKAGE = sorte_de_stockage(os.environ)
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
if FICHIERS_STOCKAGE == 's3':
    STORAGES.update(stockages_depuis_env(os.environ))

#=================================== Default primary key field type

# SEC-13 : second facteur (TOTP) obligatoire pour l'administration, ré-authentification pour les opérations sensibles, session administrative courte.
# Vrais par défaut hors développement ; les désactiver hors développement arrête le démarrage (src/reglages_securite.py).
from src.reglages_reseau import hsts_depuis_env  # noqa: E402
from src.reglages_securite import exigence_depuis_env, inactivite_admin_depuis_env, validite_mfa_depuis_env, VARIABLE_MFA, VARIABLE_REAUTH

SECURITE_MFA_ADMIN_OBLIGATOIRE = exigence_depuis_env(VARIABLE_MFA, DEBUG)
SECURITE_ADMIN_REAUTH_OBLIGATOIRE = exigence_depuis_env(VARIABLE_REAUTH, DEBUG)
SESSION_INACTIVITE_ADMIN_SECONDES = inactivite_admin_depuis_env()      # DJANGO_SESSION_INACTIVITE_ADMIN_SECONDES, 900 par défaut : une seule notion
SECURITE_ADMIN_INACTIVITE_SECONDES = SESSION_INACTIVITE_ADMIN_SECONDES    # alias, lu depuis le réglage ci-dessus
SECURITE_MFA_VALIDITE_SECONDES = validite_mfa_depuis_env()

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# Durcissement en production (DJANGO_DEBUG=false)
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    CSRF_COOKIE_SAMESITE = 'Lax'
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
    USE_X_FORWARDED_HOST = False  # l'hôte vient de Host et de ALLOWED_HOSTS, jamais d'un en-tête relayé
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = _env_bool('DJANGO_SSL_REDIRECT', 'true')
    # Le contrôle de santé interne arrive en HTTP simple : sans exemption, il serait redirigé et échouerait.
    SECURE_REDIRECT_EXEMPT = [r'^healthz/$']
    # Choix irréversibles (tous les sous-domaines ; liste de préchargement des navigateurs) : jamais par défaut, et validés au démarrage.
    SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool('DJANGO_HSTS_INCLUDE_SUBDOMAINS', 'false')
    SECURE_HSTS_PRELOAD = _env_bool('DJANGO_HSTS_PRELOAD', 'false')
    SECURE_HSTS_SECONDS = hsts_depuis_env(os.environ.get('DJANGO_HSTS_SECONDS', '0'), SECURE_HSTS_INCLUDE_SUBDOMAINS, SECURE_HSTS_PRELOAD)
    # Derrière un proxy qui termine le TLS, sans cet en-tête SECURE_SSL_REDIRECT redirige en boucle.
    # Désactivé par défaut : l'en-tête est forgeable si l'application est joignable sans le proxy.
    if BEHIND_TLS_PROXY:
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Journalisation : sortie standard (collectée par Docker/systemd), jamais de corps de requête ni de mot de passe.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    # SEC-06 : les jetons portés par le chemin (portail, invitation, réinitialisation) ne sont jamais écrits dans les journaux.
    'filters': {'masquage_chemin': {'()': 'src.masquage_chemin.FiltreChemin'}},
    'formatters': {
        'standard': {'format': '%(asctime)s %(levelname)s %(name)s %(message)s'},
        'json': {'()': 'core.journalisation.FormatJson'},
    },
    'handlers': {
        # DJANGO_LOG_FORMAT=json : une ligne JSON par événement, corrélée par l'identifiant de requête (exploitation).
        'console': {'class': 'logging.StreamHandler', 'filters': ['masquage_chemin'], 'formatter': 'json' if os.environ.get('DJANGO_LOG_FORMAT') == 'json' else 'standard'},
    },
    'root': {'handlers': ['console'], 'level': os.environ.get('DJANGO_LOG_LEVEL', 'WARNING')},
    'loggers': {
        'django.security': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
    },
}


# Jeton d'accès aux métriques (/metrics/) : vide = route fermée (404). Jamais une valeur par défaut.
METRICS_TOKEN = os.environ.get('METRICS_TOKEN', '')

# Documents (GED) : stockés hors de MEDIA_ROOT, jamais servis directement par une URL publique.
PRIVATE_MEDIA_ROOT = Path(os.environ.get('DJANGO_PRIVATE_MEDIA_ROOT', BASE_DIR / 'private_media'))

# Les tests écrivent leurs fichiers dans un dossier temporaire, jamais dans le dépôt (voir src/test_runner.py).
TEST_RUNNER = 'src.test_runner.IsolatedFilesRunner'
GED_TAILLE_MAX_OCTETS = 10 * 1024 * 1024
# Règles de conformité fictives (jeu de test) : refusées par le moteur, sauf dans les tests qui le réglementent eux-mêmes.
# Valeur fixe, jamais lue dans l'environnement : aucun déploiement ne doit pouvoir l'activer.
CONFORMITE_ACCEPTE_REGLES_FICTIVES = False
GED_EXTENSIONS_AUTORISEES = ('pdf', 'png', 'jpg', 'jpeg', 'doc', 'docx', 'xls', 'xlsx', 'odt', 'ods', 'txt', 'csv')
