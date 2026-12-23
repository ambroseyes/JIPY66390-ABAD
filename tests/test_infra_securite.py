"""SEC-05 / SEC-18 : HTTPS, TLS et infrastructure (dépôt seulement : rien ici ne prouve l'état d'un serveur).

Deux familles de contrôles :
- la configuration de production simulée (interpréteur séparé, environnement entièrement contrôlé) ;
- le contrat statique du kit de déploiement (Caddyfile, docker-compose, Dockerfile, .dockerignore). Aucun conteneur n'est lancé :
  ces tests empêchent une régression, ils ne remplacent pas la recette sur le serveur.
"""
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLE = secrets.token_urlsafe(60)  # tirée au hasard à chaque exécution : aucun secret littéral
# Base choisie explicitement (chemin temporaire généré, jamais /dev/null) : une production sans base choisie est refusée au démarrage par la branche des secrets.
BASE = os.path.join(tempfile.gettempdir(), f"abad-infra-{secrets.token_hex(6)}.sqlite3")
PROD = {"DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": CLE, "DJANGO_SQLITE_PATH": BASE, "DJANGO_ALLOWED_HOSTS": "exemple.test"}
UN_AN = 31536000


def lancer(code, extra=None, produit=None):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), **(produit or PROD), **(extra or {})}
    return subprocess.run([sys.executable, "-c", code], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell


def lire_reglages(noms, extra=None):
    code = "import json; from django.conf import settings as s; print(json.dumps({k: getattr(s, k, None) for k in %r}))" % (tuple(noms),)
    fait = lancer(code, {"DJANGO_SETTINGS_MODULE": "src.settings", **(extra or {})})
    if fait.returncode != 0:
        raise AssertionError(fait.stderr[-500:])
    return json.loads(fait.stdout.strip().splitlines()[-1])


def reponse_http(chemin="/", extra=None, **entetes):
    """Statut et en-tête Location d'une requête passée par la pile complète de production (Client de test, base SQLite jetable)."""
    code = (
        "import json, os, django; django.setup()\n"
        "from django.test import Client\n"
        "from django.conf import settings\n"
        "settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ['testserver']\n"
        "r = Client(raise_request_exception=False).get(%r, **%r)\n"
        "print(json.dumps({'statut': r.status_code, 'location': r.headers.get('Location', '')}))\n" % (chemin, entetes)
    )
    base = {"DJANGO_SETTINGS_MODULE": "src.settings"}
    fait = lancer(code, {**base, **(extra or {})})
    if fait.returncode != 0:
        raise AssertionError(fait.stderr[-500:])
    return json.loads(fait.stdout.strip().splitlines()[-1])


class HoteAutoriseTests(unittest.TestCase):
    """ASVS V14 / Host Header Injection : un joker annule la liste blanche des hôtes."""

    def test_a_wildcard_allowed_host_is_refused_in_production(self):
        for valeur in ("*", "exemple.test,*", " * "):
            with self.subTest(valeur=valeur):
                with self.assertRaises(AssertionError) as erreur:
                    lire_reglages(["ALLOWED_HOSTS"], {"DJANGO_ALLOWED_HOSTS": valeur})
                self.assertIn("DJANGO_ALLOWED_HOSTS", str(erreur.exception))

    def test_an_empty_or_missing_allow_list_and_dotted_wildcards_are_refused_in_production(self):
        """Une seule règle de validation des hôtes, stricte : liste vide (ou variable absente), `*` et `*.` finaux refusés."""
        sans_hotes = {k: v for k, v in PROD.items() if k != "DJANGO_ALLOWED_HOSTS"}
        for extra, produit in (({"DJANGO_ALLOWED_HOSTS": ""}, None), ({"DJANGO_ALLOWED_HOSTS": " , "}, None), ({}, sans_hotes),
                               ({"DJANGO_ALLOWED_HOSTS": "exemple.test,.*"}, None), ({"DJANGO_ALLOWED_HOSTS": "api.*"}, None)):
            with self.subTest(extra=extra, sans_variable=produit is not None):
                code = "from django.conf import settings; settings.ALLOWED_HOSTS"
                fait = lancer(code, {"DJANGO_SETTINGS_MODULE": "src.settings", **extra}, produit)
                self.assertNotEqual(fait.returncode, 0)
                self.assertIn("DJANGO_ALLOWED_HOSTS", fait.stderr)

    def test_a_wildcard_is_still_accepted_in_development(self):
        conf = lire_reglages(["ALLOWED_HOSTS"], {"DJANGO_DEBUG": "true", "DJANGO_ALLOWED_HOSTS": "*"})
        self.assertEqual(conf["ALLOWED_HOSTS"], ["*"])

    def test_the_allow_list_is_the_one_from_the_environment_and_nothing_more(self):
        conf = lire_reglages(["ALLOWED_HOSTS", "USE_X_FORWARDED_HOST"], {"DJANGO_ALLOWED_HOSTS": "a.exemple.test, b.exemple.test"})
        self.assertEqual(conf["ALLOWED_HOSTS"], ["a.exemple.test", "b.exemple.test"])
        self.assertFalse(conf["USE_X_FORWARDED_HOST"], "X-Forwarded-Host ne doit jamais choisir l'hôte")

    def test_a_forged_host_header_is_rejected_by_the_real_stack(self):
        self.assertEqual(reponse_http("/", HTTP_HOST="pirate.invalide")["statut"], 400)

    def test_a_forged_x_forwarded_host_does_not_change_the_accepted_host(self):
        resultat = reponse_http("/", HTTP_HOST="pirate.invalide", HTTP_X_FORWARDED_HOST="exemple.test")
        self.assertEqual(resultat["statut"], 400)


class ProxyDeConfianceTests(unittest.TestCase):
    def test_a_forged_forwarded_proto_does_not_turn_http_into_https_without_a_trusted_proxy(self):
        resultat = reponse_http("/", HTTP_HOST="exemple.test", HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(resultat["statut"], 301)
        self.assertTrue(resultat["location"].startswith("https://exemple.test"))

    def test_with_a_trusted_proxy_the_forwarded_proto_is_honoured_and_plain_http_is_still_redirected(self):
        extra = {"DJANGO_BEHIND_TLS_PROXY": "true"}
        self.assertEqual(reponse_http("/", extra, HTTP_HOST="exemple.test")["statut"], 301)
        self.assertNotEqual(reponse_http("/", extra, HTTP_HOST="exemple.test", HTTP_X_FORWARDED_PROTO="https")["statut"], 301)

    def test_the_health_probe_stays_reachable_over_plain_http(self):
        self.assertEqual(reponse_http("/healthz/", HTTP_HOST="exemple.test")["statut"], 200)


class DurcissementNavigateurTests(unittest.TestCase):
    NOMS = ("DEBUG", "SESSION_COOKIE_SECURE", "SESSION_COOKIE_HTTPONLY", "SESSION_COOKIE_SAMESITE", "CSRF_COOKIE_SECURE",
            "CSRF_COOKIE_SAMESITE", "SECURE_SSL_REDIRECT", "SECURE_CONTENT_TYPE_NOSNIFF", "X_FRAME_OPTIONS", "SECURE_REFERRER_POLICY",
            "SECURE_CROSS_ORIGIN_OPENER_POLICY")

    def test_production_cookies_and_headers_are_hardened(self):
        conf = lire_reglages(self.NOMS)
        self.assertFalse(conf["DEBUG"])
        for nom in ("SESSION_COOKIE_SECURE", "SESSION_COOKIE_HTTPONLY", "CSRF_COOKIE_SECURE", "SECURE_SSL_REDIRECT", "SECURE_CONTENT_TYPE_NOSNIFF"):
            self.assertIs(conf[nom], True, nom)
        self.assertIn(conf["SESSION_COOKIE_SAMESITE"], ("Lax", "Strict"))
        self.assertIn(conf["CSRF_COOKIE_SAMESITE"], ("Lax", "Strict"))
        self.assertEqual(conf["X_FRAME_OPTIONS"], "DENY")
        self.assertIn(conf["SECURE_REFERRER_POLICY"], ("same-origin", "strict-origin-when-cross-origin", "strict-origin", "no-referrer"))
        self.assertEqual(conf["SECURE_CROSS_ORIGIN_OPENER_POLICY"], "same-origin")

    def test_the_default_secure_ssl_redirect_cannot_be_dropped_by_a_typo(self):
        with self.assertRaises(AssertionError):
            lire_reglages(["SECURE_SSL_REDIRECT"], {"DJANGO_SSL_REDIRECT": "non"})


class HstsProgressifTests(unittest.TestCase):
    """La durée de HSTS est une décision humaine : rien n'est activé par défaut, les paliers sont acceptés, les erreurs irréversibles refusées."""
    NOMS = ("SECURE_HSTS_SECONDS", "SECURE_HSTS_INCLUDE_SUBDOMAINS", "SECURE_HSTS_PRELOAD")

    def test_hsts_is_off_by_default(self):
        self.assertEqual(lire_reglages(self.NOMS)["SECURE_HSTS_SECONDS"], 0)

    def test_the_progressive_steps_are_accepted_without_subdomains_nor_preload(self):
        for secondes in (300, 86400, 15768000):
            with self.subTest(secondes=secondes):
                conf = lire_reglages(self.NOMS, {"DJANGO_HSTS_SECONDS": str(secondes)})
                self.assertEqual(conf["SECURE_HSTS_SECONDS"], secondes)
                self.assertFalse(conf["SECURE_HSTS_INCLUDE_SUBDOMAINS"] or conf["SECURE_HSTS_PRELOAD"])

    def test_a_negative_duration_is_refused(self):
        with self.assertRaises(AssertionError) as erreur:
            lire_reglages(self.NOMS, {"DJANGO_HSTS_SECONDS": "-1"})
        self.assertIn("DJANGO_HSTS_SECONDS", str(erreur.exception))

    def test_preload_is_refused_without_the_conditions_of_the_browser_list(self):
        """La liste de préchargement est quasi irréversible : durée d'un an au moins ET sous-domaines, sinon refus au démarrage."""
        cas = (
            {"DJANGO_HSTS_SECONDS": "3600", "DJANGO_HSTS_INCLUDE_SUBDOMAINS": "true", "DJANGO_HSTS_PRELOAD": "true"},
            {"DJANGO_HSTS_SECONDS": str(UN_AN), "DJANGO_HSTS_PRELOAD": "true"},
            {"DJANGO_HSTS_SECONDS": "0", "DJANGO_HSTS_PRELOAD": "true"},
        )
        for extra in cas:
            with self.subTest(extra=extra):
                with self.assertRaises(AssertionError) as erreur:
                    lire_reglages(self.NOMS, extra)
                self.assertIn("DJANGO_HSTS_PRELOAD", str(erreur.exception))

    def test_preload_is_accepted_once_every_condition_is_met(self):
        conf = lire_reglages(self.NOMS, {"DJANGO_HSTS_SECONDS": str(UN_AN), "DJANGO_HSTS_INCLUDE_SUBDOMAINS": "true", "DJANGO_HSTS_PRELOAD": "true"})
        self.assertTrue(conf["SECURE_HSTS_PRELOAD"])

    def test_the_hsts_header_is_really_sent_once_a_duration_is_set(self):
        code = ("import django; django.setup()\nfrom django.http import HttpResponse\nfrom django.middleware.security import SecurityMiddleware\n"
                "from django.test import RequestFactory\n"
                "r = SecurityMiddleware(lambda q: HttpResponse('x'))(RequestFactory().get('/', secure=True, HTTP_HOST='exemple.test'))\n"
                "print(r.headers.get('Strict-Transport-Security', ''))\n")
        base = {"DJANGO_SETTINGS_MODULE": "src.settings"}
        fait = lancer(code, {**base, "DJANGO_HSTS_SECONDS": "300"})
        self.assertEqual(fait.stdout.strip(), "max-age=300", fait.stderr[-300:])


class VerificationDeDeploiementTests(unittest.TestCase):
    """`check --deploy` sur la configuration du serveur de recette : seul l'avertissement décidé (HSTS) subsiste."""
    DECIDES = {"security.W004"}

    def avertissements(self, extra=None):
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), **PROD, "DJANGO_BEHIND_TLS_PROXY": "true",
               "DJANGO_REDIS_URL": f"redis://:{secrets.token_urlsafe(12)}@cache.exemple.test:6379/0", "DJANGO_HSTS_SECONDS": "0", **(extra or {})}
        fait = subprocess.run([sys.executable, "manage.py", "check", "--deploy"], env=env, cwd=ROOT, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
        self.assertEqual(fait.returncode, 0, fait.stderr[-500:])
        return set(re.findall(r"\((\w+\.[WEC]\d+)\)", fait.stdout + fait.stderr))

    def test_only_the_pending_hsts_decision_remains(self):
        self.assertEqual(self.avertissements(), self.DECIDES)

    def test_with_a_one_year_hsts_nothing_remains(self):
        self.assertEqual(self.avertissements({"DJANGO_HSTS_SECONDS": str(UN_AN), "DJANGO_HSTS_INCLUDE_SUBDOMAINS": "true", "DJANGO_HSTS_PRELOAD": "true"}), set())


# ---------------------------------------------------------------------------------------------------------------------
# Contrat statique du kit de déploiement
# ---------------------------------------------------------------------------------------------------------------------
CADDYFILES = {"local": ROOT / "deploy" / "local" / "Caddyfile", "demo": ROOT / "deploy" / "demo" / "Caddyfile"}
COMPOSE = (ROOT / "deploy" / "local" / "docker-compose.yml").read_text(encoding="utf-8")
CHEMINS_SENSIBLES = ("/.env", "/.env.local", "/deploy/local/.env", "/.git/config", "/.git/HEAD", "/.github/workflows/ci.yml", "/.gitignore",
                     "/db.sqlite3", "/backup/abad.dump", "/sauvegardes/abad-2026.dump.enc", "/abad.sql", "/abad.bak",
                     "/reports/coverage.xml", "/coverage.data", "/htmlcov/index.html", "/docker-compose.yml", "/Dockerfile",
                     "/Caddyfile", "/requirements.txt", "/pyproject.toml", "/uv.lock", "/src/settings.py", "/manage.py",
                     "/private_media/bail.pdf", "/.venv/bin/python", "/docs/transformation/04_SECURITY_ASSESSMENT.md", "/.ENV", "/%2eenv", "/.git/")
CHEMINS_PUBLICS = ("/", "/static/css/xxl.css", "/XXL-IMMO/accueil", "/connexion/", "/healthz/", "/media/logo.png", "/environnement/", "/gitane/",
                   "/media/documents/rapport-2026.log", "/media/export.sql", "/media/cle.key", "/media/archive.gz", "/static/vendor/lib.js.gz")


def bloc_caddy(texte, ouverture):
    """Le contenu d'un bloc `ouverture { ... }` (accolades équilibrées), ou None."""
    debut = texte.find(ouverture)
    if debut < 0:
        return None
    profondeur, i = 0, texte.index("{", debut)
    for j in range(i, len(texte)):
        profondeur += {"{": 1, "}": -1}.get(texte[j], 0)
        if profondeur == 0:
            return texte[i + 1:j]
    return None


def refus_au_proxy(texte):
    """Fonction `url -> bool` qui reproduit les deux matchers de refus : chemins et noms sensibles, puis extensions sensibles hors /media/ et /static/."""
    m = re.search(r"(?m)^\s*@sensibles\s+path_regexp\s+(?:\w+\s+)?(\S.*?)\s*$", texte)
    bloc = bloc_caddy(texte, "@extensions_sensibles") or ""
    e = re.search(r"(?m)^\s*path_regexp\s+(?:\w+\s+)?(\S.*?)\s*$", bloc)
    exemptes = re.search(r"(?m)^\s*not\s+path\s+(.+?)\s*$", bloc)
    if not (m and e and exemptes):
        return None
    chemins, extensions = re.compile(m.group(1)), re.compile(e.group(1))
    prefixes = tuple(p.rstrip("*") for p in exemptes.group(1).split())
    return lambda url: bool(chemins.search(url)) or (bool(extensions.search(url)) and not url.startswith(prefixes))


class CaddyfileTests(unittest.TestCase):
    def test_both_caddyfiles_refuse_every_sensitive_path_and_serve_the_normal_ones(self):
        for nom, chemin in CADDYFILES.items():
            texte = chemin.read_text(encoding="utf-8")
            motif = refus_au_proxy(texte)
            self.assertIsNotNone(motif, f"{nom} : matchers @sensibles et @extensions_sensibles (avec `not path` pour /media/ et /static/) absents")
            for url in CHEMINS_SENSIBLES:
                with self.subTest(caddy=nom, url=url):
                    self.assertTrue(motif(url), f"{url} devrait être refusé")
            for url in CHEMINS_PUBLICS:
                with self.subTest(caddy=nom, public=url):
                    self.assertFalse(motif(url), f"{url} ne doit pas être refusé")

    def test_the_sensitive_matcher_answers_404_before_anything_reaches_the_application(self):
        for nom, chemin in CADDYFILES.items():
            texte = chemin.read_text(encoding="utf-8")
            with self.subTest(caddy=nom):
                for matcher in ("handle @sensibles", "handle @extensions_sensibles"):
                    refus = bloc_caddy(texte, matcher)
                    self.assertIsNotNone(refus, f"{matcher} absent")
                    self.assertIn("respond 404", refus)
                    self.assertNotIn("reverse_proxy", refus)
                    self.assertLess(texte.index(matcher), texte.index("reverse_proxy"))

    def test_the_request_body_is_capped_at_the_proxy_above_the_largest_legitimate_upload(self):
        reglage = (ROOT / "src" / "settings.py").read_text(encoding="utf-8")
        taille_ged = int(re.search(r"GED_TAILLE_MAX_OCTETS\s*=\s*(\d+)\s*\*\s*1024\s*\*\s*1024", reglage).group(1)) * 1024 * 1024
        for nom, chemin in CADDYFILES.items():
            with self.subTest(caddy=nom):
                corps = bloc_caddy(chemin.read_text(encoding="utf-8"), "request_body")
                self.assertIsNotNone(corps, "request_body { max_size } absent")
                m = re.search(r"max_size\s+(\d+)\s*(MB|MiB)\b", corps)
                self.assertIsNotNone(m, corps)
                octets = int(m.group(1)) * 1024 * 1024
                self.assertGreater(octets, taille_ged, "le plafond du proxy bloquerait un dépôt légitime")
                self.assertLessEqual(octets, 4 * taille_ged, "plafond trop large : il ne protège plus rien")

    def test_security_headers_are_added_at_the_proxy_and_the_server_banner_removed(self):
        from src.middleware_en_tetes import PERMISSIONS_POLICY
        for nom, chemin in CADDYFILES.items():
            texte = chemin.read_text(encoding="utf-8")
            entetes = bloc_caddy(texte, "header {") or ""
            with self.subTest(caddy=nom):
                self.assertRegex(entetes, r"(?m)^\s*X-Content-Type-Options\s+nosniff")
                self.assertRegex(entetes, r"(?m)^\s*X-Frame-Options\s+DENY")
                self.assertIn(f'Permissions-Policy "{PERMISSIONS_POLICY}"', entetes)
                self.assertRegex(entetes, r"(?m)^\s*Referrer-Policy\s+")
                self.assertRegex(entetes, r"(?m)^\s*-Server\b")

    def test_the_proxy_never_trusts_forwarded_headers_sent_by_the_client(self):
        for nom, chemin in CADDYFILES.items():
            texte = chemin.read_text(encoding="utf-8")
            with self.subTest(caddy=nom):
                self.assertNotIn("trusted_proxies", texte, "Caddy doit réécrire X-Forwarded-*, pas les relayer")
                self.assertNotRegex(texte, r"header_up\s+-?X-Forwarded")

    def test_hsts_is_not_activated_in_the_proxy_it_belongs_to_the_pending_decision(self):
        for nom, chemin in CADDYFILES.items():
            actif = [ligne for ligne in chemin.read_text(encoding="utf-8").splitlines() if not ligne.lstrip().startswith("#")]
            with self.subTest(caddy=nom):
                self.assertFalse(any("Strict-Transport-Security" in ligne for ligne in actif))

    def test_the_proxy_does_not_write_raw_access_logs_that_would_carry_path_tokens(self):
        """SEC-06 : les jetons du chemin sont masqués dans les journaux de l'application ; un journal d'accès Caddy brut les réécrirait."""
        for nom, chemin in CADDYFILES.items():
            actif = "\n".join(ligne for ligne in chemin.read_text(encoding="utf-8").splitlines() if not ligne.lstrip().startswith("#"))
            with self.subTest(caddy=nom):
                self.assertIsNone(re.search(r"(?m)^\s*log\b", actif))

    def test_the_admin_api_of_the_proxy_is_disabled(self):
        for nom, chemin in CADDYFILES.items():
            options = bloc_caddy(chemin.read_text(encoding="utf-8").lstrip(), "{") or ""
            with self.subTest(caddy=nom):
                self.assertRegex(options, r"(?m)^\s*admin\s+off\s*$")


def service(nom):
    bloc = re.search(rf"(?ms)^  {nom}:\n(.*?)(?=^  \w[\w-]*:\n|^volumes:|\Z)", COMPOSE)
    assert bloc, f"service {nom} introuvable"
    return bloc.group(1)


def reseaux(nom):
    m = re.search(r"networks:\s*\[([^\]]*)\]", service(nom))
    return {r.strip() for r in m.group(1).split(",")} if m else set()


class ConteneursTests(unittest.TestCase):
    SERVICES = ("db", "cache", "app", "init", "proxy")

    def test_every_service_drops_all_capabilities_and_forbids_privilege_gain(self):
        for nom in self.SERVICES:
            with self.subTest(service=nom):
                self.assertRegex(service(nom), r"cap_drop:\s*\[ALL\]")
                self.assertIn("no-new-privileges:true", service(nom))

    def test_no_service_is_privileged_and_none_adds_more_than_it_needs(self):
        self.assertNotIn("privileged", COMPOSE)
        self.assertNotRegex(COMPOSE, r"network_mode:\s*host")
        for nom in ("app", "init"):
            self.assertNotIn("cap_add", service(nom), nom)
        # Redis : l'entrée de l'image (root) change le propriétaire de /data puis bascule vers `redis` : exactement ces trois capacités.
        self.assertRegex(service("cache"), r"cap_add:\s*\[CHOWN, SETGID, SETUID\]")
        self.assertRegex(service("proxy"), r"cap_add:\s*\[NET_BIND_SERVICE\]")
        self.assertNotRegex(service("db"), r"cap_add:.*(SYS_ADMIN|NET_ADMIN|SYS_PTRACE)")

    def test_redis_is_started_directly_so_that_the_image_entrypoint_drops_to_the_redis_user(self):
        """L'entrée de l'image ne bascule vers `redis` que si le premier argument est `redis-server` : `sh -c` la contourne (Redis en root sans pouvoir écrire dans /data)."""
        commande = re.search(r"(?m)^    command:\s*(\[.*\])\s*$", service("cache"))
        self.assertIsNotNone(commande, "commande de Redis introuvable")
        self.assertRegex(commande.group(1), r'^\["redis-server"')
        for nom in ("app", "cache", "proxy", "db"):
            self.assertNotRegex(service(nom), r'(?m)^    (command|entrypoint):.*"(sh|bash)",\s*"-c"', f"{nom} : `sh -c` contourne l'entrée de l'image")
        self.assertNotIn("$$REDIS_PASSWORD\"", commande.group(1), "sans shell, `$$VAR` ne serait pas remplacé")
        self.assertIn("${REDIS_PASSWORD}", commande.group(1))

    def test_redis_keeps_exactly_the_capabilities_the_image_entrypoint_needs(self):
        """CHOWN (rendre /data à `redis`), SETUID et SETGID (abaisser les privilèges) : la liste exacte, ni plus ni moins.

        Risque connu NON PROUVÉ (Docker arrêté) : sans DAC_READ_SEARCH, le parcours de /data par l'entrée pourrait échouer au second démarrage.
        Ne PAS ajouter de capacité sans l'erreur observée : procédure et correction de repli dans docs/ops/REDIS_DEMARRAGE.md.
        """
        capacites = re.search(r"cap_add:\s*\[([^\]]*)\]", service("cache")).group(1)
        self.assertEqual(sorted(c.strip() for c in capacites.split(",")), ["CHOWN", "SETGID", "SETUID"])
        procedure = (ROOT / "docs" / "ops" / "REDIS_DEMARRAGE.md").read_text(encoding="utf-8")
        self.assertIn("À EXÉCUTER AVANT RECETTE", procedure)
        self.assertIn("DAC_READ_SEARCH", procedure)
        self.assertIn("SECOND démarrage", procedure)

    def test_the_stateless_services_have_a_read_only_filesystem_with_tmpfs_for_scratch_space(self):
        for nom in ("app", "init", "proxy", "db"):
            with self.subTest(service=nom):
                self.assertRegex(service(nom), r"(?m)^    read_only:\s*true")
                self.assertIn("tmpfs:", service(nom))

    def test_the_application_image_runs_as_a_dedicated_non_root_user_and_does_not_own_its_code(self):
        docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertRegex(docker, r"(?m)^USER\s+abad\s*$")
        self.assertRegex(docker, r"useradd\s+--system\s+--uid\s+10001")
        self.assertNotRegex(docker, r"chown\s+-R\s+abad:abad\s+/app\s")
        self.assertNotIn("chown -R abad:abad /app ", docker)

    def test_the_data_services_sit_on_an_internal_network_without_outbound_access(self):
        for nom in ("db", "cache"):
            with self.subTest(service=nom):
                self.assertEqual(reseaux(nom), {"donnees"})
        self.assertRegex(COMPOSE, r"(?ms)^networks:\n(?:.*\n)*?  donnees:\n    internal:\s*true")

    def test_the_proxy_cannot_reach_the_data_services(self):
        self.assertTrue(reseaux("proxy").isdisjoint({"donnees"}))
        self.assertTrue({"interne", "donnees"} <= reseaux("app"))
        self.assertEqual(reseaux("init") & {"interne"}, set(), "l'initialisation n'a besoin que de la base")

    def test_only_the_proxy_publishes_a_port_and_the_private_storage_volume_is_not_shared_with_it(self):
        self.assertEqual(COMPOSE.count("ports:"), 1)
        self.assertNotIn("app-data", service("proxy"))
        self.assertNotIn("expose:", COMPOSE)

    def test_the_runtime_application_never_receives_the_owner_credentials(self):
        app = service("app")
        for interdit in ("POSTGRES_OWNER", "DATABASE_URL_OWNER"):
            self.assertNotIn(interdit, app)

    def test_every_service_rotates_its_container_logs(self):
        for nom in self.SERVICES:
            with self.subTest(service=nom):
                bloc = service(nom)
                self.assertIn("logging: *journalisation", bloc)
        self.assertRegex(COMPOSE, r"x-journalisation:\s*&journalisation\s*\n\s+driver:\s*json-file\s*\n\s+options:\s*\n\s+max-size:\s*\"?\d+m\"?\s*\n\s+max-file:\s*\"?\d+\"?")

    def test_hsts_is_driven_by_the_environment_and_defaults_to_the_pending_decision(self):
        self.assertIn('DJANGO_HSTS_SECONDS: ${DJANGO_HSTS_SECONDS:-0}', service("app"))
        self.assertNotIn("DJANGO_HSTS_PRELOAD", COMPOSE, "préchargement : irréversible, seulement après validation humaine")
        self.assertNotIn("DJANGO_HSTS_INCLUDE_SUBDOMAINS", COMPOSE)


class ContexteDeConstructionTests(unittest.TestCase):
    def lignes(self):
        return {l.strip() for l in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}

    def test_secrets_reports_backups_and_deployment_files_stay_out_of_the_image(self):
        lignes = self.lignes()
        for attendu in (".git", ".env", ".env.*", "**/.env", "reports", "*.dump", "*.dump.enc", "*.sql.gz", "*.pem", "*.key", "deploy", "htmlcov",
                        ".coverage", "*.sqlite3", "tests", "docs", "XXL-Lockimmo_Security"):
            self.assertIn(attendu, lignes, f"{attendu} absent de .dockerignore")

    def test_the_image_copies_no_file_that_the_runtime_needs_from_an_ignored_folder(self):
        # `scripts/` (healthcheck, init) et les dépôts d'application doivent rester copiés : on ne les ignore pas.
        for necessaire in ("scripts", "src", "core", "static", "templates", "manage.py"):
            self.assertNotIn(necessaire, self.lignes())


class ContenuMixteTests(unittest.TestCase):
    """Aucune ressource chargée en http:// par les gabarits et feuilles de style (les espaces de noms XML w3.org ne sont pas des chargements)."""

    def test_no_template_or_static_asset_loads_a_resource_over_plain_http(self):
        motif = re.compile(r"""(?:src|href|action|poster|data)\s*=\s*["']http://|url\(\s*["']?http://|@import\s+["']?http://""", re.IGNORECASE)
        trouves = []
        for dossier in ("templates", "static"):
            for chemin in (ROOT / dossier).rglob("*"):
                if chemin.suffix in (".html", ".css", ".js") and chemin.is_file():
                    for numero, ligne in enumerate(chemin.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                        if motif.search(ligne):
                            trouves.append(f"{chemin.relative_to(ROOT)}:{numero}")
        self.assertEqual(trouves, [])


if __name__ == "__main__":
    unittest.main()
