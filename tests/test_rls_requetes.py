"""RLS (SEC-04) : de bout en bout par le middleware et l'ORM, et forme « agence ou auteur » (fiches à agence nullable, hors premier lot)."""
import unittest

import psycopg
from django.db import connection
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse

from comptes.models import ProprieteOrganisation
from core.models import Role
from isolation_rls import contexte, registre, sql
from md_locative.models import FICHE_LOCATAIRE_locat
from tests.factories import make
from tests.support_comptes import ajouter_membre, mot_de_passe
from tests.support_nettoyage import RetireLesMembresCrees
from tests.support_rls import (
    ROLE_EXECUTION,
    DeuxAgences,
    connexion_execution,
    donner_les_droits_au_role_d_execution,
    poser_contexte_brut,
)

POSTGRESQL = connection.vendor == "postgresql"


class _Base(RetireLesMembresCrees, TransactionTestCase):
    def _fixture_teardown(self):
        pass

    def _remettre_en_etat(self):
        for entree in registre.TOUTES:
            sql.desactiver(connection, entree)


@unittest.skipUnless(POSTGRESQL, "RLS : PostgreSQL seulement")
class MiddlewareDeBoutEnBoutTests(_Base):
    def setUp(self):
        super().setUp()
        self.agences = DeuxAgences()
        # Le propriétaire explicite est le SECOND gérant : sans contexte, `proprietaire_de` retomberait sur le gérant le plus ancien (repli silencieux).
        self.ancien = ajouter_membre(self.agences.a, "rls_ancien_" + self.agences.gerant_a.username, Role.GERANT)
        ProprieteOrganisation.objects.filter(organisation=self.agences.a).update(proprietaire=self.ancien)   # propriétaire explicite : le SECOND gérant
        sql.installer_fonctions(connection)
        for entree in registre.LOT_1:
            sql.creer_politiques(connection, entree)
            sql.activer(connection, entree)
        self.addCleanup(self._remettre_en_etat)

    def _client(self, user):
        mdp = mot_de_passe()
        user.set_password(mdp)
        user.save()
        client = Client()
        self.assertTrue(client.login(username=user.username, password=mdp))
        return client

    def _page_organisation(self, user, **reglage):
        with override_settings(RLS_ENABLED=True, **reglage):
            return self._client(user).get(reverse("comptes_organisation"))

    def test_the_owner_page_works_with_rls_on_because_the_context_is_posed(self):
        reponse = self._page_organisation(self.ancien)
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("Transférer la propriété", reponse.content.decode(), "le propriétaire explicite (ligne protégée) est bien lu sous RLS")

    def test_the_other_agency_owner_sees_their_own_row_too(self):
        reponse = self._page_organisation(self.agences.gerant_b)
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("Transférer la propriété", reponse.content.decode())

    def test_a_missing_context_would_hide_the_row_control(self):
        """Contrôle de sensibilité : RLS posé en base mais middleware COUPÉ => la ligne protégée disparaît (fail secure, le repli silencieux joue)."""
        with override_settings(RLS_ENABLED=False):
            reponse = self._client(self.ancien).get(reverse("comptes_organisation"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn("Transférer la propriété", reponse.content.decode())

    def test_an_unscoped_orm_query_inside_a_request_context_stays_in_its_agency(self):
        """Une vue qui oublierait son filtre d'agence (`.all()`) ne voit que l'agence du contexte : c'est la seconde barrière."""
        with contexte.contexte_agence(self.agences.a.pk):
            vues = list(ProprieteOrganisation.objects.values_list("organisation_id", flat=True))
        self.assertEqual(vues, [self.agences.a.pk])
        with contexte.contexte_agence(self.agences.b.pk):
            self.assertEqual(list(ProprieteOrganisation.objects.values_list("organisation_id", flat=True)), [self.agences.b.pk])
        self.assertEqual(ProprieteOrganisation.objects.count(), 0, "sans contexte : aucune ligne, jamais « tout »")

    def test_orm_writes_for_another_agency_are_refused_by_the_database(self):
        from django.db import ProgrammingError, transaction
        from django.utils import timezone
        with contexte.contexte_agence(self.agences.a.pk):
            with self.assertRaises(ProgrammingError) as erreur, transaction.atomic():
                ProprieteOrganisation.objects.create(organisation=self.agences.c, proprietaire=self.agences.gerant_c, depuis=timezone.now())
            self.assertIn("row-level security", str(erreur.exception).lower())


@unittest.skipUnless(POSTGRESQL and ROLE_EXECUTION, "PostgreSQL et RLS_TEST_RUNTIME_ROLE requis")
class FormeAgenceOuAuteurTests(_Base):
    """Fiches à agence nullable (hors lot 1) : la règle de l'application, `agence OU (sans agence ET auteur)`, appliquée par la base."""
    TABLE = "md_locative_fiche_locataire_locat"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        donner_les_droits_au_role_d_execution()

    def setUp(self):
        super().setUp()
        self.agences = DeuxAgences()
        a, b = self.agences.gerant_a, self.agences.gerant_b
        self.fiche_a = make(FICHE_LOCATAIRE_locat, a)
        self.fiche_b = make(FICHE_LOCATAIRE_locat, b)
        self.fiche_a_collegue = make(FICHE_LOCATAIRE_locat, self.agences.gerant_c, organisation=self.agences.a)
        self.fiche_orpheline = make(FICHE_LOCATAIRE_locat, a)
        FICHE_LOCATAIRE_locat.objects.filter(pk=self.fiche_orpheline.pk).update(organisation=None)   # `save` rattache seule : on la détache par UPDATE
        sql.installer_fonctions(connection)
        entree = registre.table_connue(self.TABLE)
        sql.creer_politiques(connection, entree)
        sql.activer(connection, entree)
        self.addCleanup(self._remettre_en_etat)
        self.execution = connexion_execution()
        self.addCleanup(self.execution.close)

    def _ids(self, organisation_id=None, utilisateur_id=None, technique=False):
        with self.execution.cursor() as c:
            poser_contexte_brut(c, organisation_id, utilisateur_id, technique)
            c.execute(f"SELECT id FROM {self.TABLE} ORDER BY id")
            ids = [ligne[0] for ligne in c.fetchall()]
        self.execution.rollback()
        return ids

    def test_agency_rows_and_own_orphan_rows_are_visible_others_are_not(self):
        a = self.agences
        attendu = sorted([self.fiche_a.pk, self.fiche_a_collegue.pk, self.fiche_orpheline.pk])
        self.assertEqual(self._ids(a.a.pk, a.gerant_a.pk), attendu)

    def test_an_orphan_row_is_private_to_its_author(self):
        a = self.agences
        self.assertNotIn(self.fiche_orpheline.pk, self._ids(a.a.pk, a.gerant_c.pk))
        self.assertNotIn(self.fiche_orpheline.pk, self._ids(a.b.pk, a.gerant_b.pk))

    def test_no_context_and_foreign_agency_see_nothing_of_agency_a(self):
        a = self.agences
        self.assertEqual(self._ids(), [])
        self.assertEqual(self._ids(a.b.pk, a.gerant_b.pk), [self.fiche_b.pk])

    def test_cross_agency_write_is_refused_and_update_delete_match_nothing(self):
        a = self.agences
        with self.execution.cursor() as c:
            poser_contexte_brut(c, a.a.pk, a.gerant_a.pk)
            c.execute(f"UPDATE {self.TABLE} SET name = 'x' WHERE id = %s", [self.fiche_b.pk])
            self.assertEqual(c.rowcount, 0)
            c.execute(f"DELETE FROM {self.TABLE} WHERE id = %s", [self.fiche_b.pk])
            self.assertEqual(c.rowcount, 0)
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute(f"UPDATE {self.TABLE} SET organisation_id = %s WHERE id = %s", [a.b.pk, self.fiche_a.pk])
        self.execution.rollback()
        with self.execution.cursor() as c:                      # un auteur ne peut pas non plus s'attribuer une fiche orpheline d'autrui
            poser_contexte_brut(c, a.b.pk, a.gerant_b.pk)
            c.execute(f"UPDATE {self.TABLE} SET user_id = %s WHERE id = %s", [a.gerant_b.pk, self.fiche_orpheline.pk])
            self.assertEqual(c.rowcount, 0)
        self.execution.rollback()
