"""P5.4 : deux clics simultanés sur « faite » ne créent qu'UNE échéance suivante (concurrence réelle, PostgreSQL seulement).

SQLite verrouille toute la base et ne prouve rien ici : le test n'a de sens que sur PostgreSQL, où `select_for_update` verrouille la ligne.
Règles FICTIVES : aucune règle légale.
"""
import datetime
import itertools
import threading
import unittest
import uuid

from django.contrib.auth.models import User
from django.db import connection, connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from audit.models import Action, AuditEvent
from md_conformite.models import MARQUE_FICTIVE, EcheanceConformite, RegleConformite

D = datetime.date
REALISATION = D(2026, 1, 31)
DELAI_MAXIMAL = 60   # secondes : un fil qui ne rend pas la main est un échec, pas un blocage de la suite


def regle_fictive():
    return RegleConformite.objects.create(
        code=f"regle-fictive-concurrence-{uuid.uuid4().hex[:8]}", version=1, profil="profil-fictif", intitule=f"{MARQUE_FICTIVE} Règle de concurrence",
        fictive=True, periodicite_mois=12, source="SOURCE FICTIVE : exemple de test", date_consultation=D(2020, 1, 10),
        reference_validation="VALIDATION FICTIVE DE TEST", date_validation=D(2020, 2, 1), valide_du=D(2020, 1, 1),
        statut=RegleConformite.VALIDEE)


class BaseConcurrence(TransactionTestCase):
    def _fixture_teardown(self):
        # Le nettoyage habituel d'un TransactionTestCase vide aussi le journal d'audit, que PostgreSQL protège (table en ajout seul) :
        # il échouerait. Comme les autres tests de ce type, on supprime ici seulement les lignes du test (tearDown).
        pass

    def tearDown(self):
        User.objects.filter(pk=self.alice.pk).delete()   # emporte en cascade l'agence et les échéances ; l'audit n'est jamais supprimé

    def setUp(self):
        nom = f"alice-{uuid.uuid4().hex[:8]}"
        self.alice = User.objects.create_user(nom, f"{nom}@agence-a.fr")   # gérante de son agence
        self.echeance = EcheanceConformite.objects.create(
            user=self.alice, intitule="Contrôle périodique fictif", date_echeance=timezone.localdate(), regle=regle_fictive(),
            point_de_depart=D(2025, 1, 31))

    def cliquer_ensemble(self, nombre, action):
        """Lance `action(client)` dans `nombre` fils qui partent ensemble ; renvoie leurs réponses (ou l'exception levée)."""
        depart = threading.Barrier(nombre, timeout=DELAI_MAXIMAL)
        resultats = [None] * nombre

        def clic(i):
            try:
                client = Client(raise_request_exception=False)
                client.force_login(self.alice)
                depart.wait()
                resultats[i] = action(client)
            except Exception as erreur:  # noqa: BLE001 - on veut VOIR toute panne d'un fil, pas la perdre
                resultats[i] = erreur
            finally:
                connections.close_all()   # la connexion de CE fil : sans cela, la base de test ne peut pas être supprimée

        fils = [threading.Thread(target=clic, args=(i,)) for i in range(nombre)]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(DELAI_MAXIMAL)
        self.assertFalse(any(fil.is_alive() for fil in fils), "un clic ne s'est jamais terminé (verrou bloqué ?)")
        return resultats

    def faite(self, client):
        return client.post(reverse("marquer_echeance_faite", args=[self.echeance.pk]), {"date_realisation": REALISATION.isoformat()})


@unittest.skipUnless(connection.vendor == "postgresql", "la concurrence réelle ne se prouve que sur PostgreSQL")
@override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
class DeuxClicsSimultanesTests(BaseConcurrence):
    def test_two_simultaneous_clicks_create_exactly_one_next_deadline_and_no_error(self):
        reponses = self.cliquer_ensemble(2, self.faite)
        for r in reponses:
            self.assertNotIsInstance(r, Exception, r)
            self.assertEqual(r.status_code, 302, "aucun clic ne doit finir en erreur")
        self.assertEqual(EcheanceConformite.objects.filter(precedente=self.echeance).count(), 1)
        self.assertEqual(EcheanceConformite.objects.count(), 2)
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.date_realisation), (EcheanceConformite.FAIT, REALISATION))

    def test_only_one_of_the_two_clicks_is_audited_as_done_and_one_successor_is_audited(self):
        self.cliquer_ensemble(2, self.faite)
        successeurs = [str(pk) for pk in EcheanceConformite.objects.filter(precedente=self.echeance).values_list("pk", flat=True)]
        evenements = AuditEvent.objects.filter(action=Action.ECHEANCE_CONFORMITE, objet_id__in=[str(self.echeance.pk), *successeurs])
        faites = [e for e in evenements if e.details.get("operation") == "faite"]
        creees = [e for e in evenements if e.details.get("operation") == "suivante_creee"]
        self.assertEqual((len(faites), len(creees)), (1, 1))

    def test_five_simultaneous_clicks_still_create_a_single_successor(self):
        reponses = self.cliquer_ensemble(5, self.faite)
        self.assertTrue(all(not isinstance(r, Exception) and r.status_code == 302 for r in reponses), reponses)
        self.assertEqual(EcheanceConformite.objects.filter(precedente=self.echeance).count(), 1)

    def test_a_click_on_done_racing_with_a_reopening_never_leaves_two_successors(self):
        numeros = itertools.count(1)
        verrou = threading.Lock()

        def action(client):
            with verrou:
                numero = next(numeros)
            if numero % 2:
                return self.faite(client)
            return client.post(reverse("rouvrir_echeance_conformite", args=[self.echeance.pk]))
        for _ in range(3):
            reponses = self.cliquer_ensemble(4, action)
            self.assertTrue(all(not isinstance(r, Exception) and r.status_code == 302 for r in reponses), reponses)
        self.assertLessEqual(EcheanceConformite.objects.filter(precedente=self.echeance).count(), 1)


@unittest.skipUnless(connection.vendor == "postgresql", "la concurrence réelle ne se prouve que sur PostgreSQL")
@override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
class CasLimitesTests(BaseConcurrence):
    """Entrées vides, invalides ou en limite, y compris quand elles arrivent en même temps."""

    def cliquer_avec(self, corps, nombre=2):
        return self.cliquer_ensemble(nombre, lambda client: client.post(
            reverse("marquer_echeance_faite", args=[self.echeance.pk]), corps))

    def verifier_rien_ne_change(self, reponses):
        for r in reponses:
            self.assertNotIsInstance(r, Exception, r)
            self.assertEqual(r.status_code, 302)
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.date_realisation), (EcheanceConformite.A_FAIRE, None))
        self.assertEqual(EcheanceConformite.objects.count(), 1)

    def verifier_fait_aujourd_hui_une_seule_suivante(self, reponses):
        for r in reponses:
            self.assertNotIsInstance(r, Exception, r)
            self.assertEqual(r.status_code, 302)
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.date_realisation), (EcheanceConformite.FAIT, timezone.localdate()))
        self.assertEqual(EcheanceConformite.objects.filter(precedente=self.echeance).count(), 1)

    def test_simultaneous_clicks_without_a_date_mean_today_and_create_one_successor(self):
        self.verifier_fait_aujourd_hui_une_seule_suivante(self.cliquer_avec({}))

    def test_simultaneous_clicks_with_an_empty_date_mean_today_and_create_one_successor(self):
        self.verifier_fait_aujourd_hui_une_seule_suivante(self.cliquer_avec({"date_realisation": ""}))

    def test_simultaneous_clicks_with_an_invalid_date_change_nothing(self):
        self.verifier_rien_ne_change(self.cliquer_avec({"date_realisation": "31/31/2026"}))

    def test_simultaneous_clicks_with_a_future_date_change_nothing(self):
        demain = timezone.localdate() + datetime.timedelta(days=1)
        self.verifier_rien_ne_change(self.cliquer_avec({"date_realisation": demain.isoformat()}))

    def test_a_done_date_of_today_is_the_boundary_and_is_accepted_once(self):
        reponses = self.cliquer_avec({"date_realisation": timezone.localdate().isoformat()})
        self.assertTrue(all(not isinstance(r, Exception) and r.status_code == 302 for r in reponses), reponses)
        self.echeance.refresh_from_db()
        self.assertEqual((self.echeance.statut, self.echeance.date_realisation), (EcheanceConformite.FAIT, timezone.localdate()))
        self.assertEqual(EcheanceConformite.objects.filter(precedente=self.echeance).count(), 1)

    def test_a_second_click_after_the_first_has_finished_creates_nothing_more(self):
        self.faite(client_connecte(self.alice))
        self.faite(client_connecte(self.alice))
        self.assertEqual(EcheanceConformite.objects.filter(precedente=self.echeance).count(), 1)

    def test_simultaneous_clicks_on_a_deadline_without_a_rule_create_no_successor(self):
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(regle=None, point_de_depart=None)
        reponses = self.cliquer_ensemble(3, self.faite)
        self.assertTrue(all(not isinstance(r, Exception) and r.status_code == 302 for r in reponses), reponses)
        self.assertEqual(EcheanceConformite.objects.count(), 1)

    def test_simultaneous_clicks_on_a_deadline_that_does_not_exist_are_all_not_found(self):
        reponses = self.cliquer_ensemble(2, lambda client: client.post(
            reverse("marquer_echeance_faite", args=[self.echeance.pk + 9999]), {"date_realisation": REALISATION.isoformat()}))
        self.assertTrue(all(not isinstance(r, Exception) and r.status_code == 404 for r in reponses), reponses)


def client_connecte(utilisateur):
    client = Client(raise_request_exception=False)
    client.force_login(utilisateur)
    return client
