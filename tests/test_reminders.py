"""P6.5 : relances de loyers impayés. Brouillon généré, modifié par une personne, puis marqué envoyé ou envoyé par e-mail.

Hypothèses de départ (aucun entretien client, aucune validation juridique) : deux niveaux seulement (rappel amiable, second
rappel 7 jours au moins après l'envoi du premier) ; aucun texte ne parle de mise en demeure, d'huissier ou de poursuites
(c'est un acte légal que cette application ne fabrique pas) ; l'envoi réel par e-mail est DÉSACTIVÉ par défaut.
"""
import datetime
import smtplib
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import resolve, reverse

from audit.models import Action, AuditEvent, Resultat
from core.models import Membre, Role
from md_locative.models import (EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat,
                                FICHE_PROPRIETAIRE_locat, RelanceLoyer)
from md_locative.relances import (DELAI_SECOND_RAPPEL_JOURS, MOTS_JURIDIQUES_INTERDITS, RelanceImpossibleError,
                                  contenu_pdf_relance, eligibilite, rediger_relance)
from md_locative.quittances import pdf_quittance

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
D = datetime.date
MANY = 6


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")        # gérante (agence A)
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")              # collaborateur (agence A)
        self.lea = User.objects.create_user("lea", "lea@agence-a.fr")              # lecture seule (agence A)
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")        # gérante (agence C)
        agency = self.alice.membre.organisation
        Membre.objects.filter(user=self.bob).update(organisation=agency, role=Role.COLLABORATEUR)
        Membre.objects.filter(user=self.lea).update(organisation=agency, role=Role.LECTURE_SEULE)
        self.camille = FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name="Camille Martin", email="camille@exemple.test")
        self.dina = FICHE_LOCATAIRE_locat.objects.create(user=self.alice, name="Dina Roux")
        self.sci = FICHE_PROPRIETAIRE_locat.objects.create(user=self.alice, name="SCI Les Tilleuls", email="sci@exemple.test")
        self.bail = FICHE_CONTRAT_BAIL_locat.objects.create(
            user=self.alice, designation="BAIL-A", locataire=self.camille, proprietaire=self.sci,
            date_debut=TODAY - 100 * DAY, date_fin=TODAY + 200 * DAY, loyer_mensuel=Decimal("600"),
            charges_mensuelles=Decimal("50"), adresse_du_bien="12 rue de l'Exemple, 75000 Paris")
        self.late = self.due(1, -20)                    # en retard depuis 20 jours, 650 € dus
        self.upcoming = self.due(2, 10)
        self.paid = self.due(3, -50, regle="650")

    def due(self, numero, offset, regle="0", bail=None, owner=None):
        return EcheanceLoyer.objects.create(
            user=owner or self.alice, bail=bail or self.bail, numero=numero, date_echeance=TODAY + offset * DAY,
            montant=Decimal("650"), loyer=Decimal("600"), charges=Decimal("50"), montant_regle=Decimal(regle))

    def reminder(self, echeance=None, niveau=1, statut="brouillon", sent_days_ago=None, **extra):
        values = {"user": self.alice, "echeance": echeance or self.late, "niveau": niveau, "objet": f"Rappel {niveau}",
                  "corps": f"Corps {niveau}", "statut": statut}
        if statut == "envoyee":
            values.update(mode_envoi="manuel", date_envoi=TODAY - (sent_days_ago or 0) * DAY)
        values.update(extra)
        return RelanceLoyer.objects.create(**values)

    def as_user(self, user):
        self.client.force_login(user)
        return self.client


class DraftTextTests(Base):
    def draft(self, niveau=1, echeance=None):
        return rediger_relance(echeance or self.late, niveau, TODAY)

    def test_the_first_reminder_names_the_month_the_reference_and_the_amount_still_due(self):
        objet, corps = self.draft()
        self.assertIn("Rappel", objet)
        self.assertIn("BAIL-A", objet)
        for expected in ("Camille Martin", "650,00 €", f"{self.late.date_echeance:%d/%m/%Y}", f"{TODAY:%d/%m/%Y}",
                         "12 rue de l'Exemple, 75000 Paris", "régulariser", "SCI Les Tilleuls"):
            with self.subTest(expected=expected):
                self.assertIn(expected, corps)

    def test_the_amount_is_what_remains_not_the_whole_rent(self):
        partial = self.due(4, -30, regle="200")
        self.assertIn("450,00 €", self.draft(echeance=partial)[1])
        self.assertNotIn("650,00 €", self.draft(echeance=partial)[1])

    def test_the_second_reminder_refers_to_the_first_one_by_its_date(self):
        self.reminder(niveau=1, statut="envoyee", sent_days_ago=10)
        objet, corps = self.draft(niveau=2)
        self.assertIn("Second rappel", objet)
        self.assertIn(f"{TODAY - 10 * DAY:%d/%m/%Y}", corps)

    def test_no_text_threatens_or_uses_legal_vocabulary(self):
        self.reminder(niveau=1, statut="envoyee", sent_days_ago=10)
        for niveau in (1, 2):
            objet, corps = self.draft(niveau=niveau)
            for word in MOTS_JURIDIQUES_INTERDITS:
                with self.subTest(niveau=niveau, word=word):
                    self.assertNotIn(word, (objet + " " + corps).lower())
        self.assertGreaterEqual(len(MOTS_JURIDIQUES_INTERDITS), 5)

    def test_every_tenant_of_the_lease_is_addressed(self):
        self.bail.colocataires.add(self.dina)
        self.assertIn("Dina Roux", self.draft()[1])

    def test_without_an_owner_the_letter_is_signed_by_the_management(self):
        FICHE_CONTRAT_BAIL_locat.objects.filter(pk=self.bail.pk).update(proprietaire=None)
        self.late.refresh_from_db()
        self.assertIn("La gestion locative", self.draft(echeance=EcheanceLoyer.objects.get(pk=self.late.pk))[1])

    def test_the_subject_is_one_line_and_hostile_text_stays_text(self):
        FICHE_CONTRAT_BAIL_locat.objects.filter(pk=self.bail.pk).update(designation="B\r\nBcc: x@y.z <b>")
        objet, _ = rediger_relance(EcheanceLoyer.objects.get(pk=self.late.pk), 1, TODAY)
        self.assertNotRegex(objet, r"[\r\n\x00-\x1f]")


class EligibilityTests(Base):
    def check(self, echeance, niveau):
        return eligibilite(echeance, niveau, TODAY)

    def refused(self, echeance, niveau, fragment=None):
        with self.assertRaises(RelanceImpossibleError) as raised:
            self.check(echeance, niveau)
        if fragment:
            self.assertIn(fragment, str(raised.exception))

    def test_only_a_month_in_arrears_can_be_chased(self):
        self.check(self.late, 1)
        self.refused(self.upcoming, 1, "retard")
        self.refused(self.paid, 1, "retard")

    def test_a_partly_paid_month_in_arrears_can_be_chased(self):
        self.check(self.due(4, -30, regle="100"), 1)

    def test_a_month_due_today_is_not_late_yet(self):
        self.refused(self.due(5, 0), 1, "retard")

    def test_the_same_reminder_cannot_be_created_twice(self):
        self.reminder(niveau=1)
        self.refused(self.late, 1, "existe déjà")

    def test_the_second_one_needs_the_first_sent_at_least_the_agreed_delay_ago(self):
        self.refused(self.late, 2, "premier rappel")
        draft = self.reminder(niveau=1)
        self.refused(self.late, 2, "envoyé")
        RelanceLoyer.objects.filter(pk=draft.pk).update(statut="envoyee", mode_envoi="manuel", date_envoi=TODAY)
        self.refused(self.late, 2, str(DELAI_SECOND_RAPPEL_JOURS))
        RelanceLoyer.objects.filter(pk=draft.pk).update(date_envoi=TODAY - (DELAI_SECOND_RAPPEL_JOURS - 1) * DAY)
        self.refused(self.late, 2)
        RelanceLoyer.objects.filter(pk=draft.pk).update(date_envoi=TODAY - DELAI_SECOND_RAPPEL_JOURS * DAY)
        self.check(self.late, 2)

    def test_there_is_no_third_level(self):
        for niveau in (0, 3, -1):
            with self.subTest(niveau=niveau):
                self.refused(self.late, niveau)


class ModelTests(Base):
    def test_the_database_refuses_the_same_level_twice_on_a_month(self):
        self.reminder(niveau=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.reminder(niveau=1)

    def test_the_database_refuses_an_unknown_level_and_a_sent_reminder_without_a_date(self):
        for extra in ({"niveau": 3}, {"statut": "envoyee", "mode_envoi": "manuel", "date_envoi": None}):
            with self.subTest(extra=extra), self.assertRaises(IntegrityError), transaction.atomic():
                self.reminder(**extra)

    def test_a_month_with_a_reminder_cannot_be_deleted_at_the_database_level(self):
        from django.db.models import ProtectedError
        self.reminder()
        with self.assertRaises(ProtectedError):
            self.late.delete()


class ListTests(Base):
    def test_the_page_lists_the_months_in_arrears_only_with_the_amount_and_the_age(self):
        page = self.as_user(self.alice).get(reverse("liste_relances"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "BAIL-A")
        self.assertContains(page, "Camille Martin")
        self.assertContains(page, "20 jours")
        self.assertEqual(page.content.decode().count("Échéance n°"), 1, "seul le mois en retard est listé")

    def test_every_role_of_the_agency_can_read_and_another_agency_sees_nothing(self):
        for user in (self.alice, self.bob, self.lea):
            with self.subTest(user=user.username):
                self.assertContains(self.as_user(user).get(reverse("liste_relances")), "BAIL-A")
        page = self.as_user(self.carol).get(reverse("liste_relances"))
        self.assertNotContains(page, "BAIL-A")
        self.assertContains(page, "Aucun loyer en retard")

    def test_a_signed_out_visitor_is_sent_to_the_login(self):
        self.assertEqual(self.client.get(reverse("liste_relances")).status_code, 302)

    def test_the_status_of_each_reminder_level_is_shown(self):
        page = self.as_user(self.alice).get(reverse("liste_relances"))
        self.assertContains(page, reverse("creer_relance", args=[self.late.pk, 1]))
        self.assertNotContains(page, reverse("creer_relance", args=[self.late.pk, 2]), msg_prefix="le second rappel n'est pas encore possible")
        draft = self.reminder(niveau=1)
        page = self.client.get(reverse("liste_relances"))
        self.assertContains(page, reverse("modifier_relance", args=[draft.pk]))
        RelanceLoyer.objects.filter(pk=draft.pk).update(statut="envoyee", mode_envoi="manuel", date_envoi=TODAY - 8 * DAY)
        page = self.client.get(reverse("liste_relances"))
        self.assertContains(page, reverse("creer_relance", args=[self.late.pk, 2]))

    def test_the_number_of_queries_does_not_grow_with_the_number_of_late_months(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self.client.force_login(self.alice)
        with CaptureQueriesContext(connection) as few:
            self.client.get(reverse("liste_relances"))
        for index in range(MANY):
            echeance = self.due(10 + index, -40 - index)
            self.reminder(echeance=echeance, niveau=1)
        with CaptureQueriesContext(connection) as many:
            self.client.get(reverse("liste_relances"))
        self.assertEqual(len(many), len(few), "une requête par loyer en retard (N+1) est apparue")

    def test_the_home_alert_leads_to_the_reminders(self):
        from annonces.home import construire_accueil
        lines = [ligne for ligne in construire_accueil(self.alice, TODAY).urgentes if "loyer" in ligne.texte]
        self.assertEqual(lines[0].url, reverse("liste_relances"))


class CreateTests(Base):
    def url(self, echeance=None, niveau=1):
        return reverse("creer_relance", args=[(echeance or self.late).pk, niveau])

    def test_a_draft_is_generated_stored_and_opened_for_editing(self):
        response = self.as_user(self.bob).post(self.url())
        draft = RelanceLoyer.objects.get()
        self.assertRedirects(response, reverse("modifier_relance", args=[draft.pk]), fetch_redirect_response=False)
        self.assertEqual((draft.user, draft.echeance, draft.niveau, draft.statut), (self.alice, self.late, 1, "brouillon"))
        self.assertIn("Camille Martin", draft.corps)
        self.assertIn("BAIL-A", draft.objet)

    def test_a_refused_request_creates_nothing_and_explains(self):
        response = self.as_user(self.alice).post(self.url(self.upcoming), follow=True)
        self.assertContains(response, "retard")
        self.assertFalse(RelanceLoyer.objects.exists())

    def test_only_post_is_accepted(self):
        self.assertEqual(self.as_user(self.alice).get(self.url()).status_code, 405)

    def test_read_only_users_cannot_create_and_another_agency_gets_a_404(self):
        self.assertEqual(self.as_user(self.lea).post(self.url()).status_code, 403)
        self.assertEqual(self.as_user(self.carol).post(self.url()).status_code, 404)
        self.assertFalse(RelanceLoyer.objects.exists())

    def test_the_creation_is_audited_with_level_and_no_personal_data(self):
        self.as_user(self.bob).post(self.url())
        event = AuditEvent.objects.get(action=Action.RELANCE_LOYER)
        self.assertEqual(event.details, {"operation": "creee", "niveau": 1})
        self.assertEqual((event.objet_type, event.acteur_id), ("md_locative.relanceloyer", self.bob.pk))

    def test_creating_twice_does_not_duplicate(self):
        self.as_user(self.alice).post(self.url())
        self.client.post(self.url())
        self.assertEqual(RelanceLoyer.objects.count(), 1)


class EditTests(Base):
    def setUp(self):
        super().setUp()
        self.draft = self.reminder()
        self.url = reverse("modifier_relance", args=[self.draft.pk])

    def test_the_form_is_prefilled_and_shows_the_legal_caveat(self):
        page = self.as_user(self.alice).get(self.url)
        self.assertContains(page, "Rappel 1")
        self.assertContains(page, "n'a pas été validé juridiquement")

    def test_a_collaborator_edits_the_text_and_returns_to_the_list(self):
        response = self.as_user(self.bob).post(self.url, {"objet": "Nouvel objet", "corps": "Nouveau corps\nsur deux lignes"})
        self.assertRedirects(response, reverse("liste_relances"), fetch_redirect_response=False)
        self.draft.refresh_from_db()
        self.assertEqual((self.draft.objet, self.draft.corps), ("Nouvel objet", "Nouveau corps\nsur deux lignes"))

    def test_the_subject_must_be_one_line_and_both_fields_are_required_and_bounded(self):
        bad = ({"objet": "A\nB", "corps": "ok"}, {"objet": "", "corps": "ok"}, {"objet": "ok", "corps": "  "},
               {"objet": "x" * 201, "corps": "ok"}, {"objet": "ok", "corps": "x" * 4001})
        for data in bad:
            with self.subTest(objet=data["objet"][:10], corps=data["corps"][:10]):
                self.assertEqual(self.as_user(self.alice).post(self.url, data).status_code, 200)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.objet, "Rappel 1")

    def test_an_edit_cannot_change_the_status_the_month_or_the_level(self):
        self.as_user(self.alice).post(self.url, {"objet": "o", "corps": "c", "statut": "envoyee", "niveau": 2, "echeance": self.upcoming.pk})
        self.draft.refresh_from_db()
        self.assertEqual((self.draft.statut, self.draft.niveau, self.draft.echeance), ("brouillon", 1, self.late))

    def test_a_sent_reminder_is_read_only(self):
        RelanceLoyer.objects.filter(pk=self.draft.pk).update(statut="envoyee", mode_envoi="manuel", date_envoi=TODAY)
        response = self.as_user(self.alice).post(self.url, {"objet": "pirate", "corps": "pirate"}, follow=True)
        self.assertContains(response, "déjà envoyée")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.objet, "Rappel 1")

    def test_read_only_users_cannot_edit_and_another_agency_gets_a_404(self):
        self.assertEqual(self.as_user(self.lea).post(self.url, {"objet": "o", "corps": "c"}).status_code, 403)
        self.assertEqual(self.as_user(self.carol).get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, {"objet": "o", "corps": "c"}).status_code, 404)

    def test_text_is_escaped_in_the_page(self):
        RelanceLoyer.objects.filter(pk=self.draft.pk).update(corps="<script>alert(1)</script>")
        self.assertNotContains(self.as_user(self.alice).get(self.url), "<script>alert(1)</script>")


class MarkSentTests(Base):
    def setUp(self):
        super().setUp()
        self.draft = self.reminder()
        self.url = reverse("marquer_relance_envoyee", args=[self.draft.pk])

    def test_marking_it_sent_records_the_day_and_the_manual_mode(self):
        response = self.as_user(self.bob).post(self.url)
        self.assertRedirects(response, reverse("liste_relances"), fetch_redirect_response=False)
        self.draft.refresh_from_db()
        self.assertEqual((self.draft.statut, self.draft.mode_envoi, self.draft.date_envoi), ("envoyee", "manuel", TODAY))

    def test_it_is_audited_with_level_and_mode_only(self):
        self.as_user(self.bob).post(self.url)
        event = AuditEvent.objects.get(action=Action.RELANCE_LOYER)
        self.assertEqual(event.details, {"operation": "envoyee", "niveau": 1, "mode": "manuel"})

    def test_a_reminder_already_sent_is_not_sent_again(self):
        self.as_user(self.alice).post(self.url)
        first_day = RelanceLoyer.objects.get().date_envoi
        RelanceLoyer.objects.update(date_envoi=first_day - DAY)
        self.client.post(self.url)
        self.assertEqual(RelanceLoyer.objects.get().date_envoi, first_day - DAY)
        self.assertEqual(AuditEvent.objects.filter(action=Action.RELANCE_LOYER).count(), 1)

    def test_only_post_and_only_writers_and_only_the_own_agency(self):
        self.assertEqual(self.as_user(self.alice).get(self.url).status_code, 405)
        self.assertEqual(self.as_user(self.lea).post(self.url).status_code, 403)
        self.assertEqual(self.as_user(self.carol).post(self.url).status_code, 404)
        self.assertEqual(RelanceLoyer.objects.get().statut, "brouillon")


class EmailTests(Base):
    def setUp(self):
        super().setUp()
        self.draft = self.reminder(objet="Objet à envoyer", corps="Bonjour Camille,\nVotre loyer est en retard.")
        self.url = reverse("envoyer_relance_email", args=[self.draft.pk])

    def test_sending_is_disabled_by_default_and_nothing_goes_out(self):
        response = self.as_user(self.alice).post(self.url, follow=True)
        self.assertContains(response, "désactivé")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(RelanceLoyer.objects.get().statut, "brouillon")

    def test_the_flag_is_off_in_the_shipped_configuration(self):
        from django.conf import settings
        self.assertFalse(settings.RENT_REMINDER_EMAIL_ENABLED)

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True, DEFAULT_FROM_EMAIL="agence@exemple.test")
    def test_when_enabled_exactly_one_mail_goes_to_the_tenant_and_the_reminder_becomes_sent(self):
        response = self.as_user(self.bob).post(self.url)
        self.assertRedirects(response, reverse("liste_relances"), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual((message.subject, message.to, message.from_email), ("Objet à envoyer", ["camille@exemple.test"], "agence@exemple.test"))
        self.assertEqual((message.cc, message.bcc), ([], []))
        self.assertEqual(message.body, "Bonjour Camille,\nVotre loyer est en retard.")
        sent = RelanceLoyer.objects.get()
        self.assertEqual((sent.statut, sent.mode_envoi, sent.date_envoi), ("envoyee", "email", TODAY))
        event = AuditEvent.objects.get(action=Action.RELANCE_LOYER)
        self.assertEqual(event.details, {"operation": "envoyee", "niveau": 1, "mode": "email"})
        self.assertNotIn("camille", str(event.details).lower())

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_a_second_send_is_refused(self):
        self.as_user(self.alice).post(self.url)
        self.client.post(self.url)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_a_tenant_without_a_usable_address_gets_nothing(self):
        for email in ("", "pas-un-email", "a@b", "x@y.z\nBcc: evil@exemple.test"):
            with self.subTest(email=email):
                FICHE_LOCATAIRE_locat.objects.filter(pk=self.camille.pk).update(email=email)
                response = self.as_user(self.alice).post(self.url, follow=True)
                self.assertContains(response, "adresse e-mail")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(RelanceLoyer.objects.get().statut, "brouillon")

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_a_subject_with_a_line_break_is_refused_by_the_mail_layer_not_sent(self):
        RelanceLoyer.objects.filter(pk=self.draft.pk).update(objet="Objet\nBcc: evil@exemple.test")
        response = self.as_user(self.alice).post(self.url, follow=True)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(RelanceLoyer.objects.get().statut, "brouillon")
        self.assertContains(response, "pas pu être envoyée")

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_a_mail_server_failure_leaves_a_draft_audits_a_failure_and_shows_no_technical_detail(self):
        for failure in (smtplib.SMTPException("refus du serveur smtp-interne.exemple.test"), OSError("connexion refusée 10.0.0.1")):
            with self.subTest(failure=type(failure).__name__), mock.patch("md_locative.relances.EmailMessage.send", side_effect=failure):
                response = self.as_user(self.alice).post(self.url, follow=True)
                self.assertContains(response, "pas pu être envoyée")
                self.assertNotContains(response, "smtp-interne")
                self.assertNotContains(response, "10.0.0.1")
        self.assertEqual(RelanceLoyer.objects.get().statut, "brouillon")
        failures = AuditEvent.objects.filter(action=Action.RELANCE_LOYER, resultat=Resultat.ECHEC)
        self.assertEqual(failures.count(), 2)
        self.assertNotIn("smtp-interne", str([e.details for e in failures]))

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_read_only_users_another_agency_and_get_requests_are_refused(self):
        self.assertEqual(self.as_user(self.lea).post(self.url).status_code, 403)
        self.assertEqual(self.as_user(self.carol).post(self.url).status_code, 404)
        self.assertEqual(self.as_user(self.alice).get(self.url).status_code, 405)
        self.assertEqual(len(mail.outbox), 0)

    def test_the_page_offers_the_email_button_only_when_the_flag_is_on(self):
        edit = reverse("modifier_relance", args=[self.draft.pk])
        self.assertNotContains(self.as_user(self.alice).get(edit), self.url)
        with override_settings(RENT_REMINDER_EMAIL_ENABLED=True):
            self.assertContains(self.client.get(edit), self.url)


class PdfTests(Base):
    def setUp(self):
        super().setUp()
        self.draft = self.reminder(objet="Objet du rappel", corps="Ligne un\nLigne deux")
        self.url = reverse("telecharger_relance", args=[self.draft.pk])

    def test_the_letter_downloads_as_a_pdf_attachment_never_cached_and_audited(self):
        response = self.as_user(self.bob).get(self.url)
        self.assertEqual((response.status_code, response["Content-Type"]), (200, "application/pdf"))
        self.assertRegex(response["Content-Disposition"], r'^attachment; filename="relance-[a-z0-9._-]+\.pdf"$')
        self.assertTrue(response.content.startswith(b"%PDF-"))
        for directive in ("no-store", "private"):
            self.assertIn(directive, response["Cache-Control"])
        event = AuditEvent.objects.get(action=Action.TELECHARGEMENT_DOCUMENT)
        self.assertEqual((event.details, event.objet_type), ({"type": "relance"}, "md_locative.relanceloyer"))

    def test_the_pdf_contains_the_subject_the_body_lines_and_the_legal_caveat(self):
        pdf = pdf_quittance(contenu_pdf_relance(self.draft), comprime=False)
        for expected in (b"Objet du rappel", b"Ligne un", b"Ligne deux", b"valid"):
            with self.subTest(expected=expected):
                self.assertIn(expected, pdf)

    def test_roles_agencies_and_methods(self):
        self.assertEqual(self.as_user(self.lea).get(self.url).status_code, 200)
        self.assertEqual(self.as_user(self.carol).get(self.url).status_code, 404)
        self.assertEqual(self.as_user(self.alice).post(self.url).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_the_file_name_is_safe_whatever_the_reference(self):
        FICHE_CONTRAT_BAIL_locat.objects.filter(pk=self.bail.pk).update(designation='B "é" /../\r\nX-Evil: 1')
        response = self.as_user(self.alice).get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertRegex(response["Content-Disposition"], r'^attachment; filename="[a-z0-9._-]+"$')


class DeleteTests(Base):
    def setUp(self):
        super().setUp()
        self.draft = self.reminder()
        self.url = reverse("supprimer_relance", args=[self.draft.pk])

    def test_the_manager_confirms_then_deletes_a_draft_and_it_is_audited(self):
        self.assertContains(self.as_user(self.alice).get(self.url), "Rappel 1")
        self.assertTrue(RelanceLoyer.objects.exists(), "un GET ne supprime rien")
        self.assertRedirects(self.client.post(self.url), reverse("liste_relances"), fetch_redirect_response=False)
        self.assertFalse(RelanceLoyer.objects.exists())
        self.assertTrue(AuditEvent.objects.filter(action=Action.SUPPRESSION, objet_type="md_locative.relanceloyer").exists())

    def test_a_sent_reminder_is_history_and_cannot_be_deleted(self):
        RelanceLoyer.objects.filter(pk=self.draft.pk).update(statut="envoyee", mode_envoi="manuel", date_envoi=TODAY)
        response = self.as_user(self.alice).post(self.url, follow=True)
        self.assertContains(response, "envoyée")
        self.assertTrue(RelanceLoyer.objects.exists())

    def test_collaborators_readers_and_other_agencies_cannot_delete(self):
        for user, status in ((self.bob, 403), (self.lea, 403), (self.carol, 404)):
            with self.subTest(user=user.username):
                self.assertEqual(self.as_user(user).post(self.url).status_code, status)
        self.assertTrue(RelanceLoyer.objects.exists())

    def test_the_route_name_carries_the_deletion_marker(self):
        self.assertIn("supprim", resolve(self.url).url_name)


class LeaseDeletionGuardTests(Base):
    def test_a_lease_with_a_reminder_cannot_be_deleted_and_nothing_is_lost(self):
        EcheanceLoyer.objects.filter(bail=self.bail).update(montant_regle=Decimal("0"))
        self.reminder()
        response = self.as_user(self.alice).post(reverse("supprimer_bail", args=[self.bail.pk]), follow=True)
        self.assertContains(response, "relance")
        self.assertTrue(FICHE_CONTRAT_BAIL_locat.objects.filter(pk=self.bail.pk).exists())
        self.assertEqual(self.bail.echeances_loyer.count(), 3)

    def test_the_confirmation_page_warns(self):
        self.reminder()
        self.assertContains(self.as_user(self.alice).get(reverse("supprimer_bail", args=[self.bail.pk])), "Relances enregistrées")


class ConfigurationTests(TestCase):
    def test_the_deployment_template_keeps_real_sending_off(self):
        from pathlib import Path
        template = (Path(__file__).resolve().parent.parent / "deploy" / "demo" / "env.example").read_text(encoding="utf-8")
        self.assertRegex(template, r"(?m)^DJANGO_RENT_REMINDER_EMAIL=false$")


class AuditActionTests(TestCase):
    def test_the_action_exists_with_a_readable_label(self):
        self.assertEqual(Action.RELANCE_LOYER.label, "Relance de loyer")
