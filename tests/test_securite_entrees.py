"""SEC-06 / SEC-07 / SEC-09 : les entrées ne sont jamais exécutées (XSS, SQL), jamais crues (CSRF, validation, assignation en masse).

Quatre balayages sur TOUTES les routes (comme `test_balayage_inter_comptes`) : une route ajoutée demain est couverte sans que personne n'y pense.
- XSS : une charge est posée dans chaque champ texte de chaque objet d'Alice ; chaque page qu'Alice peut ouvrir doit la rendre ÉCHAPPÉE.
- SQL : des charges classiques dans `q`, `tri`, `sens`, `page`… ; la réponse ne change pas par rapport à un terme sans correspondance, aucune erreur serveur.
- CSRF : avec les contrôles CSRF ACTIFS (`enforce_csrf_checks`), tout POST sans jeton est refusé, sauf les deux exemptions justifiées ; une origine non autorisée est refusée
  même avec un jeton valide ; aucune requête GET ne modifie les données métier de son propriétaire.
- Validation : des valeurs hostiles dans chaque champ connu ne produisent aucune erreur serveur ; un champ interdit ajouté au POST reste sans effet.

Données entièrement fictives ; aucun secret.
"""
import html
import re
import shutil
import tempfile

from django.contrib.auth.models import User
from django.db import models, transaction
from django.db.models import CharField, Value
from django.db.models.functions import Cast, Concat
from django.template import Context, Template
from django.test import Client, TestCase, override_settings

from tests.test_balayage_inter_comptes import (INSCRIPTIONS_FERMEES, adresses_a_essayer, contenu_des_tables, preparer_donnees_d_alice, routes_a_parametres)

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="xxl-securite-entrees-")
FRAGMENTS_EXCLUS = ("admin", "logout", "deconnexion")      # l'administration (compte « staff »), la déconnexion (ferme la session du test)
CHARGE_LONGUE = "\"'><svg onload=alert(1)><script>alert(1)</script>"
CHARGE_COURTE = "\"><svg onload=alert(1)>"
BRUTE = re.compile(r"<svg onload=alert\(1\)>|<script>alert\(1\)</script>|\"\s*onfocus=|'\s*onfocus=")


def charge_brute(corps: str) -> bool:
    """Vrai si la page contient une charge NON échappée (balise ou rupture d'attribut)."""
    return bool(BRUTE.search(corps))


def poser_la_charge(modeles) -> tuple[int, list[str]]:
    """Remplace par la charge chaque champ texte libre de chaque ligne. Rend (nombre de champs touchés, échecs). Contourne `save()` à dessein."""
    touches, echecs = 0, []
    for modele in modeles:
        champs = {}
        for champ in modele._meta.concrete_fields:
            if champ.primary_key or champ.choices or champ.is_relation:
                continue
            if type(champ) not in (models.CharField, models.TextField):      # exclut Email, Slug, URL, FileField… : validés par nature
                continue
            if champ.max_length and champ.max_length < len(CHARGE_COURTE) + 4:
                continue
            charge = CHARGE_COURTE if champ.max_length and champ.max_length < len(CHARGE_LONGUE) + 4 else CHARGE_LONGUE
            # Suffixe = clé primaire : les contraintes d'unicité (par compte) restent satisfaites, la charge reste intacte devant.
            champs[champ.name] = Concat(Value(charge), Cast("pk", CharField()), output_field=CharField())
        if not champs:
            continue
        try:
            with transaction.atomic():
                modele._base_manager.update(**champs)
            touches += len(champs)
        except Exception as erreur:  # noqa: BLE001 - recensé, jamais tu
            echecs.append(f"{modele._meta.label}: {type(erreur).__name__}")
    return touches, echecs


class DetecteurTests(TestCase):
    """Le détecteur doit voir une charge non échappée, sinon un balayage vide passerait pour sûr."""

    def test_an_unescaped_payload_is_detected_and_an_escaped_one_is_not(self):
        brut = Template("<p>{{ x|safe }}</p>").render(Context({"x": CHARGE_LONGUE}))
        sur = Template("<p>{{ x }}</p>").render(Context({"x": CHARGE_LONGUE}))
        self.assertTrue(charge_brute(brut))
        self.assertFalse(charge_brute(sur))


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class BalayageEntreesTests(TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, TEST_MEDIA_ROOT, True)

    @classmethod
    def setUpTestData(cls):
        preparer_donnees_d_alice(cls)
        cls.avant = contenu_des_tables(cls.modeles)
        cls.routes_libres, _ = routes_a_parametres(sans_parametre=True)

    def adresses(self):
        """Toutes les pages qu'Alice peut demander : sans paramètre puis avec ses identifiants."""
        for adresse, _ in self.routes_libres:
            if not any(f in adresse for f in FRAGMENTS_EXCLUS):
                yield "/" + adresse
        for modele_d_adresse, parametres in self.routes:
            if any(f in modele_d_adresse for f in FRAGMENTS_EXCLUS):
                continue
            yield from adresses_a_essayer(modele_d_adresse, parametres, self.identifiants)

    def corps(self, reponse) -> str:
        return "" if getattr(reponse, "streaming", False) else reponse.content.decode("utf-8", "replace")

    # --- XSS ---------------------------------------------------------------------------------------------------------------

    def test_a_payload_stored_in_every_text_field_is_rendered_escaped_on_every_page(self):
        touches, echecs = poser_la_charge(self.modeles)
        self.assertGreater(touches, 100, "la charge doit être posée dans l'essentiel des champs texte")
        self.assertEqual(echecs, [])
        self.client.force_login(self.alice)
        vues, violations = 0, []
        for adresse in self.adresses():
            with transaction.atomic():
                reponse = self.client.get(adresse, follow=False)
                corps = self.corps(reponse)
                if "svg onload=alert(1)" in html.unescape(corps) and not charge_brute(corps):
                    vues += 1      # la charge est bien AFFICHÉE (échappée) quelque part : sinon le test serait vide
                if charge_brute(corps):
                    violations.append(f"GET {adresse} ({reponse.status_code})")
                transaction.set_rollback(True)
        self.assertGreater(vues, 15, "le détecteur doit voir la charge affichée (échappée) sur plusieurs pages")
        self.assertEqual(violations, [])

    # --- SQL : des charges classiques ne changent ni la réponse ni les données --------------------------------------------------

    CHARGES_SQL = ("' OR '1'='1", "\"; DROP TABLE auth_user; --", "%")
    PARAMETRES_SQL = ("q", "tri", "sens", "page", "jours", "bail", "fournisseur", "type", "statut", "niveau", "agence", "bien", "suite")

    def marqueurs_visibles(self, corps: str) -> frozenset:
        from tests.test_balayage_inter_comptes import MARQUEUR
        return frozenset(MARQUEUR.findall(corps))

    def test_sql_payloads_in_query_parameters_change_nothing(self):
        self.client.force_login(self.alice)
        violations, essais = [], 0
        for adresse in self.adresses():
            if adresse.lstrip("/") in INSCRIPTIONS_FERMEES or adresse.rstrip("/").endswith(("/2",)):
                continue      # inscriptions fermées volontairement (503) ; un seul identifiant par route suffit ici
            with transaction.atomic():
                neutre = self.client.get(adresse, {"q": "zzqqnomatch"}, follow=False)
                reference = (neutre.status_code, self.marqueurs_visibles(self.corps(neutre)))
                for parametre in self.PARAMETRES_SQL:
                    for charge in self.CHARGES_SQL:
                        essais += 1
                        reponse = self.client.get(adresse, {parametre: charge}, follow=False)
                        if reponse.status_code >= 500:
                            violations.append(f"GET {adresse}?{parametre}=… : {reponse.status_code}")
                            continue
                        if parametre == "q" and not getattr(reponse, "streaming", False):
                            vus = self.marqueurs_visibles(self.corps(reponse))
                            if vus - reference[1] and reponse.status_code == 200:
                                violations.append(f"GET {adresse}?q={charge!r} : lignes en plus {sorted(vus - reference[1])[:2]}")
                transaction.set_rollback(True)
        self.assertGreater(essais, 1500)
        self.assertEqual(violations, [])
        self.assertEqual(contenu_des_tables(self.modeles), self.avant)
        self.assertTrue(User.objects.filter(pk=self.alice.pk).exists(), "la table des comptes existe encore")

    # --- CSRF -----------------------------------------------------------------------------------------------------------------

    def test_a_get_never_modifies_the_business_data_of_its_owner(self):
        self.client.force_login(self.alice)
        violations = []
        for adresse in self.adresses():
            with transaction.atomic():
                self.client.get(adresse, follow=False)
                if contenu_des_tables(self.modeles) != self.avant:
                    violations.append(f"GET {adresse} : " + ", ".join(m for m, l in contenu_des_tables(self.modeles).items() if l != self.avant[m]))
                transaction.set_rollback(True)
        self.assertEqual(violations, [])

    def test_every_post_without_a_csrf_token_is_refused_except_the_two_justified_exemptions(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alice)
        acceptes = {"abonnements.views.paiement_notification", "identites.views.retour"}
        violations = []
        for adresse in self.adresses():
            if any(f in adresse for f in ("webhook",)):
                continue
            with transaction.atomic():
                reponse = client.post(adresse, {}, follow=False)
                transaction.set_rollback(True)
            if reponse.status_code not in (403, 405):      # 405 : supervision en lecture seule (healthz, readyz)
                from django.urls import Resolver404, resolve
                try:
                    vue = resolve(adresse).func
                except Resolver404:
                    continue      # adresse qui ne correspond à aucune route (convertisseur) : rien à protéger
                nom = f"{vue.__module__}.{vue.__name__}"
                if nom not in acceptes:
                    violations.append(f"POST {adresse} sans jeton : {reponse.status_code} ({nom})")
        self.assertEqual(violations, [])

    def test_the_csrf_exemptions_are_exactly_the_two_justified_ones(self):
        from django.urls import URLPattern, URLResolver, get_resolver
        trouvees = set()

        def parcourir(motifs):
            for motif in motifs:
                if isinstance(motif, URLResolver):
                    parcourir(motif.url_patterns)
                elif isinstance(motif, URLPattern) and getattr(motif.callback, "csrf_exempt", False):
                    trouvees.add(f"{motif.callback.__module__}.{motif.callback.__name__}")
        parcourir(get_resolver().url_patterns)
        self.assertEqual(trouvees, {"abonnements.views.paiement_notification", "identites.views.retour"})

    def test_a_valid_token_from_an_unauthorised_origin_is_refused(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alice)
        client.get("/")                       # pose le cookie CSRF
        jeton = client.cookies["csrftoken"].value
        from django.urls import reverse
        url = reverse("accounts_logout") if False else reverse("accounts_login")
        etrangere = client.post(url, {"csrfmiddlewaretoken": jeton}, HTTP_ORIGIN="https://evil.example")
        self.assertEqual(etrangere.status_code, 403)
        autre_site = client.post(url, {"csrfmiddlewaretoken": jeton}, HTTP_REFERER="https://evil.example/x", HTTP_ORIGIN="null")
        self.assertEqual(autre_site.status_code, 403)


# --- Validation serveur : valeurs hostiles et champs interdits -------------------------------------------------------------------

VALEURS_HOSTILES = ("abc", "-1", "9" * 40, "\x00", "<script>alert(1)</script>", "", "1e999", "2026-13-45", "NaN")
CLES_DE_VUES = ("code", "niveau", "cle", "nom", "permissions", "role_agence", "membre_id", "motif", "montant", "action", "valeur", "envoi",
                "l-motif", "version_cgu", "empreinte_cgu", "accepte_cgu", "suite", "cible", "confirmer", "reste_affiche", "cle_idempotence",
                "state", "user", "error", "password", "mot_de_passe", "email", "username")


def champs_connus() -> list[str]:
    """Tous les champs de tous les formulaires du projet, plus les clés lues directement dans `request.POST`."""
    import importlib
    import inspect
    import pkgutil

    from django import forms
    from django.apps import apps as registre
    from django.conf import settings
    noms = set(CLES_DE_VUES)
    for config in registre.get_app_configs():
        if not str(config.path).startswith(str(settings.BASE_DIR)) or ".venv" in str(config.path):
            continue
        for module in pkgutil.iter_modules([config.path]):
            if not module.name.startswith("form"):
                continue
            for _, classe in inspect.getmembers(importlib.import_module(f"{config.name}.{module.name}"), inspect.isclass):
                if issubclass(classe, forms.BaseForm):
                    noms.update(classe.base_fields)
    return sorted(noms)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class ValidationHostileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        preparer_donnees_d_alice(cls)
        cls.avant = contenu_des_tables(cls.modeles)
        cls.libres, _ = routes_a_parametres(sans_parametre=True)
        cls.champs = champs_connus()

    def adresses(self):
        for adresse, _ in self.libres:
            if not any(f in adresse for f in FRAGMENTS_EXCLUS) and adresse not in INSCRIPTIONS_FERMEES:
                yield "/" + adresse
        for modele_d_adresse, parametres in self.routes:
            if not any(f in modele_d_adresse for f in FRAGMENTS_EXCLUS):
                yield from adresses_a_essayer(modele_d_adresse, parametres, [1])

    def test_hostile_values_in_every_known_field_never_cause_a_server_error(self):
        self.assertGreater(len(self.champs), 150, "l'inventaire des champs doit couvrir les formulaires du projet")
        client = Client(raise_request_exception=False)
        client.force_login(self.alice)
        erreurs, atteintes = [], 0
        for adresse in self.adresses():
            for valeur in VALEURS_HOSTILES:
                with transaction.atomic():
                    reponse = client.post(adresse, {nom: valeur for nom in self.champs}, follow=False)
                    transaction.set_rollback(True)
                atteintes += reponse.status_code in (200, 302, 303, 400, 422)      # la vue a réellement lu le corps
                if reponse.status_code >= 500:
                    erreurs.append(f"POST {adresse} [{valeur[:12]!r}] : {reponse.status_code}")
                    break
        self.assertGreater(atteintes, 200, "le balayage doit atteindre les vues, pas seulement des refus 403/404")
        self.assertEqual(erreurs, [])

    def test_forbidden_fields_added_to_a_post_have_no_effect(self):
        """Assignation en masse : aucun champ privilégié (droits, rôle, propriétaire, agence) n'est pris du client, sur AUCUNE route."""
        from core.models import Membre, Organisation
        bob_agence = Organisation.objects.get(membres__user=self.bob)
        interdits = {"is_superuser": "on", "is_staff": "on", "is_active": "", "role": "gerant", "organisation": bob_agence.pk, "organisation_id": bob_agence.pk,
                     "user": self.bob.pk, "user_id": self.bob.pk, "owner_id": self.bob.pk, "statut": "paye", "prix": "0", "solde": "0",
                     "valide": "on", "validee_par": self.bob.pk}
        roles_avant = dict(Membre.objects.values_list("pk", "role"))
        client = Client(raise_request_exception=False)
        client.force_login(self.alice)
        violations = []
        for adresse in self.adresses():
            with transaction.atomic():
                client.post(adresse, {**{nom: "x" for nom in self.champs}, **interdits}, follow=False)
                if User.objects.filter(is_superuser=True).exists() or User.objects.filter(is_staff=True).exists():
                    violations.append(f"POST {adresse} : droits d'administration accordés")
                if {k: v for k, v in Membre.objects.values_list("pk", "role") if k in roles_avant} != roles_avant:
                    violations.append(f"POST {adresse} : rôle modifié")
                for modele in self.modeles:
                    for champ in modele._meta.concrete_fields:
                        if champ.is_relation and champ.related_model in (User, Organisation) and modele._meta.label not in ("core.Membre",):
                            cible = self.bob if champ.related_model is User else bob_agence
                            if modele._base_manager.filter(**{champ.name: cible}).exists():
                                violations.append(f"POST {adresse} : {modele._meta.label}.{champ.name} pointe vers un autre compte")
                transaction.set_rollback(True)
        self.assertEqual(violations, [])


# --- CSP : inventaire des violations réelles, pour passer un jour de « rapport seul » à « appliquée » -----------------------------------

GABARIT_ORPHELIN = "accounts/templates/accounts/reinitialisation-du-mot-de-passe.html"   # maquette Anima jamais servie (tests/test_acces_l3.py) : script, style et favicon externes
# Styles en ligne EXISTANTS et connus (fichier -> nombre). Liste FERMÉE : un de plus, ou un de moins, fait échouer le test.
STYLES_EN_LIGNE_CONNUS = {
    "profils/templates/profils/_progression.html": 1,       # largeur de la jauge, valeur calculée côté serveur
    "templates/code-messages/error.html": 1, "templates/code-messages/info.html": 1,
    "templates/code-messages/success.html": 1, "templates/code-messages/warning.html": 1,
    "templates/400.html": 1, "templates/500.html": 1,        # balise <style> : pages d'erreur autonomes
}


def gabarits_servis():
    from pathlib import Path

    from django.conf import settings
    racine = Path(settings.BASE_DIR)
    for chemin in sorted(racine.rglob("*.html")):
        relatif = chemin.relative_to(racine).as_posix()
        if relatif.startswith((".venv/", "XXL-LOCKIMMO_UI_Premium_V2/", "docs/", "design/", "tests/", "node_modules/", "media/")) or relatif == GABARIT_ORPHELIN:
            continue
        yield relatif, chemin.read_text(encoding="utf-8")


class InventaireCspTests(TestCase):
    """Rien dans les gabarits servis n'empêcherait `script-src 'self'` d'être APPLIQUÉE ; seuls les styles en ligne exigent encore 'unsafe-inline'."""

    def test_no_served_template_has_an_inline_script_an_event_handler_or_a_javascript_url(self):
        fautes = []
        for relatif, texte in gabarits_servis():
            if re.search(r"<script(?![^>]*\bsrc=)", texte, flags=re.I):
                fautes.append(f"{relatif} : script en ligne")
            if re.search(r"<[a-z][^>]*\son[a-z]+\s*=", texte, flags=re.I):
                fautes.append(f"{relatif} : gestionnaire d'évènement en ligne")
            if re.search(r"javascript:", texte, flags=re.I):
                fautes.append(f"{relatif} : URL javascript:")
        self.assertEqual(fautes, [])

    def test_no_served_template_loads_a_resource_from_another_origin(self):
        fautes = []
        for relatif, texte in gabarits_servis():
            for balise in re.findall(r"<(?:script|link|img|iframe|source|video|audio|embed|object)\b[^>]*>", texte, flags=re.I):
                if re.search(r"""(?:src|href|data)\s*=\s*["']?(?:https?:)?//""", balise, flags=re.I):
                    fautes.append(f"{relatif} : {balise[:80]}")
        self.assertEqual(fautes, [])

    def test_inline_styles_are_exactly_the_known_closed_list(self):
        trouves = {}
        for relatif, texte in gabarits_servis():
            nombre = len(re.findall(r"\sstyle\s*=\s*[\"']|<style\b", texte, flags=re.I))
            if nombre:
                trouves[relatif] = nombre
        self.assertEqual(trouves, STYLES_EN_LIGNE_CONNUS)

    def test_the_policy_stays_report_only_and_names_no_external_origin(self):
        from src.middleware_en_tetes import CSP_REPORT_ONLY
        self.assertNotRegex(CSP_REPORT_ONLY, r"https?:|\*|unsafe-eval")
        self.assertIn("script-src 'self';", CSP_REPORT_ONLY)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", CSP_REPORT_ONLY)
