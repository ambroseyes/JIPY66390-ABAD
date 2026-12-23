"""SEC-15 : API et services externes (redirections, requêtes sortantes, affectation de masse, CORS, tailles, exposition de données, agents, caches)
et SEC-04 : l'agence ou l'identifiant transmis par le navigateur n'est jamais cru sans vérification d'appartenance.

Données entièrement fictives. Les gardes de code source échouent quand un nouvel usage apparaît : il doit alors être examiné et classé ici.
"""
import re
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from core.agence_active import CLE_SESSION_AGENCE
from core.models import Membre
from tests.support_matrice_acces import connecter
from tests.test_balayage_inter_comptes import MARQUEUR, preparer_donnees_d_alice

RACINE = Path(settings.BASE_DIR)
TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="xxl-api-securite-")
DOSSIERS_EXCLUS = {".venv", "node_modules", "tests", "migrations", "scripts", "XXL-LOCKIMMO_UI_Premium_V2", "static", "media", "docs", "deploy", ".claude", "__pycache__"}


def sources_python():
    for chemin in RACINE.rglob("*.py"):
        if not (set(chemin.relative_to(RACINE).parts[:-1]) & DOSSIERS_EXCLUS):
            yield chemin.relative_to(RACINE).as_posix(), chemin.read_text(encoding="utf-8")


def usages(motif: str) -> set[str]:
    expression = re.compile(motif)
    return {nom for nom, texte in sources_python() if expression.search(texte)}


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class IdentifiantEtAgenceDuNavigateurTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, TEST_MEDIA_ROOT, True)

    @classmethod
    def setUpTestData(cls):
        preparer_donnees_d_alice(cls)
        cls.agence_a, cls.agence_b = cls.alice.membre.organisation, cls.bob.membre.organisation

    def test_choosing_an_agency_one_does_not_belong_to_is_a_404_and_changes_nothing(self):
        connecter(self.client, self.bob)
        self.assertEqual(self.client.post(reverse("mes_agences_choisir", args=[self.agence_a.pk])).status_code, 404)
        self.assertNotIn(CLE_SESSION_AGENCE, self.client.session)

    def test_a_forged_active_agency_in_the_session_is_ignored(self):
        connecter(self.client, self.bob)
        session = self.client.session
        session[CLE_SESSION_AGENCE] = self.agence_a.pk
        session.save()
        for nom in ("liste_locataires", "liste_baux", "liste_biens", "liste_proprietaires", "index_annones"):
            with self.subTest(page=nom):
                corps = self.client.get(reverse(nom)).content.decode()
                self.assertEqual(sorted(set(MARQUEUR.findall(corps)) & self.marqueurs), [])

    def test_an_agency_or_property_filter_of_another_agency_is_indistinguishable_from_a_missing_one(self):
        """Pas d'oracle d'existence : le message est le même pour une agence (ou un bien) d'autrui et pour un identifiant qui n'existe pas."""
        from md_locative.models import FICHE_BIEN_LOCATIVE_locat
        bien_a = FICHE_BIEN_LOCATIVE_locat.objects.filter(organisation=self.agence_a).first()
        absents = {"agence": 987654, "bien": 987654}
        etrangers = {"agence": self.agence_a.pk, "bien": bien_a.pk}
        for filtre in ("agence", "bien"):
            with self.subTest(filtre=filtre):
                connecter(self.client, self.bob)
                absent = self.client.get(reverse("tresorerie_previsionnelle"), {filtre: absents[filtre]})
                connecter(self.client, self.bob)
                etranger = self.client.get(reverse("tresorerie_previsionnelle"), {filtre: etrangers[filtre]})
                self.assertEqual(absent.context["erreur"], etranger.context["erreur"])
                self.assertIsNone(etranger.context["t"])

    def test_every_modelform_leaves_ownership_and_privilege_fields_out(self):
        """Affectation de masse : aucun formulaire ne lit l'agence, le propriétaire, le rôle ou un privilège dans la requête."""
        import importlib
        from django import forms
        for application in ("accounts", "comptes", "core", "identites", "profils", "abonnements", "md_reg", "md_finance", "md_locative", "md_conformite",
                            "md_cptable", "md_GED", "md_extranet", "md_etat_lieu", "md_travaux", "annonces"):
            for module in RACINE.joinpath(application).glob("forms*.py"):
                importlib.import_module(f"{application}.{module.stem}")

        def sous_classes(classe):
            for fille in classe.__subclasses__():
                yield fille
                yield from sous_classes(fille)

        interdits = {"user", "organisation", "role", "role_agence", "is_staff", "is_superuser", "is_active", "groups", "user_permissions", "password",
                     "jeton_hash", "revoque_le", "expire_le", "validee_par", "organisation_id", "user_id"}
        fautifs = []
        for formulaire in set(sous_classes(forms.ModelForm)):
            if not formulaire.__module__.startswith(tuple(m for m in ("accounts", "comptes", "core", "identites", "profils", "abonnements", "md_", "annonces"))):
                continue
            champs = set(formulaire.base_fields)
            if formulaire._meta.fields == "__all__" or (formulaire._meta.model is not None and formulaire._meta.fields is None and not formulaire._meta.exclude):
                fautifs.append(f"{formulaire.__module__}.{formulaire.__name__} : tous les champs du modèle")
            if champs & interdits - ({"password"} if formulaire.__module__ == "accounts.forms" else set()):   # l'inscription collecte le mot de passe, par conception
                fautifs.append(f"{formulaire.__module__}.{formulaire.__name__} : {sorted(champs & interdits)}")
        self.assertEqual(sorted(fautifs), [])

    def test_posted_ownership_fields_are_not_trusted_on_a_create_route(self):
        """Bob poste `user` et `organisation` d'Alice en créant une fiche : la fiche appartient à l'agence de Bob."""
        from md_locative.models import FICHE_LOCATAIRE_locat
        connecter(self.client, self.bob)
        avant = set(FICHE_LOCATAIRE_locat.objects.values_list("pk", flat=True))
        reponse = self.client.post(reverse("add_locataire"), {"name": "Locataire de test B", "email": "b-locataire@x.fr", "organisation": self.agence_a.pk,
                                                               "user": self.alice.pk, "organisation_id": self.agence_a.pk})
        self.assertIn(reponse.status_code, (200, 302))
        nouveaux = FICHE_LOCATAIRE_locat.objects.exclude(pk__in=avant)
        for fiche in nouveaux:
            self.assertEqual(fiche.organisation_id, self.agence_b.pk)
            self.assertEqual(fiche.user_id, self.bob.pk)


class RedirectionsOuvertesTests(TestCase):
    PAYLOADS = ("https://evil.example/", "//evil.example/", "///evil.example", "/\\evil.example", "\\\\evil.example", "http:evil.example", "javascript:alert(1)",
                "/\t/evil.example", "/\n/evil.example", "//%2f%2fevil.example", " //evil.example", "https:/\\evil.example", "data:text/html,x")

    def _destination_est_locale(self, reponse):
        cible = reponse.headers.get("Location", "")
        if not cible:
            return True
        controle = any(ord(c) < 32 for c in cible)       # un navigateur retire tabulations et retours : « /\t/evil » deviendrait « //evil »
        return cible.startswith("/") and not cible.startswith("//") and "\\" not in cible and not controle

    def test_login_next_never_redirects_off_site(self):
        utilisateur = User.objects.create_user("jean", "jean@x.fr", "Tr0ub4dor&3-fictif")
        for charge in self.PAYLOADS:
            with self.subTest(next=charge):
                self.client.logout()
                self.client.get(reverse("accounts_login"), {"next": charge})
                reponse = self.client.post(reverse("accounts_login"), {"email": "jean@x.fr", "password": "Tr0ub4dor&3-fictif"})
                self.assertTrue(self._destination_est_locale(reponse), reponse.headers.get("Location"))
        self.assertTrue(utilisateur.pk)

    def test_cgu_reacceptation_suite_never_redirects_off_site(self):
        utilisateur = User.objects.create_user("marie", "marie@x.fr")
        self.client.force_login(utilisateur)
        for charge in self.PAYLOADS:
            with self.subTest(suite=charge):
                reponse = self.client.get(reverse("reacceptation_cgu"), {"suite": charge})
                self.assertTrue(self._destination_est_locale(reponse), reponse.headers.get("Location"))
                reponse = self.client.post(reverse("reacceptation_cgu"), {"suite": charge})
                self.assertTrue(self._destination_est_locale(reponse), reponse.headers.get("Location"))

    def test_profile_next_and_mandate_suite_use_a_closed_list(self):
        from md_reg.views import SUITES_AUTORISEES
        self.assertTrue(all(valeur.startswith(("liste_", "add_", "index_")) or "/" not in valeur for valeur in SUITES_AUTORISEES.values()), SUITES_AUTORISEES)
        utilisateur = User.objects.create_user("paul", "paul@x.fr")
        self.client.force_login(utilisateur)
        for charge in self.PAYLOADS:
            with self.subTest(next=charge):
                reponse = self.client.post(reverse("profils_informations"), {"next": charge})
                self.assertTrue(self._destination_est_locale(reponse), reponse.headers.get("Location"))


class RequetesSortantesTests(SimpleTestCase):
    """SSRF : toute requête sortante est construite depuis des constantes de code ou de configuration, jamais depuis une donnée d'utilisateur."""

    # Les seuls modules qui ouvrent une connexion réseau sortante. Un module de plus échoue : l'examiner (liste d'autorisation de destinations) puis l'ajouter ici.
    APPELANTS_AUTORISES = {"identites/http.py"}

    def test_only_the_identity_http_module_opens_outbound_connections(self):
        trouves = usages(r"urllib\.request|\burlopen\(|\brequests\.(get|post|put|delete|request|Session)|\bhttpx\b|\baiohttp\b|http\.client|socket\.create_connection")
        self.assertEqual(sorted(trouves - self.APPELANTS_AUTORISES), [], "nouvel appel réseau sortant : liste d'autorisation de destinations à définir")

    def test_the_outbound_door_refuses_every_scheme_but_https(self):
        from identites.erreurs import ErreurFederation
        from identites.http import get_json, post_formulaire
        for url in ("http://accounts.google.com/", "file:///etc/passwd", "ftp://x/", "gopher://x/", "javascript:alert(1)"):
            with self.subTest(url=url):
                with self.assertRaises(ErreurFederation):
                    get_json(url)
                with self.assertRaises(ErreurFederation):
                    post_formulaire(url, {"a": "b"})

    def test_every_provider_endpoint_is_a_https_constant_of_the_code(self):
        from identites.fournisseurs.apple import Apple
        from identites.fournisseurs.google import Google
        from identites.fournisseurs.microsoft import Microsoft
        for classe in (Apple, Google, Microsoft):
            for nom in ("url_jwks",) + (() if classe is Microsoft else ("url_autorisation", "url_jeton")):
                self.assertTrue(getattr(classe, nom).startswith("https://"), f"{classe.__name__}.{nom}")

    def test_no_outbound_url_is_read_from_a_request(self):
        for nom, texte in sources_python():
            if nom.startswith("identites/"):
                continue
            self.assertNotRegex(texte, r"(urlopen|get_json|post_formulaire)\([^)]*request\.(GET|POST)", nom)


class CorsEtTaillesTests(TestCase):
    def test_no_cors_middleware_or_wildcard_origin_is_configured(self):
        self.assertFalse([m for m in settings.MIDDLEWARE if "cors" in m.lower()])
        self.assertNotIn("corsheaders", settings.INSTALLED_APPS)
        self.assertFalse(any(origine.strip() == "*" or "*" in origine for origine in settings.CSRF_TRUSTED_ORIGINS))
        self.assertFalse(getattr(settings, "CORS_ALLOW_ALL_ORIGINS", False))

    def test_no_response_grants_cross_origin_access(self):
        utilisateur = User.objects.create_user("cors", "cors@x.fr")
        self.client.force_login(utilisateur)
        for adresse in ("/XXL-IMMO/accueil", "/healthz/", "/readyz/", "/XXL-IMMO/md_locative/locataires/", "/"):
            for methode in ("get", "options"):
                reponse = getattr(self.client, methode)(adresse, HTTP_ORIGIN="https://evil.example", HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
                self.assertNotIn("Access-Control-Allow-Origin", reponse.headers, (methode, adresse))
                self.assertNotIn("Access-Control-Allow-Credentials", reponse.headers, (methode, adresse))

    def test_request_body_and_form_size_are_bounded(self):
        self.assertIsNotNone(settings.DATA_UPLOAD_MAX_MEMORY_SIZE)
        self.assertLessEqual(settings.DATA_UPLOAD_MAX_MEMORY_SIZE, 10 * 1024 * 1024)
        self.assertIsNotNone(settings.DATA_UPLOAD_MAX_NUMBER_FIELDS)
        self.assertLessEqual(settings.DATA_UPLOAD_MAX_NUMBER_FIELDS, 2000)

    def test_an_oversized_form_is_a_400_not_a_crash(self):
        utilisateur = User.objects.create_user("gros", "gros@x.fr")
        self.client.force_login(utilisateur)
        with override_settings(DATA_UPLOAD_MAX_NUMBER_FIELDS=10):
            reponse = self.client.post("/XXL-IMMO/md_locative/locataires/ajouter", {f"c{i}": "x" for i in range(50)})
        self.assertEqual(reponse.status_code, 400)

    def test_pagination_is_server_side_bounded_whatever_the_query(self):
        from core.pagination import LIGNES_PAR_PAGE, paginer
        requete = RequestFactory().get("/", {"page": "99999999999999999999", "par_page": "100000", "limit": "100000", "per_page": "100000"})
        page = paginer(requete, list(range(500)))
        self.assertLessEqual(len(page.object_list), LIGNES_PAR_PAGE)
        self.assertEqual(Paginator(range(500), LIGNES_PAR_PAGE).num_pages, 10)
        for valeur in ("-5", "0", "abc", "1e9", "9" * 40):
            self.assertLessEqual(len(paginer(RequestFactory().get("/", {"page": valeur}), list(range(500))).object_list), LIGNES_PAR_PAGE)

    def test_no_view_reads_the_page_size_from_the_request(self):
        for nom, texte in sources_python():
            self.assertNotRegex(texte, r"paginer\([^)]*request\.(GET|POST)", nom)
            self.assertNotRegex(texte, r"per_page\s*=\s*request\.", nom)


class ExpositionDeDonneesTests(TestCase):
    def test_supervision_endpoints_expose_status_only(self):
        for adresse in ("/healthz/", "/readyz/"):
            reponse = self.client.get(adresse)
            self.assertEqual(set(reponse.json()), {"status"}, adresse)

    def test_the_metrics_endpoint_is_closed_without_the_token(self):
        self.assertIn(self.client.get("/metrics/").status_code, (401, 403, 404))
        self.assertIn(self.client.get("/metrics/", HTTP_AUTHORIZATION="Bearer faux-jeton").status_code, (401, 403, 404))

    def test_the_payment_webhook_leaks_nothing_on_refusal(self):
        reponse = self.client.post("/paiements/inconnu/notification/", data=b"{}", content_type="application/json")
        self.assertLessEqual(set(reponse.json()), {"status"})

    def test_error_pages_do_not_reveal_internals(self):
        utilisateur = User.objects.create_user("erreur", "erreur@x.fr")
        self.client.force_login(utilisateur)
        corps = self.client.get("/XXL-IMMO/md_locative/locataires/999999/").content.decode()
        for indice in ("Traceback", "DoesNotExist", "django.db", "SELECT ", "/Users/", "settings.py"):
            self.assertNotIn(indice, corps)


class AgentsEtCachesTests(SimpleTestCase):
    """L'application n'embarque aucun assistant IA ni agent exécutant du code ou du SQL à la demande ; les caches ne contiennent aucune donnée d'agence."""

    SDK_IA = r"(?m)^\s*(import|from)\s+(anthropic|openai|langchain\w*|llama_index|google\.generativeai|mistralai|cohere|ollama|transformers)\b"

    def test_no_llm_sdk_is_imported_by_the_application(self):
        self.assertEqual(sorted(usages(self.SDK_IA)), [], "un assistant IA est introduit : il doit n'avoir que les droits de l'utilisateur, sans SQL libre (voir 19_API_SECURITY.md)")

    def test_no_arbitrary_sql_or_code_execution_in_the_application(self):
        fautifs = usages(r"\.raw\(|RawSQL\(|\.extra\(|\beval\(|\bexec\(|subprocess|os\.system|pickle\.loads|yaml\.load\(")
        # cursor.execute : requêtes constantes de supervision et noms de table issus du modèle (voir 04_SECURITY_ASSESSMENT.md, « Injection SQL »)
        # core/introspection_dossier.py : deux commandes `git` à arguments constants (aucune donnée d'utilisateur, aucun shell), pour le dossier de preuve.
        self.assertEqual(sorted(fautifs - {"core/introspection_dossier.py"}), [])

    def test_task_engine_actions_have_no_autonomous_handler(self):
        """Un « agent » du moteur de tâches ne fait aujourd'hui que SUGGÉRER : aucun gestionnaire n'exécute de code métier. Un gestionnaire ajouté doit être examiné
        (portée = l'agence de la tâche, droits de la personne qui valide) puis déclaré ici."""
        import django
        django.setup()
        from core.autonomie import actions_actuelles
        avec_gestionnaire = sorted(code for code, action in actions_actuelles().items() if action.handler is not None)
        self.assertEqual(avec_gestionnaire, [])

    def test_caches_hold_no_agency_data(self):
        """Seuls trois usages du cache existent : limitation de débit (clés hachées), clés publiques des fournisseurs, sessions. Un usage de plus échoue : sa clé
        doit porter le périmètre d'autorisation (agence ET droits) avant d'être ajoutée ici."""
        usages_cache = usages(r"\bcache\.(set|get|get_or_set|add|incr)\(|cache_page|cache_control\(|@cached\b|lru_cache|functools\.cache\b")
        attendus = {"accounts/utility/login_throttle.py", "identites/jeton.py", "identites/limitation.py"}
        self.assertEqual(sorted(usages_cache - attendus), [])
