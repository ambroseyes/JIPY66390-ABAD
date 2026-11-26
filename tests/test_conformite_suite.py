"""P5.4 (suite) : marquer « faite » une échéance reliée à une règle crée l'échéance SUIVANTE, par le moteur fail-closed.

Toutes les règles ci-dessous sont FICTIVES (jeu de test) : AUCUNE règle légale réelle ; la matrice livrée est vide. La suivante n'est créée
que si le moteur répond avec une règle validée, complète, sourcée, en vigueur et sans ambiguïté ; sinon rien n'est créé et le motif est
expliqué. Une échéance sans règle ne crée rien (sans règle, aucune récurrence n'est connue). Rouvrir puis refaire ne crée jamais de doublon
(clé `precedente` + contrainte d'unicité). Rien ne dit jamais qu'une obligation est « conforme ».
"""
import datetime
import re
from unittest import mock

from django.contrib.auth.models import User
from django.db import IntegrityError, OperationalError, connection, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from annonces.home import construire_accueil
from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_conformite.models import MARQUE_FICTIVE, EcheanceConformite, RegleConformite

D = datetime.date
CODE, PROFIL = "regle-fictive-suite", "profil-fictif"
CONFORME = re.compile(r"\bconformes?\b", re.IGNORECASE)
ACCEPTER_FICTIVES = override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
REALISATION = D(2026, 1, 31)   # date fixe de réalisation, toujours dans le passé
PANNE = "base indisponible /var/interne/secret-disque"
NOTES_PROPRES = "notes de l'échéance faite, à ne jamais recopier"


def regle(**overrides):
    valeurs = {"code": CODE, "version": 1, "profil": PROFIL, "intitule": f"{MARQUE_FICTIVE} Règle de suite", "fictive": True,
               "periodicite_mois": 12, "source": "SOURCE FICTIVE : exemple de test", "date_consultation": D(2020, 1, 10),
               "reference_validation": "VALIDATION FICTIVE DE TEST", "date_validation": D(2020, 2, 1),
               "valide_du": D(2020, 1, 1), "statut": RegleConformite.VALIDEE}
    return RegleConformite.objects.create(**{**valeurs, **overrides})


@ACCEPTER_FICTIVES
class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")     # gérante, agence A
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")           # collaborateur, agence A
        self.lea = User.objects.create_user("lea", "lea@agence-a.fr")           # lecture seule, agence A
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")     # gérante, agence C
        agence = self.alice.membre.organisation
        Membre.objects.filter(user=self.bob).update(organisation=agence, role=Role.COLLABORATEUR)
        Membre.objects.filter(user=self.lea).update(organisation=agence, role=Role.LECTURE_SEULE)
        self.today = timezone.localdate()
        self.client.force_login(self.bob)

    def echeance_reliee(self, r, **overrides):
        valeurs = {"user": self.alice, "intitule": "Contrôle périodique fictif", "notes": NOTES_PROPRES,
                   "date_echeance": self.today, "regle": r, "point_de_depart": D(2025, 1, 31)}
        return EcheanceConformite.objects.create(**{**valeurs, **overrides})

    def faite(self, echeance, date=REALISATION, client=None):
        corps = {"date_realisation": date.isoformat()} if date else {}
        return (client or self.client).post(reverse("marquer_echeance_faite", args=[echeance.pk]), corps)

    def rouvrir(self, echeance):
        return self.client.post(reverse("rouvrir_echeance_conformite", args=[echeance.pk]))

    def messages(self, reponse):
        suivi = self.client.get(reponse["Location"])
        return " ".join(str(m) for m in suivi.context["messages"])

    def suivantes(self, echeance):
        return list(EcheanceConformite.objects.filter(precedente=echeance))


class CreationTests(Base):
    def test_marking_done_creates_the_next_deadline_from_the_rule(self):
        r = regle()
        echeance = self.echeance_reliee(r)
        reponse = self.faite(echeance)
        self.assertEqual(reponse.status_code, 302)
        echeance.refresh_from_db()
        self.assertEqual((echeance.statut, echeance.date_realisation), (EcheanceConformite.FAIT, REALISATION))
        (suivante,) = self.suivantes(echeance)
        self.assertEqual(suivante.user, self.bob)                       # le compte de la personne qui agit, pas l'ancien propriétaire
        self.assertEqual(suivante.intitule, "Contrôle périodique fictif")
        self.assertEqual(suivante.notes, "")                            # les notes ne sont jamais recopiées
        self.assertEqual(suivante.statut, EcheanceConformite.A_FAIRE)
        self.assertIsNone(suivante.date_realisation)
        self.assertEqual((suivante.regle, suivante.point_de_depart), (r, REALISATION))
        self.assertEqual(suivante.date_echeance, D(2027, 1, 31))        # 31 janvier 2026 + 12 mois
        self.assertEqual(EcheanceConformite.objects.count(), 2)
        self.assertIn("Échéance suivante créée", self.messages(reponse))

    def test_the_rule_in_force_is_used_not_the_version_the_done_deadline_carried(self):
        v1 = regle(version=1, valide_au=D(2024, 12, 31), periodicite_mois=12)
        v2 = regle(version=2, valide_du=D(2025, 1, 1), periodicite_mois=6)
        echeance = self.echeance_reliee(v1)
        self.faite(echeance)
        (suivante,) = self.suivantes(echeance)
        self.assertEqual(suivante.regle, v2)
        self.assertEqual(suivante.date_echeance, D(2026, 7, 31))        # 31 janvier 2026 + 6 mois, fin de mois conservée

    def test_an_empty_date_means_today_and_the_next_one_starts_from_it(self):
        regle()
        echeance = self.echeance_reliee(RegleConformite.objects.get())
        self.faite(echeance, date=None)
        (suivante,) = self.suivantes(echeance)
        self.assertEqual(suivante.point_de_depart, self.today)
        self.assertGreater(suivante.date_echeance, self.today)

    def test_the_audit_names_the_rule_and_version_and_never_the_source(self):
        echeance = self.echeance_reliee(regle())
        self.faite(echeance)
        (suivante,) = self.suivantes(echeance)
        evenement = AuditEvent.objects.get(action=Action.ECHEANCE_CONFORMITE, details__operation="suivante_creee")
        self.assertEqual((evenement.details["regle"], evenement.details["version"]), (CODE, 1))
        self.assertEqual((evenement.objet_type, evenement.objet_id), ("md_conformite.echeanceconformite", str(suivante.pk)))
        self.assertEqual(evenement.acteur_id, self.bob.pk)
        for fuite in ("SOURCE FICTIVE", "VALIDATION FICTIVE", NOTES_PROPRES):
            self.assertNotIn(fuite, str(evenement.details))

    def test_nothing_says_compliant(self):
        echeance = self.echeance_reliee(regle())
        reponse = self.faite(echeance)
        textes = self.messages(reponse) + self.client.get(reverse("liste_echeances_conformite")).content.decode()
        self.assertIsNone(CONFORME.search(textes), "rien ne doit jamais dire « conforme »")


class NothingCreatedTests(Base):
    def test_an_undetermined_engine_creates_nothing_and_explains_why(self):
        r = regle(valide_du=D(2020, 1, 1), valide_au=D(2020, 12, 31))            # plus en vigueur aujourd'hui
        echeance = self.echeance_reliee(r)
        reponse = self.faite(echeance)
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.FAIT)               # elle est bien faite : seule la suite manque
        self.assertEqual(self.suivantes(echeance), [])
        self.assertEqual(EcheanceConformite.objects.count(), 1)
        texte = self.messages(reponse)
        self.assertIn("Aucune échéance suivante n'a été créée", texte)
        self.assertIn("en vigueur", texte)                                       # le motif du moteur
        self.assertFalse(AuditEvent.objects.filter(details__operation="suivante_creee").exists())

    def test_two_overlapping_versions_are_an_ambiguity_nothing_is_created(self):
        regle(version=1)
        deuxieme = regle(version=2, valide_du=D(2021, 1, 1))
        echeance = self.echeance_reliee(deuxieme)
        self.faite(echeance)
        self.assertEqual(EcheanceConformite.objects.count(), 1)

    def test_a_fictitious_rule_gives_nothing_when_the_tests_do_not_allow_it(self):
        echeance = self.echeance_reliee(regle())
        with override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=False):
            reponse = self.faite(echeance)
        self.assertEqual(EcheanceConformite.objects.count(), 1)
        self.assertIn("Aucune échéance suivante n'a été créée", self.messages(reponse))

    def test_a_deadline_without_a_rule_creates_nothing_and_says_so_plainly(self):
        echeance = EcheanceConformite.objects.create(user=self.alice, intitule="Saisie à la main", date_echeance=self.today)
        reponse = self.faite(echeance)
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.FAIT)
        self.assertEqual(EcheanceConformite.objects.count(), 1)
        texte = self.messages(reponse)
        self.assertIn("sans règle", texte)
        self.assertIn("Aucune échéance suivante", texte)
        self.assertIsNone(CONFORME.search(texte))
        self.assertFalse(AuditEvent.objects.filter(details__operation="suivante_creee").exists())

    def test_an_invalid_date_marks_nothing_and_creates_nothing(self):
        echeance = self.echeance_reliee(regle())
        self.client.post(reverse("marquer_echeance_faite", args=[echeance.pk]), {"date_realisation": (self.today + datetime.timedelta(days=1)).isoformat()})
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.A_FAIRE)
        self.assertEqual(EcheanceConformite.objects.count(), 1)


class IdempotenceTests(Base):
    def test_reopening_and_marking_again_never_creates_a_duplicate(self):
        echeance = self.echeance_reliee(regle())
        self.faite(echeance)
        self.rouvrir(echeance)
        reponse = self.faite(echeance)
        self.assertEqual(len(self.suivantes(echeance)), 1)
        self.assertEqual(EcheanceConformite.objects.count(), 2)
        self.assertIn("déjà créée", self.messages(reponse))
        self.assertEqual(AuditEvent.objects.filter(details__operation="suivante_creee").count(), 1)

    def test_marking_done_twice_in_a_row_creates_one_only(self):
        echeance = self.echeance_reliee(regle())
        self.faite(echeance)
        self.faite(echeance)
        self.assertEqual(EcheanceConformite.objects.count(), 2)

    def test_a_deleted_next_deadline_is_created_again_after_reopening(self):
        echeance = self.echeance_reliee(regle())
        self.faite(echeance)
        (premiere,) = self.suivantes(echeance)
        premiere.delete()
        self.rouvrir(echeance)
        self.faite(echeance, date=D(2026, 2, 28))
        (seconde,) = self.suivantes(echeance)
        self.assertNotEqual(seconde.pk, premiere.pk)
        self.assertEqual(seconde.point_de_depart, D(2026, 2, 28))
        self.assertEqual(seconde.date_echeance, D(2027, 2, 28))

    def test_the_second_marking_uses_the_new_date_only_when_nothing_exists_yet(self):
        echeance = self.echeance_reliee(regle())
        self.faite(echeance)
        self.rouvrir(echeance)
        self.faite(echeance, date=D(2026, 3, 15))
        (suivante,) = self.suivantes(echeance)
        self.assertEqual(suivante.point_de_depart, REALISATION)                  # la suivante existante n'est pas réécrite

    def test_deleting_the_previous_one_keeps_the_next_one_and_empties_the_link(self):
        echeance = self.echeance_reliee(regle())
        self.faite(echeance)
        (suivante,) = self.suivantes(echeance)
        echeance.delete()
        suivante.refresh_from_db()
        self.assertIsNone(suivante.precedente)

    def test_the_database_allows_one_next_deadline_per_deadline_but_many_without_link(self):
        r = regle()
        echeance = self.echeance_reliee(r)
        autre = {"user": self.alice, "intitule": "x", "date_echeance": self.today}
        EcheanceConformite.objects.create(precedente=echeance, **autre)
        with self.assertRaises(IntegrityError), transaction.atomic():
            EcheanceConformite.objects.create(precedente=echeance, **autre)
        EcheanceConformite.objects.create(**autre)
        EcheanceConformite.objects.create(**autre)                               # plusieurs sans précédente : permis


class AccessTests(Base):
    def test_another_agency_gets_a_404_and_nothing_is_created(self):
        echeance = self.echeance_reliee(regle())
        self.client.force_login(self.carol)
        self.assertEqual(self.faite(echeance).status_code, 404)
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.A_FAIRE)
        self.assertEqual(EcheanceConformite.objects.count(), 1)

    def test_read_only_user_cannot_mark_done_nor_create_the_next_one(self):
        echeance = self.echeance_reliee(regle())
        self.client.force_login(self.lea)
        self.assertEqual(self.faite(echeance).status_code, 403)
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.A_FAIRE)
        self.assertEqual(EcheanceConformite.objects.count(), 1)

    def test_the_next_deadline_stays_in_the_agency_of_the_person_who_acts(self):
        echeance = self.echeance_reliee(regle())
        self.faite(echeance, client=self.client)
        (suivante,) = self.suivantes(echeance)
        self.assertEqual(suivante.user.membre.organisation, self.alice.membre.organisation)
        self.client.force_login(self.carol)
        self.assertNotIn(suivante.intitule, self.client.get(reverse("liste_echeances_conformite")).content.decode())


class HomeTests(Base):
    def test_the_home_page_counts_the_next_deadline_and_not_the_done_one(self):
        echeance = self.echeance_reliee(regle())
        self.faite(echeance)                                                     # suivante : 31 janvier 2027
        proche = construire_accueil(self.bob, today=D(2027, 1, 15))
        (ligne,) = [ligne for ligne in proche.a_preparer if "conformité" in ligne.texte]
        self.assertEqual(ligne.texte, "1 échéance de conformité à faire d'ici 30 jours")
        self.assertIn("31/01/2027", ligne.detail)
        retard = construire_accueil(self.bob, today=D(2027, 2, 10))
        (ligne,) = [ligne for ligne in retard.urgentes if "conformité" in ligne.texte]
        self.assertEqual(ligne.texte, "1 échéance de conformité en retard")


class FaultTests(Base):
    """Panne de base injectée : page 500 SANS détail, rien de changé (ni échéance à moitié faite, ni suivante), rien d'audité."""

    def verifier_page_500_propre(self, reponse):
        self.assertEqual(reponse.status_code, 500)
        page = reponse.content.decode()
        for fuite in ("secret-disque", "base indisponible", "OperationalError", "Traceback"):
            self.assertNotIn(fuite, page)

    def verifier_rien_n_a_change(self, echeance):
        echeance.refresh_from_db()
        self.assertEqual((echeance.statut, echeance.date_realisation), (EcheanceConformite.A_FAIRE, None))
        self.assertEqual(EcheanceConformite.objects.count(), 1)
        self.assertFalse(AuditEvent.objects.filter(action=Action.ECHEANCE_CONFORMITE).exists())

    def test_a_failure_of_the_engine_leaves_the_deadline_undone(self):
        echeance = self.echeance_reliee(regle())
        with mock.patch("md_conformite.suite.evaluer", side_effect=OperationalError(PANNE)):
            self.verifier_page_500_propre(self.faite(echeance))
        self.verifier_rien_n_a_change(echeance)

    def test_a_failure_while_writing_the_next_deadline_undoes_the_marking_too(self):
        echeance = self.echeance_reliee(regle())
        appels = []
        vraie_ecriture = EcheanceConformite.save

        def ecriture(instance, *args, **kwargs):
            appels.append(instance.pk)
            if len(appels) == 2:                                                 # 1re écriture : le passage à « fait » ; 2e : la suivante
                raise OperationalError(PANNE)
            return vraie_ecriture(instance, *args, **kwargs)

        with mock.patch.object(EcheanceConformite, "save", autospec=True, side_effect=ecriture):
            self.verifier_page_500_propre(self.faite(echeance))
        self.assertEqual(len(appels), 2, "la panne doit avoir été injectée sur l'écriture de la suivante")
        self.verifier_rien_n_a_change(echeance)

    def test_a_database_failure_on_the_insert_of_the_next_deadline_undoes_everything(self):
        echeance = self.echeance_reliee(regle())
        injections = []

        def panne(execute, sql, params, many, context):
            if sql.startswith("INSERT INTO") and "md_conformite_echeanceconformite" in sql:
                injections.append(sql)
                raise OperationalError(PANNE)
            return execute(sql, params, many, context)

        with connection.execute_wrapper(panne):
            reponse = self.faite(echeance)
        transaction.set_rollback(False)
        self.assertEqual(len(injections), 1)
        self.verifier_page_500_propre(reponse)
        self.verifier_rien_n_a_change(echeance)

    def test_a_failure_reading_the_existing_next_deadline_leaves_the_deadline_undone(self):
        echeance = self.echeance_reliee(regle())
        with mock.patch("md_conformite.suite.EcheanceConformite") as modele:       # seulement le module de la suite, pas la vue
            modele.objects.filter.side_effect = OperationalError(PANNE)
            self.verifier_page_500_propre(self.faite(echeance))
        self.verifier_rien_n_a_change(echeance)

    def test_a_real_conflict_of_the_database_keeps_the_transaction_healthy(self):
        # Course réelle : la suivante existe déjà au moment de l'INSERT mais la lecture préalable ne l'a pas vue. La base refuse pour de
        # bon (contrainte d'unicité) : sur PostgreSQL, sans point de sauvegarde, la transaction serait inutilisable.
        echeance = self.echeance_reliee(regle())
        rivale = EcheanceConformite.objects.create(user=self.alice, intitule="Rivale", date_echeance=self.today, precedente=echeance)
        filtre_reel = EcheanceConformite.objects.filter

        def lecture_aveugle(*args, **kwargs):
            if "precedente" in kwargs:
                return EcheanceConformite.objects.none()
            return filtre_reel(*args, **kwargs)

        with mock.patch.object(EcheanceConformite.objects, "filter", side_effect=lecture_aveugle):
            reponse = self.faite(echeance)
        self.assertEqual(reponse.status_code, 302)
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.FAIT)
        self.assertEqual(self.suivantes(echeance), [rivale])
        self.assertIn("n'a pas pu être créée", self.messages(reponse))
        self.assertTrue(AuditEvent.objects.filter(details__operation="faite").exists())   # écrit dans la transaction restée saine

    def test_a_race_on_the_uniqueness_constraint_gives_a_message_not_a_500(self):
        echeance = self.echeance_reliee(regle())
        appels = []
        vraie_ecriture = EcheanceConformite.save

        def ecriture(instance, *args, **kwargs):
            appels.append(instance.pk)
            if len(appels) == 2:
                raise IntegrityError("duplicate key value violates unique constraint")
            return vraie_ecriture(instance, *args, **kwargs)

        with mock.patch.object(EcheanceConformite, "save", autospec=True, side_effect=ecriture):
            reponse = self.faite(echeance)
        self.assertEqual(len(appels), 2)
        self.assertEqual(reponse.status_code, 302)
        echeance.refresh_from_db()
        self.assertEqual(echeance.statut, EcheanceConformite.FAIT)              # le passage à « fait » reste valable
        self.assertEqual(EcheanceConformite.objects.count(), 1)
        texte = self.messages(reponse)
        self.assertIn("n'a pas pu être créée", texte)
        self.assertNotIn("duplicate key", texte)
        self.assertFalse(AuditEvent.objects.filter(details__operation="suivante_creee").exists())
        # la transaction reste saine : l'audit du passage à « fait » a bien été écrit, et on peut rouvrir puis recommencer
        self.assertTrue(AuditEvent.objects.filter(details__operation="faite").exists())
        self.rouvrir(echeance)
        self.faite(echeance)
        self.assertEqual(len(self.suivantes(echeance)), 1)
