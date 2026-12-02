"""Phase 7, incrément P7.1 : relances de loyer PROPOSÉES automatiquement, en brouillon, et validées par un humain avant tout envoi.

Garde-fous (critères de sortie du plan de clôture) : aucun envoi ni décision automatique ; chaque proposition est marquée « proposée
automatiquement » ; un humain doit la valider (qui, quand) avant de pouvoir la marquer envoyée ou l'envoyer ; modifier le texte annule la
validation ; l'interrupteur est DÉSACTIVÉ par défaut ; la piste d'audit ne contient aucune donnée personnelle. Aucune IA n'intervient.
Les textes restent des brouillons NON validés juridiquement.
"""
import datetime
import io
from decimal import Decimal
from unittest import mock

from django.conf import settings
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, OperationalError, transaction
from django.test import override_settings
from django.urls import reverse

from audit.models import Action, AuditEvent
from md_locative.models import EcheanceLoyer, RelanceLoyer
from md_locative.propositions import PLAFOND_PAR_EXECUTION, proposer_relances
from md_locative.relances import MENTION_BROUILLON, MOTS_JURIDIQUES_INTERDITS, contenu_pdf_relance, rediger_relance
from tests.test_reminders import Base

TODAY = datetime.date.today()
PANNE = "base indisponible /var/interne/secret-disque"
# Valeurs de la fixture `tests.test_reminders.Base` (loyer de 650 € dont 250 € réglés dans le test du règlement partiel)
MONTANT_REGLE_PARTIEL = Decimal("250")
RESTE_A_PAYER = "400"
MONTANT_DU = "650"
DONNEES_PERSONNELLES = ("Camille", "Martin", "camille@exemple.test", MONTANT_DU, "Tilleuls")
ACTIVE = override_settings(RELANCES_AUTOMATIQUES_ACTIVES=True)


def evenements(operation):
    return [e for e in AuditEvent.objects.filter(action=Action.RELANCE_LOYER) if e.details.get("operation") == operation]


class PropositionTests(Base):
    def test_an_overdue_rent_gets_a_first_level_draft_and_nothing_else_does(self):
        resultat = proposer_relances(TODAY)
        self.assertEqual(len(resultat.creees), 1)
        relance = RelanceLoyer.objects.get()
        self.assertEqual((relance.echeance_id, relance.niveau), (self.late.pk, 1))
        self.assertFalse(RelanceLoyer.objects.filter(echeance__in=[self.upcoming, self.paid]).exists())

    def test_the_proposal_is_an_unvalidated_draft_never_sent(self):
        proposer_relances(TODAY)
        relance = RelanceLoyer.objects.get()
        self.assertTrue(relance.proposee_automatiquement)
        self.assertEqual(relance.statut, RelanceLoyer.STATUT_BROUILLON)
        self.assertEqual((relance.mode_envoi, relance.date_envoi), ("", None))
        self.assertIsNone(relance.validee_le)
        self.assertIsNone(relance.validee_par)

    def test_the_draft_belongs_to_the_account_of_the_rent_and_uses_the_existing_text(self):
        proposer_relances(TODAY)
        relance = RelanceLoyer.objects.get()
        self.assertEqual(relance.user_id, self.late.user_id)
        objet, corps = rediger_relance(self.late, 1, TODAY)
        self.assertEqual((relance.objet, relance.corps), (objet, corps))
        pdf = "\n".join(ligne for _, ligne in contenu_pdf_relance(relance).blocs)
        self.assertIn(MENTION_BROUILLON, pdf)      # la mention « non validé juridiquement » accompagne le document

    def test_the_text_never_uses_legal_vocabulary(self):
        proposer_relances(TODAY)
        corps = RelanceLoyer.objects.get().corps.lower()
        for mot in MOTS_JURIDIQUES_INTERDITS:
            self.assertNotIn(mot, corps)

    def test_a_partially_paid_rent_is_proposed_for_the_remaining_amount_only(self):
        EcheanceLoyer.objects.filter(pk=self.late.pk).update(montant_regle=MONTANT_REGLE_PARTIEL)
        proposer_relances(TODAY)
        self.assertIn(RESTE_A_PAYER, RelanceLoyer.objects.get().corps)

    def test_a_second_run_creates_nothing_more(self):
        proposer_relances(TODAY)
        resultat = proposer_relances(TODAY)
        self.assertEqual((len(resultat.creees), RelanceLoyer.objects.count()), (0, 1))

    def test_an_existing_manual_draft_is_never_duplicated(self):
        self.reminder(self.late, 1)
        resultat = proposer_relances(TODAY)
        self.assertEqual(len(resultat.creees), 0)
        self.assertEqual(RelanceLoyer.objects.count(), 1)
        self.assertFalse(RelanceLoyer.objects.get().proposee_automatiquement)

    def test_the_second_level_is_proposed_only_seven_days_after_the_first_was_sent(self):
        self.reminder(self.late, 1, statut="envoyee", sent_days_ago=6)
        self.assertEqual(len(proposer_relances(TODAY).creees), 0)
        RelanceLoyer.objects.all().delete()
        self.reminder(self.late, 1, statut="envoyee", sent_days_ago=7)
        resultat = proposer_relances(TODAY)
        self.assertEqual([(n) for _, n in resultat.creees], [2])
        self.assertTrue(RelanceLoyer.objects.get(niveau=2).proposee_automatiquement)

    def test_a_first_level_draft_not_yet_sent_blocks_the_second_level(self):
        self.reminder(self.late, 1)
        self.assertEqual(len(proposer_relances(TODAY).creees), 0)

    def test_each_agency_gets_its_own_drafts_under_its_own_accounts(self):
        camille_c = self.due(7, -63, owner=self.carol, bail=self.bail)
        proposer_relances(TODAY)
        self.assertEqual(RelanceLoyer.objects.get(echeance=camille_c).user_id, self.carol.pk)
        self.assertEqual(RelanceLoyer.objects.get(echeance=self.late).user_id, self.alice.pk)

    def test_the_per_run_cap_stops_the_batch_and_says_so(self):
        for numero in range(10, 13):
            self.due(numero, -30 - numero)           # une date d'échéance distincte par loyer (unicité par bail)
        resultat = proposer_relances(TODAY, plafond=2)
        self.assertEqual(len(resultat.creees), 2)
        self.assertTrue(resultat.plafond_atteint)
        self.assertEqual(RelanceLoyer.objects.count(), 2)

    def test_the_default_cap_is_a_positive_bound(self):
        self.assertGreater(PLAFOND_PAR_EXECUTION, 0)
        self.assertFalse(proposer_relances(TODAY).plafond_atteint)

    def test_a_dry_run_counts_and_writes_nothing(self):
        resultat = proposer_relances(TODAY, a_blanc=True)
        self.assertEqual(len(resultat.creees), 1)
        self.assertEqual(RelanceLoyer.objects.count(), 0)
        self.assertEqual(evenements("proposee"), [])

    def test_nothing_overdue_means_nothing_proposed(self):
        EcheanceLoyer.objects.filter(pk=self.late.pk).update(montant_regle=Decimal(MONTANT_DU))
        self.assertEqual(len(proposer_relances(TODAY).creees), 0)


class SansEnvoiTests(Base):
    def test_proposing_never_sends_an_email_and_never_marks_anything_sent(self):
        with mock.patch("md_locative.relances.envoyer_par_email", side_effect=AssertionError("envoi automatique")) as envoi, \
                mock.patch("md_locative.views.envoyer_par_email", side_effect=AssertionError("envoi automatique")) as envoi_vue, \
                override_settings(RENT_REMINDER_EMAIL_ENABLED=True):
            proposer_relances(TODAY)
        self.assertEqual((envoi.call_count, envoi_vue.call_count), (0, 0))
        self.assertEqual(mail.outbox, [])
        self.assertFalse(RelanceLoyer.objects.filter(statut=RelanceLoyer.STATUT_ENVOYEE).exists())

    def test_the_proposal_module_does_not_import_the_sending_function(self):
        import ast
        from pathlib import Path
        source = (Path(settings.BASE_DIR) / "md_locative" / "propositions.py").read_text(encoding="utf-8")
        arbre = ast.parse(source)
        noms = {n.id for n in ast.walk(arbre) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(arbre) if isinstance(n, ast.Attribute)}
        for n in ast.walk(arbre):       # un import inutilisé compte aussi : la fonction d'envoi ne doit même pas être à portée
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                noms |= {a.name.split(".")[-1] for a in n.names} | {(a.asname or "") for a in n.names}
        self.assertNotIn("envoyer_par_email", noms)
        self.assertNotIn("send_mail", noms)
        self.assertNotIn("EmailMessage", noms)


class AuditEtPannesTests(Base):
    def test_each_proposal_leaves_one_audit_event_with_no_personal_data(self):
        proposer_relances(TODAY)
        (evenement,) = evenements("proposee")
        self.assertEqual(evenement.details, {"operation": "proposee", "niveau": 1, "mode": "automatique"})
        self.assertIsNone(evenement.acteur_id)
        self.assertEqual(evenement.objet_id, str(RelanceLoyer.objects.get().pk))
        texte = str(evenement.details) + evenement.objet_type
        for donnee in DONNEES_PERSONNELLES:
            self.assertNotIn(donnee, texte)

    def test_a_database_failure_midway_writes_nothing_at_all(self):
        self.due(20, -61)
        reelle = RelanceLoyer.objects.create
        appels = []

        def create(**champs):
            appels.append(champs["echeance"].pk)
            if len(appels) == 2:
                raise OperationalError(PANNE)
            return reelle(**champs)

        with mock.patch.object(RelanceLoyer.objects, "create", side_effect=create), self.assertRaises(OperationalError):
            proposer_relances(TODAY)
        self.assertEqual(RelanceLoyer.objects.count(), 0)
        self.assertEqual(evenements("proposee"), [])

    def test_a_concurrent_duplicate_is_skipped_and_the_others_are_still_created(self):
        autre = self.due(21, -62)
        reelle = RelanceLoyer.objects.create

        def create(**champs):
            if champs["echeance"].pk == self.late.pk:   # une autre exécution a gagné la course : la base lèvera une VRAIE IntegrityError
                reelle(user=self.alice, echeance=self.late, niveau=champs["niveau"], objet="concurrente", corps="concurrente")
            return reelle(**champs)

        with mock.patch.object(RelanceLoyer.objects, "create", side_effect=create):
            resultat = proposer_relances(TODAY)
        self.assertEqual([e for e, _ in resultat.creees], [autre.pk])
        self.assertEqual([e for e, _ in resultat.deja_presentes], [self.late.pk])
        self.assertEqual(RelanceLoyer.objects.get(echeance=autre).proposee_automatiquement, True)   # la suite de l'exécution n'est pas abîmée


class CommandeTests(Base):
    def lancer(self, *args):
        sortie = io.StringIO()
        call_command("proposer_relances_loyer", *args, stdout=sortie)
        return sortie.getvalue()

    def test_the_automatic_proposals_are_disabled_by_default(self):
        self.assertIs(settings.RELANCES_AUTOMATIQUES_ACTIVES, False)

    def test_the_command_refuses_to_write_while_disabled_and_names_the_switch(self):
        with self.assertRaises(CommandError) as erreur:
            self.lancer()
        self.assertIn("DJANGO_PROPOSER_RELANCES", str(erreur.exception))
        self.assertEqual(RelanceLoyer.objects.count(), 0)

    def test_a_dry_run_is_allowed_even_while_disabled(self):
        texte = self.lancer("--a-blanc")
        self.assertIn("1 brouillon(s) seraient proposé(s)", texte)
        self.assertEqual(RelanceLoyer.objects.count(), 0)

    def test_the_if_enabled_option_exits_quietly_while_disabled_and_writes_nothing(self):
        texte = self.lancer("--si-active")          # aucune CommandError : une tâche planifiée ne doit pas échouer à vide
        self.assertIn("désactivées", texte)
        self.assertEqual(RelanceLoyer.objects.count(), 0)

    def test_the_if_enabled_option_says_how_to_enable_without_enabling_anything(self):
        self.assertIn("DJANGO_PROPOSER_RELANCES", self.lancer("--si-active"))
        self.assertIs(settings.RELANCES_AUTOMATIQUES_ACTIVES, False)

    @ACTIVE
    def test_the_if_enabled_option_does_the_work_normally_when_enabled(self):
        texte = self.lancer("--si-active")
        self.assertIn("1 brouillon(s) proposé(s)", texte)
        self.assertEqual(RelanceLoyer.objects.count(), 1)

    def test_the_if_enabled_option_does_not_change_the_dry_run(self):
        self.assertIn("1 brouillon(s) seraient proposé(s)", self.lancer("--si-active", "--a-blanc"))
        self.assertEqual(RelanceLoyer.objects.count(), 0)

    def test_without_the_option_a_disabled_command_still_refuses_loudly(self):
        with self.assertRaises(CommandError):
            self.lancer()

    @ACTIVE
    def test_when_enabled_the_command_creates_drafts_and_says_nothing_was_sent(self):
        texte = self.lancer()
        self.assertIn("1 brouillon(s) proposé(s)", texte)
        self.assertIn("Rien n'a été envoyé", texte)
        self.assertEqual(RelanceLoyer.objects.count(), 1)

    @ACTIVE
    def test_the_command_says_the_drafts_must_be_validated_by_a_person(self):
        self.assertIn("validation humaine", self.lancer())

    @ACTIVE
    def test_the_cap_reached_is_reported(self):
        for numero in range(30, 33):
            self.due(numero, -30 - numero)
        with mock.patch("md_locative.management.commands.proposer_relances_loyer.PLAFOND_PAR_EXECUTION", 2):
            self.assertIn("plafond", self.lancer().lower())

    @ACTIVE
    def test_a_database_failure_is_a_clear_command_error_with_no_internal_detail(self):
        with mock.patch.object(RelanceLoyer.objects, "create", side_effect=OperationalError(PANNE)), self.assertRaises(CommandError) as erreur:
            self.lancer()
        self.assertNotIn("secret-disque", str(erreur.exception))
        self.assertIn("rien n'a été écrit", str(erreur.exception))
        self.assertEqual(RelanceLoyer.objects.count(), 0)


class ValidationHumaineTests(Base):
    def setUp(self):
        super().setUp()
        proposer_relances(TODAY)
        self.relance = RelanceLoyer.objects.get()
        self.client.force_login(self.bob)                       # collaborateur : peut écrire, ne supprime pas

    def valider(self, relance=None):
        return self.client.post(reverse("valider_relance", args=[(relance or self.relance).pk]), follow=True)

    def envoyee_a_la_main(self, relance=None):
        return self.client.post(reverse("marquer_relance_envoyee", args=[(relance or self.relance).pk]), follow=True)

    def messages(self, reponse):
        return " ".join(str(m) for m in reponse.context["messages"])

    def test_a_person_validates_and_it_records_who_and_when(self):
        self.valider()
        self.relance.refresh_from_db()
        self.assertEqual(self.relance.validee_par_id, self.bob.pk)
        self.assertIsNotNone(self.relance.validee_le)

    def test_the_validation_is_audited_with_the_level_only(self):
        self.valider()
        (evenement,) = evenements("validee")
        self.assertEqual(evenement.details, {"operation": "validee", "niveau": 1})
        self.assertEqual(evenement.acteur_id, self.bob.pk)

    def test_an_unvalidated_proposal_cannot_be_marked_sent_by_hand(self):
        reponse = self.envoyee_a_la_main()
        self.relance.refresh_from_db()
        self.assertEqual(self.relance.statut, RelanceLoyer.STATUT_BROUILLON)
        self.assertIsNone(self.relance.date_envoi)
        self.assertIn("valid", self.messages(reponse).lower())

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_an_unvalidated_proposal_is_never_emailed_even_when_email_is_enabled(self):
        with mock.patch("md_locative.views.envoyer_par_email", side_effect=AssertionError("envoi sans validation")) as envoi:
            reponse = self.client.post(reverse("envoyer_relance_email", args=[self.relance.pk]), follow=True)
        self.assertEqual(envoi.call_count, 0)
        self.assertEqual(mail.outbox, [])
        self.relance.refresh_from_db()
        self.assertEqual(self.relance.statut, RelanceLoyer.STATUT_BROUILLON)
        self.assertIn("valid", self.messages(reponse).lower())

    def test_after_validation_it_can_be_marked_sent(self):
        self.valider()
        self.envoyee_a_la_main()
        self.relance.refresh_from_db()
        self.assertEqual(self.relance.statut, RelanceLoyer.STATUT_ENVOYEE)

    @override_settings(RENT_REMINDER_EMAIL_ENABLED=True)
    def test_after_validation_it_can_be_emailed(self):
        self.valider()
        self.client.post(reverse("envoyer_relance_email", args=[self.relance.pk]), follow=True)
        self.assertEqual(len(mail.outbox), 1)

    def test_editing_the_text_cancels_the_validation_and_says_so_in_the_audit(self):
        self.valider()
        self.client.post(reverse("modifier_relance", args=[self.relance.pk]), {"objet": "Objet modifié", "corps": "Corps modifié"})
        self.relance.refresh_from_db()
        self.assertIsNone(self.relance.validee_le)
        self.assertIsNone(self.relance.validee_par)
        self.assertEqual(len(evenements("validation_annulee")), 1)
        self.envoyee_a_la_main()
        self.relance.refresh_from_db()
        self.assertEqual(self.relance.statut, RelanceLoyer.STATUT_BROUILLON)

    def test_saving_the_same_text_keeps_the_validation(self):
        self.valider()
        self.client.post(reverse("modifier_relance", args=[self.relance.pk]), {"objet": self.relance.objet, "corps": self.relance.corps})
        self.relance.refresh_from_db()
        self.assertIsNotNone(self.relance.validee_le)
        self.assertEqual(evenements("validation_annulee"), [])

    def test_validating_twice_keeps_the_first_validator_and_date(self):
        self.valider()
        self.relance.refresh_from_db()
        premiere = (self.relance.validee_par_id, self.relance.validee_le)
        self.client.force_login(self.alice)
        reponse = self.valider()
        self.relance.refresh_from_db()
        self.assertEqual((self.relance.validee_par_id, self.relance.validee_le), premiere)
        self.assertIn("déjà", self.messages(reponse))
        self.assertEqual(len(evenements("validee")), 1)

    def test_a_manual_draft_needs_no_validation_and_cannot_be_validated(self):
        EcheanceLoyer.objects.filter(pk=self.late.pk).update(montant_regle=Decimal("0"))
        manuelle = self.reminder(self.due(40, -64), 1)
        reponse = self.valider(manuelle)
        manuelle.refresh_from_db()
        self.assertIsNone(manuelle.validee_le)
        self.assertIn("automatiquement", self.messages(reponse))
        self.envoyee_a_la_main(manuelle)
        manuelle.refresh_from_db()
        self.assertEqual(manuelle.statut, RelanceLoyer.STATUT_ENVOYEE)

    def test_a_reminder_already_sent_cannot_be_validated_again_and_keeps_its_validation_record(self):
        self.valider()
        self.envoyee_a_la_main()
        self.relance.refresh_from_db()
        trace = (self.relance.statut, self.relance.validee_par_id, self.relance.validee_le)
        reponse = self.valider()
        self.relance.refresh_from_db()
        self.assertEqual((self.relance.statut, self.relance.validee_par_id, self.relance.validee_le), trace)
        self.assertIn("envoy", self.messages(reponse).lower())
        self.assertEqual(len(evenements("validee")), 1)

    def test_a_read_only_member_cannot_validate(self):
        self.client.force_login(self.lea)
        reponse = self.client.post(reverse("valider_relance", args=[self.relance.pk]))
        self.assertEqual(reponse.status_code, 403)
        self.relance.refresh_from_db()
        self.assertIsNone(self.relance.validee_le)

    def test_another_agency_cannot_validate_and_gets_a_404(self):
        self.client.force_login(self.carol)
        self.assertEqual(self.client.post(reverse("valider_relance", args=[self.relance.pk])).status_code, 404)

    def test_an_anonymous_visitor_is_sent_to_the_login_page(self):
        self.client.logout()
        reponse = self.client.post(reverse("valider_relance", args=[self.relance.pk]))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("next=", reponse["Location"])
        self.relance.refresh_from_db()
        self.assertIsNone(self.relance.validee_le)

    def test_validation_only_accepts_post(self):
        self.assertEqual(self.client.get(reverse("valider_relance", args=[self.relance.pk])).status_code, 405)

    def test_the_pdf_of_an_unvalidated_proposal_can_still_be_read_by_the_person_who_reviews_it(self):
        self.assertEqual(self.client.get(reverse("telecharger_relance", args=[self.relance.pk])).status_code, 200)


class ContraintesDeBaseTests(Base):
    def test_the_database_refuses_a_sent_proposal_that_nobody_validated(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            RelanceLoyer.objects.create(user=self.alice, echeance=self.late, niveau=1, objet="o", corps="c", statut="envoyee",
                                        mode_envoi="manuel", date_envoi=TODAY, proposee_automatiquement=True)

    def test_the_database_refuses_a_half_recorded_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            RelanceLoyer.objects.create(user=self.alice, echeance=self.late, niveau=1, objet="o", corps="c",
                                        proposee_automatiquement=True, validee_par=self.bob)

    def test_a_manual_sent_reminder_still_needs_no_validation_in_the_database(self):
        RelanceLoyer.objects.create(user=self.alice, echeance=self.late, niveau=1, objet="o", corps="c", statut="envoyee",
                                    mode_envoi="manuel", date_envoi=TODAY)
        self.assertEqual(RelanceLoyer.objects.count(), 1)


class AffichageTests(Base):
    def setUp(self):
        super().setUp()
        proposer_relances(TODAY)
        self.relance = RelanceLoyer.objects.get()
        self.client.force_login(self.bob)

    def page(self):
        return self.client.get(reverse("liste_relances")).content.decode()

    def test_a_proposal_is_labelled_and_offers_the_validation_button(self):
        page = self.page()
        self.assertIn("Proposée automatiquement", page)
        self.assertIn(reverse("valider_relance", args=[self.relance.pk]), page)

    def test_a_validated_proposal_shows_it_and_no_longer_offers_the_button(self):
        self.client.post(reverse("valider_relance", args=[self.relance.pk]))
        page = self.page()
        self.assertIn("Validée", page)
        self.assertNotIn(reverse("valider_relance", args=[self.relance.pk]), page)

    def test_a_manual_draft_shows_neither_label_nor_button(self):
        RelanceLoyer.objects.all().delete()
        manuelle = self.reminder(self.late, 1)
        page = self.page()
        self.assertNotIn("Proposée automatiquement", page)
        self.assertNotIn(reverse("valider_relance", args=[manuelle.pk]), page)

    def test_the_review_form_warns_that_the_text_comes_from_an_automatic_proposal(self):
        page = self.client.get(reverse("modifier_relance", args=[self.relance.pk])).content.decode()
        self.assertIn("proposée automatiquement", page.lower())
        self.assertIn("relire", page.lower())
