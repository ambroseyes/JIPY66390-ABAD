"""R3.1 : piste d'audit en ajout seul (ADR-0006) et journalisation des actions sensibles."""
import secrets
import tempfile
import unittest
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import DatabaseError, connection, transaction
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from audit.models import Action, AuditEvent, Resultat
from audit.services import record
from core.models import Membre, Role
from md_cptable.models import FICHE_CLASSE_COMPTABLE
from md_GED.models import FICHE_DOCUMENT
from tests.factories import make

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="abad-test-media-")


def user_with_role(name, role=Role.GERANT):
    user = User.objects.create_user(name, f"{name}@agence.fr")
    Membre.objects.filter(user=user).update(role=role)
    return user


class AppendOnlyTests(TestCase):
    def setUp(self):
        self.event = AuditEvent.objects.create(action=Action.CONNEXION, resultat=Resultat.SUCCES)

    def test_an_existing_event_cannot_be_saved_again(self):
        self.event.resultat = Resultat.ECHEC
        with self.assertRaises(PermissionError):
            self.event.save()

    def test_an_event_cannot_be_deleted(self):
        with self.assertRaises(PermissionError):
            self.event.delete()

    def test_querysets_cannot_update_or_delete(self):
        with self.assertRaises(PermissionError):
            AuditEvent.objects.all().update(resultat=Resultat.ECHEC)
        with self.assertRaises(PermissionError):
            AuditEvent.objects.all().delete()

    def test_the_database_itself_refuses_update_and_delete(self):
        """Contourne l'ORM : seules des requêtes ciblant l'événement créé, jamais une suppression générale."""
        table = AuditEvent._meta.db_table
        statements = (f"UPDATE {table} SET resultat = 'echec' WHERE id = %s",
                      f"DELETE FROM {table} WHERE id = %s")
        for sql in statements:
            # Point de sauvegarde : sur PostgreSQL, une requête refusée abandonne sinon toute la transaction du test.
            with self.subTest(sql=sql.split(" WHERE")[0]), self.assertRaises(DatabaseError), transaction.atomic(), \
                    connection.cursor() as cursor:
                cursor.execute(sql, [self.event.pk])
        self.assertEqual(AuditEvent.objects.filter(pk=self.event.pk, resultat=Resultat.SUCCES).count(), 1)

    @unittest.skipUnless(connection.vendor == "postgresql", "TRUNCATE n'existe pas sur SQLite")
    def test_postgresql_also_refuses_truncate(self):
        with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(f"TRUNCATE {AuditEvent._meta.db_table}")
        self.assertEqual(AuditEvent.objects.filter(pk=self.event.pk).count(), 1)


class RecordServiceTests(TestCase):
    def test_actor_organisation_and_address_come_from_the_request(self):
        user = user_with_role("alice")
        request = RequestFactory().get("/x", REMOTE_ADDR="203.0.113.9")
        request.user = user
        event = record(Action.CONNEXION, request=request)
        self.assertEqual((event.acteur_id, event.organisation_id, event.adresse_ip),
                         (user.pk, user.membre.organisation_id, "203.0.113.9"))

    def test_events_survive_the_deletion_of_their_actor(self):
        user = user_with_role("alice")
        event = record(Action.CONNEXION, user=user)
        user_id = user.pk  # Django remet pk à None après delete()
        user.delete()
        self.assertEqual(AuditEvent.objects.get(pk=event.pk).acteur_id, user_id)

    def test_secrets_are_refused_in_details(self):
        for key in ("password", "mot_de_passe", "token", "jeton", "secret", "cle_privee"):
            with self.subTest(cle=key), self.assertRaises(ValueError):
                record(Action.CONNEXION, details={key: "x"})

    def test_a_failing_audit_write_is_logged_and_never_breaks_the_caller(self):
        with mock.patch("audit.services.AuditEvent.objects.create", side_effect=DatabaseError("hors service")), \
                self.assertLogs("audit", level="ERROR"):
            self.assertIsNone(record(Action.CONNEXION))


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class RecordedEventsTests(TestCase):
    def setUp(self):
        # Le compteur anti-force-brute vit dans le cache : ne pas laisser d'échecs aux autres tests.
        cache.clear()
        self.addCleanup(cache.clear)
        self.client.raise_request_exception = False

    def actions(self):
        return list(AuditEvent.objects.order_by("id").values_list("action", "resultat"))

    def test_successful_and_failed_logins_and_logout(self):
        password = secrets.token_urlsafe(16)
        user = User.objects.create_user("marie@agence.fr", "marie@agence.fr", password)
        self.client.post(reverse("accounts_login"), {"email": "marie@agence.fr", "password": "faux-" + secrets.token_hex(4)})
        self.client.post(reverse("accounts_login"), {"email": "marie@agence.fr", "password": password})
        self.client.post(reverse("accounts_logout"))
        self.assertEqual(self.actions(), [(Action.CONNEXION, Resultat.ECHEC), (Action.CONNEXION, Resultat.SUCCES),
                                          (Action.DECONNEXION, Resultat.SUCCES)])
        failed, ok, _ = AuditEvent.objects.order_by("id")
        self.assertIsNone(failed.acteur_id)             # échec : acteur inconnu
        self.assertEqual(ok.acteur_id, user.pk)

    def test_the_login_never_stores_the_identifier_or_the_password(self):
        secret = "motdepasse-" + secrets.token_hex(4)
        self.client.post(reverse("accounts_login"), {"email": "inconnu@nulle-part.fr", "password": secret})
        stored = " ".join(str(v) for v in AuditEvent.objects.values_list("details", "objet_id", "objet_type"))
        self.assertNotIn(secret, stored)
        self.assertNotIn("inconnu@nulle-part.fr", stored)

    def test_a_locked_login_is_recorded(self):
        for _ in range(5):
            self.client.post(reverse("accounts_login"), {"email": "x@y.fr", "password": "faux-" + secrets.token_hex(4)})
        self.client.post(reverse("accounts_login"), {"email": "x@y.fr", "password": "z"})
        self.assertIn((Action.CONNEXION_BLOQUEE, Resultat.REFUS), self.actions())

    def test_a_deletion_is_recorded_with_the_actor_and_the_object(self):
        manager = user_with_role("chef")
        classe = make(FICHE_CLASSE_COMPTABLE, manager)
        self.client.force_login(manager)
        self.client.post(reverse("supprimer_classe_comptable", args=[classe.pk]))
        event = AuditEvent.objects.get(action=Action.SUPPRESSION)
        self.assertEqual((event.acteur_id, event.resultat, event.organisation_id),
                         (manager.pk, Resultat.SUCCES, manager.membre.organisation_id))
        self.assertEqual(event.details["route"], "supprimer_classe_comptable")
        self.assertEqual((event.objet_type, event.objet_id), ("md_cptable.fiche_classe_comptable", str(classe.pk)))

    def test_a_deletion_page_opened_without_deleting_is_not_recorded_as_a_deletion(self):
        manager = user_with_role("chef")
        classe = make(FICHE_CLASSE_COMPTABLE, manager)
        self.client.force_login(manager)
        self.client.get(reverse("supprimer_classe_comptable", args=[classe.pk]))
        self.assertFalse(AuditEvent.objects.filter(action=Action.SUPPRESSION).exists())

    def test_role_refusals_are_recorded(self):
        collab = user_with_role("collab", Role.COLLABORATEUR)
        reader = user_with_role("lecteur", Role.LECTURE_SEULE)
        classe = make(FICHE_CLASSE_COMPTABLE, collab)
        self.client.force_login(collab)
        self.client.post(reverse("supprimer_classe_comptable", args=[classe.pk]))
        self.client.force_login(reader)
        self.client.post(reverse("add_classe_comptable"), {"designation": "X"})
        refusals = AuditEvent.objects.filter(action=Action.REFUS_ACCES, resultat=Resultat.REFUS)
        self.assertEqual(sorted(refusals.values_list("acteur_id", flat=True)), sorted([collab.pk, reader.pk]))

    def test_a_document_download_is_recorded(self):
        user = user_with_role("alice")
        document = make(FICHE_DOCUMENT, user)
        self.client.force_login(user)
        response = self.client.get(reverse("telecharger_docGD", args=[document.pk]))
        self.assertEqual(response.status_code, 200)
        event = AuditEvent.objects.get(action=Action.TELECHARGEMENT_DOCUMENT)
        self.assertEqual((event.acteur_id, event.objet_type, event.objet_id), (user.pk, "document", str(document.pk)))
        self.assertNotIn(document.name, str(event.details))


class RecordEdgeCaseTests(TestCase):
    def test_empty_or_missing_details_are_stored_as_an_empty_dict(self):
        for details in (None, {}):
            with self.subTest(details=details):
                self.assertEqual(record(Action.CONNEXION, details=details).details, {})

    def test_details_must_be_a_mapping(self):
        for details in (["a"], "texte", 3):
            with self.subTest(details=details), self.assertRaises(ValueError):
                record(Action.CONNEXION, details=details)

    def test_without_request_or_user_the_actor_organisation_and_address_are_empty(self):
        event = record(Action.CONNEXION)
        self.assertEqual((event.acteur_id, event.organisation_id, event.adresse_ip), (None, None, None))

    def test_an_anonymous_request_has_no_actor_and_a_blank_address_is_not_stored(self):
        from django.contrib.auth.models import AnonymousUser
        request = RequestFactory().get("/x", REMOTE_ADDR="")
        request.user = AnonymousUser()
        event = record(Action.CONNEXION, request=request)
        self.assertEqual((event.acteur_id, event.adresse_ip), (None, None))

    def test_a_user_without_agency_has_no_organisation(self):
        user = User.objects.create_user("orphelin", "orphelin@agence.fr")
        Membre.objects.filter(user=user).delete()
        event = record(Action.CONNEXION, user=user)
        self.assertEqual((event.acteur_id, event.organisation_id), (user.pk, None))

    def test_an_unknown_action_is_refused(self):
        with self.assertRaises(ValueError):
            record("action-inventee")


class LockoutBoundaryAuditTests(TestCase):
    """Seuil de blocage : 4 échecs laissent passer, 5 bloquent ; seul le blocage est journalisé comme tel."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.password = secrets.token_urlsafe(16)
        User.objects.create_user("marie@agence.fr", "marie@agence.fr", self.password)

    def _fail(self, times):
        for _ in range(times):
            self.client.post(reverse("accounts_login"), {"email": "marie@agence.fr", "password": "faux-" + secrets.token_hex(4)})

    def test_four_failures_do_not_lock(self):
        self._fail(4)
        response = self.client.post(reverse("accounts_login"), {"email": "marie@agence.fr", "password": self.password})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(AuditEvent.objects.filter(action=Action.CONNEXION_BLOQUEE).exists())
        self.assertEqual(AuditEvent.objects.filter(action=Action.CONNEXION, resultat=Resultat.ECHEC).count(), 4)

    def test_five_failures_lock_and_the_sixth_attempt_is_recorded_as_blocked(self):
        self._fail(5)
        self.client.post(reverse("accounts_login"), {"email": "marie@agence.fr", "password": self.password})
        self.assertEqual(AuditEvent.objects.filter(action=Action.CONNEXION, resultat=Resultat.ECHEC).count(), 5)
        self.assertEqual(AuditEvent.objects.filter(action=Action.CONNEXION_BLOQUEE).count(), 1)
        self.assertFalse(AuditEvent.objects.filter(action=Action.CONNEXION, resultat=Resultat.SUCCES).exists())


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class DeletionAccuracyTests(TestCase):
    def test_a_refused_deletion_that_redirects_is_not_recorded_as_a_deletion(self):
        """La GED refuse de supprimer un classeur non vide puis redirige : aucune suppression n'a eu lieu."""
        from md_GED.models import FICHE_CLASSEUR
        manager = user_with_role("chef")
        classeur = make(FICHE_CLASSEUR, manager)
        document = make(FICHE_DOCUMENT, manager)
        FICHE_DOCUMENT.objects.filter(pk=document.pk).update(classeur=classeur)
        self.client.force_login(manager)
        response = self.client.post(reverse("supprimer_classGD", args=[classeur.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(FICHE_CLASSEUR.objects.filter(pk=classeur.pk).exists())
        self.assertFalse(AuditEvent.objects.filter(action=Action.SUPPRESSION).exists())
