"""Corrections issues d'une relecture indépendante (Django, sécurité, accessibilité) de la Phase 6.

Chaque test décrit un défaut VÉRIFIÉ dans le code avant d'être corrigé. Les constats non retenus ou reportés sont listés
dans docs/IMPLEMENTATION_STATUS.md.
"""
import datetime
import re
from decimal import Decimal
from html.parser import HTMLParser
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail
from django.db.models import ProtectedError
from django.db.models.query import QuerySet
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_locative.forms import MONTANT_MAXIMUM
from md_locative.loyers import generer_echeances
from md_locative.models import (EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat,
                                FICHE_PROPRIETAIRE_locat, RelanceLoyer)

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
D = datetime.date
SELECT_FOR_UPDATE = QuerySet.select_for_update


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")        # gérante
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")              # collaborateur
        Membre.objects.filter(user=self.bob).update(organisation=self.alice.membre.organisation, role=Role.COLLABORATEUR)
        self.camille = FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name="Camille Martin", email="camille@exemple.test")
        self.dina = FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name="Dina Roux")
        self.sci = FICHE_PROPRIETAIRE_locat.objects.create(user=self.alice, name="SCI Test", email="sci@exemple.test")

    def as_user(self, user):
        self.client.force_login(user)
        return self.client

    def lease(self, reference="BAIL-A", start=None, end=None, **extra):
        return FICHE_CONTRAT_BAIL_locat.objects.create(
            user=self.alice, designation=reference, locataire=self.camille, proprietaire=self.sci,
            date_debut=start or TODAY - 100 * DAY, date_fin=end or TODAY + 200 * DAY, loyer_mensuel=Decimal("600"),
            charges_mensuelles=Decimal("50"), adresse_du_bien="12 rue de l'Exemple", **extra)

    def late(self, bail=None, numero=1, offset=-20):
        return EcheanceLoyer.objects.create(
            user=self.alice, bail=bail or self.lease(), numero=numero, date_echeance=TODAY + offset * DAY,
            montant=Decimal("650"), loyer=Decimal("600"), charges=Decimal("50"))

    def draft(self, echeance=None, **extra):
        values = {"user": self.alice, "echeance": echeance or self.late(), "niveau": 1, "objet": "Objet", "corps": "Corps"}
        values.update(extra)
        return RelanceLoyer.objects.create(**values)


# --------------------------------------------------------------------------------------------------------------------
# Sécurité : adresse IP de la piste d'audit derrière le proxy du kit de déploiement
# --------------------------------------------------------------------------------------------------------------------
class AuditAddressBehindProxyTests(Base):
    def address(self, **meta):
        from audit.services import record
        request = RequestFactory().get("/", **meta)
        return record(Action.CONNEXION, request=request, user=self.alice).adresse_ip

    def test_without_the_proxy_setting_a_forged_forwarding_header_is_ignored(self):
        self.assertEqual(self.address(REMOTE_ADDR="198.51.100.1", HTTP_X_FORWARDED_FOR="203.0.113.9"), "198.51.100.1")

    @override_settings(BEHIND_TLS_PROXY=True)
    def test_behind_the_proxy_the_last_forwarded_address_is_the_client_seen_by_the_proxy(self):
        self.assertEqual(self.address(REMOTE_ADDR="10.0.0.2", HTTP_X_FORWARDED_FOR="203.0.113.9"), "203.0.113.9")

    @override_settings(BEHIND_TLS_PROXY=True)
    def test_an_address_forged_by_the_client_sits_to_the_left_and_is_ignored(self):
        self.assertEqual(self.address(REMOTE_ADDR="10.0.0.2", HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.9"), "203.0.113.9")

    @override_settings(BEHIND_TLS_PROXY=True)
    def test_spaces_and_ipv6_are_handled(self):
        self.assertEqual(self.address(REMOTE_ADDR="10.0.0.2", HTTP_X_FORWARDED_FOR="203.0.113.9 ,  2001:db8::1 "), "2001:db8::1")

    @override_settings(BEHIND_TLS_PROXY=True)
    def test_a_garbage_or_missing_header_falls_back_to_the_connection_address(self):
        self.assertEqual(self.address(REMOTE_ADDR="10.0.0.2", HTTP_X_FORWARDED_FOR="pas-une-ip"), "10.0.0.2")
        self.assertEqual(self.address(REMOTE_ADDR="10.0.0.2", HTTP_X_FORWARDED_FOR=""), "10.0.0.2")
        self.assertEqual(self.address(REMOTE_ADDR="10.0.0.2"), "10.0.0.2")

    def test_the_setting_follows_the_deployment_variable(self):
        import os
        import subprocess
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        base = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(root), "DJANGO_DEBUG": "true"}
        read = "import src.settings as s; print(s.BEHIND_TLS_PROXY)"
        for value, expected in (("true", "True"), ("false", "False"), (None, "False")):
            env = dict(base, **({"DJANGO_BEHIND_TLS_PROXY": value} if value else {}))
            done = subprocess.run([sys.executable, "-c", read], env=env, cwd=root, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
            self.assertEqual(done.stdout.strip(), expected, done.stderr[-300:])


# --------------------------------------------------------------------------------------------------------------------
# Django : bornes des dates et des montants (erreurs 500 atteignables, débordement PostgreSQL)
# --------------------------------------------------------------------------------------------------------------------
class BailBoundsTests(Base):
    def data(self, **override):
        data = {"designation": "BAIL-NEW", "nature": "habitation", "locataire": self.camille.pk, "adresse_du_bien": "3 avenue du Test",
                "date_debut": TODAY.isoformat(), "date_fin": (TODAY + 365 * DAY).isoformat(), "loyer_mensuel": "700.00",
                "charges_mensuelles": "50.00", "depot_garantie": "700.00"}
        data.update(override)
        return data

    def refused(self, **override):
        page = self.as_user(self.alice).post(reverse("add_bail"), self.data(**override))
        self.assertEqual(page.status_code, 200, override)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists(), override)
        return page

    def test_dates_at_the_limit_of_the_calendar_give_a_form_error_not_a_500(self):
        self.refused(date_debut="9999-12-31", date_fin="9999-12-31")
        self.refused(date_debut="9999-12-31", date_fin="")

    def test_a_lease_longer_than_the_limit_is_still_refused_by_subtraction(self):
        far = (TODAY + 40 * 366 * DAY).isoformat()
        self.refused(date_fin=far)

    def test_negative_amounts_are_refused_with_the_right_message(self):
        for field in ("loyer_mensuel", "charges_mensuelles", "depot_garantie"):
            with self.subTest(field=field):
                page = self.refused(**{field: "-1"})
                self.assertContains(page, "négati")
                self.assertNotContains(page, "déjà cette référence")

    def test_an_amount_above_the_ceiling_is_refused_and_the_ceiling_itself_is_accepted(self):
        for field in ("loyer_mensuel", "charges_mensuelles", "depot_garantie"):
            with self.subTest(field=field):
                self.refused(**{field: str(MONTANT_MAXIMUM + Decimal("0.01"))})
        response = self.as_user(self.alice).post(reverse("add_bail"), self.data(
            loyer_mensuel=str(MONTANT_MAXIMUM), charges_mensuelles=str(MONTANT_MAXIMUM), depot_garantie=str(MONTANT_MAXIMUM)))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(EcheanceLoyer.objects.first().montant, MONTANT_MAXIMUM * 2, "la somme tient dans la colonne")

    def test_a_lease_without_any_amount_due_is_refused(self):
        page = self.refused(loyer_mensuel="0", charges_mensuelles="0")
        self.assertContains(page, "nuls")

    def test_charges_only_are_allowed(self):
        self.assertEqual(self.as_user(self.alice).post(reverse("add_bail"), self.data(loyer_mensuel="0", charges_mensuelles="80")).status_code, 302)


# --------------------------------------------------------------------------------------------------------------------
# Django : génération de l'échéancier robuste (collision de dates, concurrence, erreur d'écriture)
# --------------------------------------------------------------------------------------------------------------------
class GenerationRobustnessTests(Base):
    def test_moving_the_start_date_earlier_never_collides_with_existing_dates(self):
        bail = self.lease(start=D(2026, 1, 15), end=D(2026, 12, 31))
        generer_echeances(bail, aujourd_hui=D(2026, 1, 1))
        FICHE_CONTRAT_BAIL_locat.objects.filter(pk=bail.pk).update(date_debut=D(2025, 12, 15), date_fin=D(2027, 3, 31))
        bail.refresh_from_db()
        response = self.as_user(self.alice).post(reverse("completer_echeancier", args=[bail.pk]))
        self.assertEqual(response.status_code, 302)
        dates = list(bail.echeances_loyer.values_list("date_echeance", flat=True))
        self.assertEqual(len(dates), len(set(dates)), "une date ne peut pas figurer deux fois")

    def test_the_generation_itself_tolerates_a_start_date_moved_onto_existing_dates(self):
        """Sans passer par la vue (qui intercepte l'erreur) : la fonction ne doit pas lever et ne doit créer aucun doublon."""
        bail = self.lease(start=D(2026, 1, 15), end=D(2026, 12, 31))
        generer_echeances(bail, aujourd_hui=D(2026, 1, 1))
        FICHE_CONTRAT_BAIL_locat.objects.filter(pk=bail.pk).update(date_debut=D(2025, 12, 15), date_fin=D(2027, 3, 31))
        bail.refresh_from_db()
        avant = bail.echeances_loyer.count()
        created = generer_echeances(bail, aujourd_hui=D(2026, 1, 1))
        dates = list(bail.echeances_loyer.values_list("date_echeance", flat=True))
        self.assertEqual(created, len(dates) - avant, "le compte renvoyé est celui des lignes réellement ajoutées")
        self.assertEqual(len(dates), len(set(dates)))
        self.assertGreater(len(dates), 12, "les mois qui prolongent l'échéancier ont bien été ajoutés")

    def test_a_concurrent_creation_of_the_same_month_does_not_break_the_generation(self):
        bail = self.lease(start=D(2026, 1, 15), end=D(2026, 3, 31))
        real = EcheanceLoyer.objects.bulk_create

        def racing(objs, **kwargs):
            EcheanceLoyer.objects.create(user=self.alice, bail=bail, numero=1, date_echeance=D(2026, 1, 15),
                                         montant=Decimal("650"), loyer=Decimal("600"), charges=Decimal("50"))
            return real(objs, **kwargs)

        with mock.patch.object(EcheanceLoyer.objects, "bulk_create", side_effect=racing):
            created = generer_echeances(bail, aujourd_hui=D(2026, 1, 1))
        self.assertEqual(bail.echeances_loyer.count(), 3)
        self.assertEqual(created, 3, "le compte rend l'évolution réelle de l'échéancier (la ligne d'une requête concurrente comprise)")

    def test_an_unexpected_write_error_in_the_complete_action_is_explained_not_a_500(self):
        from django.db import IntegrityError
        bail = self.lease()
        with mock.patch("md_locative.views.generer_echeances", side_effect=IntegrityError("boom")):
            response = self.as_user(self.alice).post(reverse("completer_echeancier", args=[bail.pk]), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "pas pu être générées")
        self.assertNotContains(response, "boom")

    def test_a_failure_while_generating_after_creation_keeps_the_lease_and_says_so(self):
        from django.db import DataError
        data = {"designation": "BAIL-X", "nature": "habitation", "locataire": self.camille.pk, "adresse_du_bien": "x",
                "date_debut": TODAY.isoformat(), "date_fin": (TODAY + 100 * DAY).isoformat(), "loyer_mensuel": "700",
                "charges_mensuelles": "0", "depot_garantie": "0"}
        with mock.patch("md_locative.views.generer_echeances", side_effect=DataError("boom")):
            response = self.as_user(self.alice).post(reverse("add_bail"), data, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.filter(designation="BAIL-X").exists())
        self.assertContains(response, "Ajouter les mois manquants")


# --------------------------------------------------------------------------------------------------------------------
# Django / sécurité : envoi par e-mail d'une relance, un seul envoi, sous verrou, loyer toujours en retard
# --------------------------------------------------------------------------------------------------------------------
@override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
class EmailSendingUnderLockTests(Base):
    def setUp(self):
        super().setUp()
        self.echeance = self.late()
        self.reminder = self.draft(self.echeance, objet="Objet", corps="Corps")
        self.url = reverse("envoyer_relance_email", args=[self.reminder.pk])

    def test_the_row_is_locked_while_the_mail_goes_out(self):
        with mock.patch.object(QuerySet, "select_for_update", autospec=True, side_effect=SELECT_FOR_UPDATE) as spy:
            self.as_user(self.alice).post(self.url)
        self.assertTrue(spy.called, "le verrou doit être pris avant l'envoi")
        self.assertEqual(len(mail.outbox), 1)

    def test_a_reminder_already_sent_by_someone_else_is_not_sent_again(self):
        """Le contrôle relit la ligne sous verrou : une relance marquée envoyée entre l'ouverture de la page et le clic reste unique."""
        RelanceLoyer.objects.filter(pk=self.reminder.pk).update(statut="envoyee", mode_envoi="manuel", date_envoi=TODAY)
        response = self.as_user(self.alice).post(self.url, follow=True)
        self.assertEqual(len(mail.outbox), 0)
        self.assertNotContains(response, "Relance envoyée par e-mail")

    def test_a_month_settled_since_the_draft_was_made_is_not_chased_by_e_mail(self):
        EcheanceLoyer.objects.filter(pk=self.echeance.pk).update(montant_regle=Decimal("650"), date_dernier_reglement=TODAY)
        response = self.as_user(self.alice).post(self.url, follow=True)
        self.assertEqual(len(mail.outbox), 0)
        self.assertContains(response, "plus en retard")
        self.assertEqual(RelanceLoyer.objects.get().statut, "brouillon")

    def test_marking_it_sent_by_hand_stays_possible_after_the_payment_because_it_records_a_fact(self):
        EcheanceLoyer.objects.filter(pk=self.echeance.pk).update(montant_regle=Decimal("650"), date_dernier_reglement=TODAY)
        self.as_user(self.alice).post(reverse("marquer_relance_envoyee", args=[self.reminder.pk]))
        self.assertEqual(RelanceLoyer.objects.get().statut, "envoyee")

    def test_a_failed_send_releases_the_draft_and_is_audited(self):
        with mock.patch("md_locative.relances.EmailMessage.send", side_effect=OSError("réseau")):
            response = self.as_user(self.alice).post(self.url, follow=True)
        self.assertContains(response, "pas pu être envoyée")
        self.assertEqual(RelanceLoyer.objects.get().statut, "brouillon")
        self.assertTrue(AuditEvent.objects.filter(action=Action.RELANCE_LOYER, resultat="echec").exists())


# --------------------------------------------------------------------------------------------------------------------
# Django : suppression d'un bail, contrôles sous verrou et course interceptée
# --------------------------------------------------------------------------------------------------------------------
class LeaseDeletionRaceTests(Base):
    def test_the_checks_and_the_deletion_run_under_a_lock_on_the_lease(self):
        bail = self.lease()
        with mock.patch.object(QuerySet, "select_for_update", autospec=True, side_effect=SELECT_FOR_UPDATE) as spy:
            self.as_user(self.alice).post(reverse("supprimer_bail", args=[bail.pk]))
        self.assertTrue(spy.called)
        self.assertFalse(FICHE_CONTRAT_BAIL_locat.objects.exists())

    def test_a_reminder_created_after_the_check_gives_a_message_not_a_500(self):
        echeance = self.late()
        self.draft(echeance)
        with mock.patch("md_locative.views._relances_du_bail", return_value=0):
            response = self.as_user(self.alice).post(reverse("supprimer_bail", args=[echeance.bail_id]), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "relance")
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.filter(pk=echeance.bail_id).exists())
        self.assertTrue(EcheanceLoyer.objects.filter(pk=echeance.pk).exists(), "rien n'est perdu : la transaction est annulée")

    def test_the_protection_still_exists_at_the_database_level(self):
        echeance = self.late()
        self.draft(echeance)
        with self.assertRaises(ProtectedError):
            echeance.delete()


# --------------------------------------------------------------------------------------------------------------------
# Accessibilité (WCAG 2.2 AA) : défauts vérifiés dans les gabarits
# --------------------------------------------------------------------------------------------------------------------
class Elements(HTMLParser):
    """Relève les liens et boutons (nom accessible et texte visible), les régions défilantes et la pile des fieldsets."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.controls, self.scrollers, self.checkbox_groups = [], [], []
        self._stack, self._fieldsets, self._legend = [], [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("a", "button"):
            self._stack.append({"label": a.get("aria-label", ""), "text": "", "tag": tag})
        elif tag == "div" and "tableau-defilant" in (a.get("class") or "").split():
            self.scrollers.append(a)
        elif tag == "fieldset":
            self._fieldsets.append({"legend": ""})
        elif tag == "legend" and self._fieldsets:
            self._legend = self._fieldsets[-1]
        elif tag == "input" and a.get("name") == "colocataires":
            self.checkbox_groups.append(dict(self._fieldsets[-1]) if self._fieldsets else None)

    def handle_data(self, data):
        for item in self._stack:
            item["text"] += data
        if self._legend is not None:
            self._legend["legend"] += data

    def handle_endtag(self, tag):
        if tag in ("a", "button") and self._stack:
            item = self._stack.pop()
            item["text"] = " ".join(item["text"].split())
            self.controls.append(item)
        elif tag == "fieldset" and self._fieldsets:
            self._fieldsets.pop()
        elif tag == "legend":
            self._legend = None


def elements(html):
    parser = Elements()
    parser.feed(html)
    return parser


class AccessibilityTests(Base):
    def setUp(self):
        super().setUp()
        self.bail = self.lease()
        generer_echeances(self.bail, aujourd_hui=TODAY)
        self.settled = self.bail.echeances_loyer.order_by("numero").first()
        EcheanceLoyer.objects.filter(pk=self.settled.pk).update(montant_regle=self.settled.montant, date_dernier_reglement=TODAY)
        self.late_a = self.late(self.lease("BAIL-B"), numero=1, offset=-30)
        self.late_b = self.late(self.lease("BAIL-C"), numero=1, offset=-10)
        self.draft(self.late_b)

    def page(self, name, *args):
        return self.as_user(self.alice).get(reverse(name, args=args)).content.decode()

    def pages(self):
        return {"locataires": self.page("liste_locataires"), "baux": self.page("liste_baux"),
                "loyers": self.page("liste_loyers", self.bail.pk), "relances": self.page("liste_relances")}

    def test_every_accessible_name_contains_the_visible_text(self):
        """WCAG 2.5.3 : la commande vocale « cliquer <texte visible> » doit marcher."""
        checked = 0
        for name, html in self.pages().items():
            for control in elements(html).controls:
                if control["label"] and control["text"]:
                    checked += 1
                    with self.subTest(page=name, label=control["label"]):
                        self.assertIn(control["text"].lower(), control["label"].lower())
        self.assertGreater(checked, 8, "trop peu de commandes vérifiées : le test ne prouverait rien")

    def test_the_receipt_link_name_starts_with_its_visible_text(self):
        labels = [c["label"] for c in elements(self.page("liste_loyers", self.bail.pk)).controls if c["text"] == "Quittance (PDF)"]
        self.assertEqual(len(labels), 1)
        self.assertTrue(labels[0].startswith("Quittance (PDF)"))

    def test_every_scrollable_table_is_a_named_focusable_region(self):
        for name, html in self.pages().items():
            scrollers = elements(html).scrollers
            self.assertTrue(scrollers, f"{name} : aucun conteneur défilant trouvé")
            for scroller in scrollers:
                with self.subTest(page=name):
                    self.assertEqual(scroller.get("tabindex"), "0")
                    self.assertEqual(scroller.get("role"), "region")
                    self.assertTrue((scroller.get("aria-label") or "").strip())

    def test_the_reminder_actions_have_distinct_names_from_one_row_to_the_next(self):
        names = [c["label"] or c["text"] for c in elements(self.page("liste_relances")).controls
                 if "relance" in (c["label"] or c["text"]).lower() and ("Préparer" in c["text"] or "Modifier" in c["text"] or "Voir" in c["text"])]
        self.assertGreaterEqual(len(names), 2)
        self.assertEqual(len(names), len(set(names)), f"noms identiques : {names}")

    def test_the_co_tenants_checkboxes_are_a_labelled_group(self):
        html = self.page("add_bail")
        groups = elements(html).checkbox_groups
        self.assertTrue(groups and all(g is not None for g in groups), "les cases doivent être dans un fieldset")
        self.assertTrue(all("Colocataires" in g["legend"] for g in groups))

    def test_a_single_checkbox_keeps_its_own_label(self):
        from django import forms

        class Form(forms.Form):
            accord = forms.BooleanField(label="J'accepte", required=False)
        html = render_to_string("champ_formulaire.html", {"field": Form()["accord"]})
        self.assertIn('class="case-label"', html)
        self.assertNotIn("<fieldset", html)

    def test_help_text_is_linked_to_its_field_and_stays_linked_when_there_is_an_error(self):
        from django import forms

        class Form(forms.Form):
            numero = forms.IntegerField(label="Numéro", help_text="Chiffres seulement.")
        plain = render_to_string("champ_formulaire.html", {"field": Form()["numero"]})
        self.assertRegex(plain, r'<input[^>]*aria-describedby="aide-numero"')
        self.assertIn('id="aide-numero"', plain, "la référence ne doit pas être orpheline")
        broken = render_to_string("champ_formulaire.html", {"field": Form({"numero": "abc"})["numero"]})
        match = re.search(r'<input[^>]*aria-describedby="([^"]+)"', broken)
        self.assertIsNotNone(match)
        self.assertEqual(set(match.group(1).split()), {"aide-numero", "erreur-numero"})
        self.assertIn('id="aide-numero"', broken)
        self.assertIn('id="erreur-numero"', broken)

    def test_the_reminder_page_title_names_the_lease(self):
        reminder = RelanceLoyer.objects.get()
        html = self.as_user(self.alice).get(reverse("modifier_relance", args=[reminder.pk])).content.decode()
        self.assertRegex(html, r"<title>[^<]*BAIL-C[^<]*</title>")

    def test_the_team_page_marks_its_own_link_as_current_and_not_the_account_link(self):
        html = self.page("equipe_membres")
        team_link = re.search(r'<a[^>]*href="[^"]*equipe/?"[^>]*>(?:<svg\b[^>]*>.*?</svg>)?\s*<span class="lien-menu__texte">Équipe</span>', html, re.S)
        self.assertIsNotNone(team_link)
        self.assertIn('aria-current="page"', team_link.group(0))
        account = re.search(r'<a[^>]*href="[^"]*compte[^"]*"[^>]*>(?:<svg\b[^>]*>.*?</svg>)?\s*<span class="lien-menu__texte">Mon compte</span>', html, re.S)
        self.assertIsNotNone(account)
        self.assertNotIn("aria-current", account.group(0))