"""Corrections issues de la relecture de mon propre correctif (831d52f) et de l'audit d'accessibilité des parcours principaux.

Chaque constat a été vérifié dans le code avant d'être corrigé (voir docs/IMPLEMENTATION_STATUS.md).
"""
import datetime
import re
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.db import OperationalError, connection
from django.db.models.query import QuerySet
from django.template.loader import render_to_string
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from audit.models import Action, AuditEvent
from core.invitations import inviter
from core.models import Membre, Role
from md_locative.models import (EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat, RelanceLoyer)
from md_locative import views
from md_reg.models import FICHE_PROJET_MANDAT
from tests.factories import make

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
SELECT_FOR_UPDATE = QuerySet.select_for_update
ORIGINAL_FETCH_ALL = QuerySet._fetch_all


def watch_locks(events, before=None):
    """Note chaque requête `select_for_update` au moment où elle est EXÉCUTÉE (appeler `select_for_update()` sans évaluer le résultat ne verrouille rien)."""
    def spy(queryset):
        if queryset.query.select_for_update and queryset._result_cache is None:
            if before:
                before(queryset.model)
            events.append(("verrou", queryset.model))
        return ORIGINAL_FETCH_ALL(queryset)
    return mock.patch.object(QuerySet, "_fetch_all", autospec=True, side_effect=spy)
ROOT = Path(__file__).resolve().parent.parent


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")        # gérante
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")              # collaborateur
        Membre.objects.filter(user=self.bob).update(organisation=self.alice.membre.organisation, role=Role.COLLABORATEUR)
        self.camille = FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name="Camille Martin", email="camille@exemple.test")

    def as_user(self, user):
        self.client.force_login(user)
        return self.client

    def lease(self, reference="BAIL-A"):
        return FICHE_CONTRAT_BAIL_locat.objects.create(
            user=self.alice, designation=reference, locataire=self.camille, date_debut=TODAY - 100 * DAY,
            date_fin=TODAY + 200 * DAY, loyer_mensuel=Decimal("600"), charges_mensuelles=Decimal("50"))

    def late(self, bail=None):
        return EcheanceLoyer.objects.create(
            user=self.alice, bail=bail or self.lease(), numero=1, date_echeance=TODAY - 20 * DAY,
            montant=Decimal("650"), loyer=Decimal("600"), charges=Decimal("50"))


# --------------------------------------------------------------------------------------------------------------------
# Relecture de mon correctif : verrous, délai d'envoi, panne après envoi
# --------------------------------------------------------------------------------------------------------------------
class LeaseDeletionLocksTheRentsTests(Base):
    def test_the_deletion_locks_the_rents_of_the_lease_not_only_the_lease_row(self):
        """Un règlement enregistré en parallèle verrouille l'échéance : la suppression doit prendre le même verrou avant de compter."""
        echeance = self.late()
        events = []
        real_count = views._reglements_du_bail

        def counting(bail):
            events.append("comptage des règlements")
            return real_count(bail)

        with watch_locks(events), mock.patch.object(views, "_reglements_du_bail", side_effect=counting):
            self.as_user(self.alice).post(reverse("supprimer_bail", args=[echeance.bail_id]))
        self.assertIn(("verrou", FICHE_CONTRAT_BAIL_locat), events)
        self.assertIn(("verrou", EcheanceLoyer), events, "le verrou doit être EXÉCUTÉ, pas seulement demandé")
        self.assertLess(events.index(("verrou", EcheanceLoyer)), events.index("comptage des règlements"),
                        "les échéances sont verrouillées AVANT de compter les règlements")


@override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
class SendingTests(Base):
    def setUp(self):
        super().setUp()
        self.reminder = RelanceLoyer.objects.create(user=self.alice, echeance=self.late(), niveau=1, objet="Objet", corps="Corps")
        self.url = reverse("envoyer_relance_email", args=[self.reminder.pk])

    def test_the_mail_server_has_a_timeout_so_a_silent_server_cannot_hold_the_lock_forever(self):
        self.assertTrue(settings.EMAIL_TIMEOUT and 1 <= settings.EMAIL_TIMEOUT <= 30, settings.EMAIL_TIMEOUT)

    def test_the_mail_really_goes_out_inside_the_transaction_that_holds_the_lock(self):
        """Le test est lui-même dans une transaction : on compare la profondeur des points de sauvegarde, pas `in_atomic_block`."""
        baseline = len(connection.savepoint_ids)
        depth = []

        def send(message, *args, **kwargs):
            depth.append(len(connection.savepoint_ids))
            return 1

        with mock.patch("md_locative.relances.EmailMessage.send", autospec=True, side_effect=send):
            self.as_user(self.alice).post(self.url)
        self.assertEqual(depth, [baseline + 1], "l'envoi doit se faire DANS la transaction de la vue, qui tient le verrou")

    def test_the_row_lock_is_taken_before_the_mail_goes_out(self):
        events = []

        def send(message, *args, **kwargs):
            events.append("envoi")
            return 1

        with watch_locks(events), mock.patch("md_locative.relances.EmailMessage.send", autospec=True, side_effect=send):
            self.as_user(self.alice).post(self.url)
        self.assertIn("envoi", events)
        self.assertLess(events.index(("verrou", RelanceLoyer)), events.index("envoi"))

    def test_a_reminder_marked_sent_after_the_page_was_read_but_before_the_lock_is_not_sent_again(self):
        """Lecture périmée : la ligne change ENTRE la première lecture de la vue et le verrou. Seule la relecture sous verrou le voit."""
        def mark_sent(model):
            if model is RelanceLoyer:
                RelanceLoyer.objects.filter(pk=self.reminder.pk).update(statut="envoyee", mode_envoi="manuel", date_envoi=TODAY)

        with watch_locks([], before=mark_sent):
            self.as_user(self.alice).post(self.url)
        self.assertEqual(len(mail.outbox), 0)

    def test_a_database_failure_after_the_mail_went_out_is_explained_and_audited_not_a_500(self):
        with mock.patch.object(RelanceLoyer, "save", side_effect=OperationalError("base indisponible")):
            response = self.as_user(self.alice).post(self.url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1, "le message est parti")
        self.assertContains(response, "marquez-la comme envoyée")
        self.assertNotContains(response, "indisponible")
        self.assertEqual(RelanceLoyer.objects.get().statut, "brouillon")
        self.assertTrue(AuditEvent.objects.filter(action=Action.RELANCE_LOYER, resultat="echec").exists())

    def test_the_refusal_for_a_settled_month_says_who_can_delete_the_draft(self):
        EcheanceLoyer.objects.update(montant_regle=Decimal("650"), date_dernier_reglement=TODAY)
        response = self.as_user(self.alice).post(self.url, follow=True)
        self.assertContains(response, "plus en retard")
        self.assertContains(response, "gérant")


class SelectMultipleTemplateTests(TestCase):
    def test_only_checkbox_groups_become_a_fieldset_a_multiple_select_keeps_its_label(self):
        from django import forms

        class Form(forms.Form):
            choix = forms.MultipleChoiceField(label="Choix", choices=[("a", "A"), ("b", "B")], widget=forms.SelectMultiple)
            cases = forms.MultipleChoiceField(label="Cases", choices=[("a", "A")], widget=forms.CheckboxSelectMultiple)
        select = render_to_string("champ_formulaire.html", {"field": Form()["choix"]})
        self.assertIn('<label for="id_choix">', select)
        self.assertNotIn("<fieldset", select)
        self.assertIn("<fieldset", render_to_string("champ_formulaire.html", {"field": Form()["cases"]}))


class DeploymentVariablesTests(TestCase):
    """Le conteneur applicatif ne reçoit plus tout le .env : il faut donc passer ce qu'il lui faut, avec des valeurs par défaut."""

    def compose(self):
        return (ROOT / "deploy" / "demo" / "docker-compose.yml").read_text(encoding="utf-8")

    def app_block(self):
        blocks = re.split(r"(?m)^  (?=[a-z_]+:\s*$)", self.compose())
        return next(b for b in blocks if b.split(":", 1)[0].strip() == "app")

    def test_every_boolean_and_numeric_option_has_a_default_so_a_missing_line_cannot_crash_the_startup(self):
        app = self.app_block()
        for name in ("DJANGO_DEBUG", "DJANGO_DEMO_MODE", "DJANGO_RENT_REMINDER_EMAIL", "DJANGO_BEHIND_TLS_PROXY",
                     "DJANGO_SSL_REDIRECT", "DJANGO_HSTS_INCLUDE_SUBDOMAINS", "DJANGO_HSTS_PRELOAD", "DJANGO_HSTS_SECONDS",
                     "DJANGO_LOG_LEVEL", "WEB_CONCURRENCY"):
            with self.subTest(name=name):
                self.assertRegex(app, rf"(?m)^\s+{name}:\s*\$\{{{name}:-[^}}]+\}}")

    def test_the_mail_and_security_options_the_settings_read_are_passed_through(self):
        app = self.app_block()
        for name in ("EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DJANGO_DEFAULT_FROM_EMAIL"):
            with self.subTest(name=name):
                self.assertRegex(app, rf"(?m)^\s+{name}:\s*\$\{{{name}")

    def test_the_template_documents_them_with_safe_values(self):
        template = (ROOT / "deploy" / "demo" / "env.example").read_text(encoding="utf-8")
        for line in ("DJANGO_SSL_REDIRECT=true", "DJANGO_HSTS_INCLUDE_SUBDOMAINS=false", "DJANGO_HSTS_PRELOAD=false",
                     "DJANGO_LOG_LEVEL=WARNING", "EMAIL_HOST_USER=", "EMAIL_HOST_PASSWORD=", "DJANGO_DEFAULT_FROM_EMAIL="):
            with self.subTest(line=line):
                self.assertRegex(template, rf"(?m)^{re.escape(line)}$")


# --------------------------------------------------------------------------------------------------------------------
# Accessibilité des pages de compte (connexion, réinitialisation, invitation, formulaire expiré)
# --------------------------------------------------------------------------------------------------------------------
class Tags(HTMLParser):
    """Relève les balises utiles : éléments avec leurs attributs, étiquettes, titres, liens et images."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def find(self, tag, **attrs):
        return [a for t, a in self.elements if t == tag and all(a.get(k) == v for k, v in attrs.items())]


def parse(html):
    parser = Tags()
    parser.feed(html)
    return parser


class LoginPageTests(TestCase):
    def setUp(self):
        self.html = Client().get(reverse("accounts_login")).content.decode()

    def test_the_fields_declare_their_purpose_so_a_password_manager_and_assistive_tools_can_fill_them(self):
        tags = parse(self.html)
        self.assertTrue(tags.find("input", name="email", autocomplete="username"))
        self.assertTrue(tags.find("input", name="password", autocomplete="current-password"))

    def test_there_is_a_main_landmark_and_a_working_skip_link(self):
        tags = parse(self.html)
        self.assertTrue(tags.find("main", id="contenu"))
        self.assertTrue(tags.find("a", href="#contenu"))

    def test_decorative_images_have_an_empty_alternative_and_icon_links_have_a_name(self):
        quatre = tuple((nom, f"https://www.{nom.lower()}.com/xxl-immo") for nom in ("Facebook", "Twitter", "LinkedIn", "Instagram"))
        with override_settings(RESEAUX_SOCIAUX=quatre):         # les profils viennent de l'environnement : on en configure quatre
            tags = parse(Client().get(reverse("accounts_login")).content.decode())
        for image in tags.find("img"):
            with self.subTest(src=image.get("src")):
                self.assertEqual(image.get("alt"), "", "image décorative : alternative vide")
        icon_links = [a for a in tags.find("a") if "link-icon" in (a.get("class") or "").split()]
        self.assertEqual(len(icon_links), 4)
        for link in icon_links:
            self.assertTrue((link.get("aria-label") or "").strip(), link)
        self.assertEqual(len({link["aria-label"] for link in icon_links}), 4, "quatre noms distincts")

    def test_an_error_is_tied_to_its_field(self):
        page = Client().post(reverse("accounts_login"), {"email": "", "password": ""}).content.decode()
        tags = parse(page)
        described = [a for a in tags.find("input") if a.get("aria-invalid") == "true"]
        self.assertTrue(described, "les champs en erreur sont marqués")
        for field in described:
            targets = (field.get("aria-describedby") or "").split()
            self.assertTrue(any(a.get("id") in targets and "erreur" in (a.get("class") or "").split() for _, a in tags.elements),
                            f"{field.get('name')} : message d'erreur introuvable")


class PasswordResetConfirmPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("zoe", "zoe@exemple.test", "ancien-mdp-123456")
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        self.page = Client().get(reverse("password_reset_confirm", args=[uid, token]), follow=True).content.decode()

    def test_both_password_fields_have_a_visible_label_and_the_right_autocomplete(self):
        tags = parse(self.page)
        ids = {a.get("id"): a for a in tags.find("input") if a.get("type") == "password"}
        self.assertEqual(len(ids), 2)
        for field_id, attrs in ids.items():
            with self.subTest(field=field_id):
                text = re.search(rf'<label[^>]*\bfor="{re.escape(field_id)}"[^>]*>([^<]*)(?:<span[^>]*>[^<]*</span>)?</label>', self.page)
                self.assertIsNotNone(text, "un libellé est associé au champ")
                self.assertTrue(text.group(1).strip(), "le libellé a un texte visible (un libellé vide ne nomme rien)")
                self.assertEqual(attrs.get("autocomplete"), "new-password")

    def test_the_page_has_a_level_one_heading_and_the_requirements(self):
        self.assertTrue(parse(self.page).find("h1"))
        self.assertIn("caractères", self.page, "les exigences du mot de passe sont annoncées avant la saisie")

    def test_decorative_images_are_hidden_from_assistive_tools(self):
        for image in parse(self.page).find("img"):
            self.assertEqual(image.get("alt"), "", image)

    def test_an_invalid_link_offers_a_way_to_ask_for_a_new_one(self):
        page = Client().get(reverse("password_reset_confirm", args=["xx", "invalide"]), follow=True).content.decode()
        self.assertTrue(parse(page).find("a", href=reverse("password_reset")))


class InvitationAcceptancePageTests(Base):
    def setUp(self):
        super().setUp()
        _, self.token = inviter(organisation=self.alice.membre.organisation, email="nouveau@exemple.test",
                                role=Role.COLLABORATEUR.value, invite_par=self.alice)
        self.url = reverse("equipe_accepter_invitation", args=[self.token])

    def test_the_fields_declare_their_purpose_and_the_password_rules_are_shown(self):
        page = Client().get(self.url).content.decode()
        tags = parse(page)
        self.assertTrue(tags.find("input", name="prenom", autocomplete="given-name"))
        self.assertTrue(tags.find("input", name="mot_de_passe", autocomplete="new-password"))
        self.assertTrue(tags.find("input", name="confirmation", autocomplete="new-password"))
        self.assertIn("8 caractères", page)

    def test_an_error_is_announced_named_and_tied_to_its_field(self):
        page = Client().post(self.url, {"prenom": "Nina", "mot_de_passe": "abc", "confirmation": "different"}).content.decode()
        tags = parse(page)
        invalid = [a for a in tags.find("input") if a.get("aria-invalid") == "true"]
        self.assertTrue(invalid)
        for field in invalid:
            targets = (field.get("aria-describedby") or "").split()
            self.assertTrue(any(a.get("id") in targets and "erreur" in (a.get("class") or "").split() for _, a in tags.elements),
                            f"{field.get('name')} : erreur introuvable")
        self.assertTrue(any(a.get("role") == "alert" and "data-resume-erreurs" in a for _, a in tags.elements), "le résumé des erreurs est annoncé")
        self.assertIn("erreur", page)

    def test_the_page_has_a_main_landmark(self):
        self.assertTrue(parse(Client().get(self.url).content.decode()).find("main", id="contenu"))


class ExpiredFormPageTests(TestCase):
    def test_the_page_shown_when_a_form_expired_explains_what_to_do_in_plain_french(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("accounts_login"), {"email": "x@exemple.test", "password": "x"})
        self.assertEqual(response.status_code, 403)
        html = response.content.decode()
        tags = parse(html)
        self.assertTrue(tags.find("html", lang="fr"))
        self.assertTrue(tags.find("h1"))
        self.assertTrue(tags.find("main"))
        self.assertTrue(tags.find("a", href=reverse("accounts_login")), "un lien pour recommencer")
        for leak in ("admin", "Forbidden", "CSRF", "Origin"):
            with self.subTest(leak=leak):
                self.assertNotIn(leak, html)
        self.assertRegex(html, r"<title>[^<]*(expir|session|formulaire)[^<]*</title>")


class TeamAndMandateNamesTests(Base):
    def test_each_team_action_names_its_member_and_starts_with_its_visible_text(self):
        carol = User.objects.create_user("carol", "carol@agence-a.fr")
        Membre.objects.filter(user=carol).update(organisation=self.alice.membre.organisation, role=Role.COLLABORATEUR)
        page = self.as_user(self.alice).get(reverse("equipe_membres")).content.decode()
        labels = re.findall(r'<button[^>]*aria-label="([^"]+)"[^>]*>([^<]+)</button>', page)
        self.assertGreaterEqual(len(labels), 4)
        for label, visible in labels:
            with self.subTest(label=label):
                self.assertTrue(label.lower().startswith(visible.strip().lower()))
        names = [label for label, _ in labels]
        self.assertEqual(len(names), len(set(names)), "noms distincts d'un membre à l'autre")
        self.assertTrue(any("bob@agence-a.fr" in n for n in names) and any("carol@agence-a.fr" in n for n in names))

    def test_the_transform_link_of_a_draft_mandate_contains_its_visible_text(self):
        projet = make(FICHE_PROJET_MANDAT, self.alice)
        FICHE_PROJET_MANDAT.objects.filter(pk=projet.pk).update(is_mandat=False)
        page = self.as_user(self.alice).get(reverse("liste_projet_mandat")).content.decode()
        match = re.search(r'<a[^>]*aria-label="([^"]+)"[^>]*>Transformer en mandat</a>', page)
        self.assertIsNotNone(match, "lien « Transformer en mandat » introuvable")
        self.assertIn("transformer en mandat", match.group(1).lower())
