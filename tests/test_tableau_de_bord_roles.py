"""Phase D, lot D1 : le tableau de bord tient compte du rôle (gérant, collaborateur, lecture seule), jamais au-delà de leurs permissions réelles."""
import datetime

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from annonces.home import construire_accueil
from core.models import Membre, Organisation, Role
from md_reg.models import FICHE_PROJET_MANDAT
from tests.factories import make

TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)
RACCOURCIS = ("add_mandat_reg", "add_locataire", "add_docGD", "add_dossier_travaux", "add_echeance_conformite")


def membre(nom: str, organisation, role) -> User:
    utilisateur = User.objects.create_user(nom, f"{nom}@agence.fr", "x", first_name=nom.capitalize())
    Membre.objects.filter(user=utilisateur).update(organisation=organisation, role=role)
    return User.objects.get(pk=utilisateur.pk)       # rechargé : la relation `membre` en cache refléterait l'ancien rôle


class RolesBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.agence = Organisation.objects.create(nom="Agence rôles")
        cls.gerant = membre("gerant", cls.agence, Role.GERANT)
        cls.collab = membre("collab", cls.agence, Role.COLLABORATEUR)
        cls.lecteur = membre("lecteur", cls.agence, Role.LECTURE_SEULE)

    def accueil(self, utilisateur) -> str:
        self.client.force_login(utilisateur)
        reponse = self.client.get(reverse("index_annones"))
        self.assertEqual(reponse.status_code, 200)
        return reponse.content.decode()

    def donnees(self):
        """Un mandat expiré de l'agence : l'accueil quitte l'état vide et signale une action requise."""
        FICHE_PROJET_MANDAT.objects.filter(pk=make(FICHE_PROJET_MANDAT, self.gerant).pk).update(date_fin=TODAY - 5 * DAY, is_mandat=True)


class EtatVideSelonLeRoleTests(RolesBase):
    def test_a_writer_is_invited_to_start_with_the_three_creation_actions(self):
        for utilisateur in (self.gerant, self.collab):
            with self.subTest(utilisateur.username):
                html = self.accueil(utilisateur)
                for nom in ("add_mandat_reg", "add_dossier_travaux", "add_docGD"):
                    self.assertIn(reverse(nom), html)

    def test_a_read_only_member_is_never_invited_to_create_what_the_server_would_refuse(self):
        html = self.accueil(self.lecteur)
        for nom in RACCOURCIS:
            self.assertNotIn(reverse(nom), html)
        self.assertIn("n'a encore rien enregistré", html)
        self.assertNotIn("Commençons simplement", html)


class EtatRempliSelonLeRoleTests(RolesBase):
    def setUp(self):
        self.donnees()

    def test_everyone_sees_the_same_alerts_whatever_the_role(self):
        for utilisateur in (self.gerant, self.collab, self.lecteur):
            with self.subTest(utilisateur.username):
                html = self.accueil(utilisateur)
                self.assertIn("Action requise", html)
                self.assertIn("1 mandat expiré", html)

    def test_writers_get_the_quick_creation_shortcuts(self):
        for utilisateur in (self.gerant, self.collab):
            with self.subTest(utilisateur.username):
                html = self.accueil(utilisateur)
                self.assertIn('aria-labelledby="titre-raccourcis"', html)
                for nom in RACCOURCIS:
                    self.assertIn(reverse(nom), html)

    def test_a_read_only_member_gets_no_creation_shortcut_and_is_told_why(self):
        html = self.accueil(self.lecteur)
        self.assertNotIn("titre-raccourcis", html)
        for nom in RACCOURCIS:
            self.assertNotIn(reverse(nom), html)
        self.assertIn("accès en lecture seule", html)

    def test_only_the_manager_gets_the_team_shortcut(self):
        section = self.accueil(self.gerant).split('aria-labelledby="titre-raccourcis"', 1)[1].split("</section>", 1)[0]
        self.assertIn(reverse("equipe_membres"), section)
        for utilisateur in (self.collab, self.lecteur):
            with self.subTest(utilisateur.username):
                self.assertNotIn(reverse("equipe_membres"), self.accueil(utilisateur))

    def test_the_read_only_note_is_shown_to_read_only_members_only(self):
        for utilisateur in (self.gerant, self.collab):
            with self.subTest(utilisateur.username):
                self.assertNotIn("accès en lecture seule", self.accueil(utilisateur))

    def test_the_profile_is_computed_from_the_real_permissions(self):
        for utilisateur, ecrire, equipe in ((self.gerant, True, True), (self.collab, True, False), (self.lecteur, False, False)):
            with self.subTest(utilisateur.username):
                profil = construire_accueil(utilisateur).profil
                self.assertEqual((profil.peut_ecrire, profil.peut_gerer_equipe), (ecrire, equipe))

    def test_the_profile_shows_the_role_label_and_no_one_is_read_only_by_default(self):
        self.assertEqual(construire_accueil(self.lecteur).profil.role_libelle, "Lecture seule")
        self.assertEqual(construire_accueil(self.gerant).profil.role_libelle, "Gérant")

    def test_a_deactivated_member_loses_every_shortcut(self):
        User.objects.filter(pk=self.collab.pk).update(is_active=False)
        profil = construire_accueil(User.objects.get(pk=self.collab.pk)).profil          # rechargé : `is_active` change en base
        self.assertFalse(profil.peut_ecrire)

    def test_the_shortcuts_are_real_links_to_existing_creation_pages(self):
        self.client.force_login(self.gerant)
        for nom in RACCOURCIS:
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)

    def test_the_extra_queries_for_the_profile_do_not_depend_on_the_amount_of_data(self):
        def requetes():
            with CaptureQueriesContext(connection) as contexte:
                construire_accueil(self.gerant)
            return len(contexte)
        construire_accueil(self.gerant)               # réchauffe la relation `membre` (chargée une seule fois par requête)
        avant = requetes()
        for _ in range(5):
            FICHE_PROJET_MANDAT.objects.filter(pk=make(FICHE_PROJET_MANDAT, self.gerant).pk).update(date_fin=TODAY - DAY, is_mandat=True)
        self.assertEqual(requetes(), avant)


class HierarchieDeLaPageTests(RolesBase):
    def test_the_priorities_come_before_the_overview_so_they_are_never_below_the_fold(self):
        self.donnees()
        for utilisateur in (self.gerant, self.collab, self.lecteur):
            with self.subTest(utilisateur.username):
                html = self.accueil(utilisateur)
                self.assertLess(html.index('id="titre-urgent"'), html.index('id="titre-indicateurs"'))

    def test_the_order_is_priorities_then_overview_then_documents_then_shortcuts(self):
        self.donnees()
        html = self.accueil(self.gerant)
        reperes = ['id="titre-urgent"', 'id="titre-preparer"', 'id="titre-indicateurs"', 'id="titre-raccourcis"']
        presents = [r for r in reperes if r in html]
        self.assertGreaterEqual(len(presents), 3)
        self.assertEqual(presents, sorted(presents, key=html.index))      # l'ordre du document est l'ordre déclaré


class AutreAgenceTests(RolesBase):
    def test_a_member_of_another_agency_sees_neither_the_data_nor_the_shortcut_rights_of_this_one(self):
        self.donnees()
        autre = membre("autre", Organisation.objects.create(nom="Autre agence"), Role.LECTURE_SEULE)
        html = self.accueil(autre)
        self.assertNotIn("1 mandat expiré", html)
        self.assertIn("n'a encore rien enregistré", html)


class PermissionsEnUneLectureTests(RolesBase):
    """`role_et_permissions` lit le rôle et ses permissions en une fois ; elle doit toujours donner la même réponse que `peut`."""

    def test_it_agrees_with_peut_for_every_role_and_every_catalogued_permission(self):
        from core.autorisation import peut, role_et_permissions
        from core.catalogue import PERMISSIONS
        for utilisateur in (self.gerant, self.collab, self.lecteur):
            role, permissions = role_et_permissions(utilisateur)
            with self.subTest(utilisateur.username):
                self.assertEqual(role, Membre.objects.get(user=utilisateur).role)
                for code, _libelle in PERMISSIONS:
                    self.assertEqual(code in permissions, peut(utilisateur, code), code)

    def test_it_refuses_by_default_like_peut(self):
        from django.contrib.auth.models import AnonymousUser

        from core.autorisation import role_et_permissions
        sans_agence = User.objects.create_user("sans-agence", "s@x.fr", "x")
        Membre.objects.filter(user=sans_agence).delete()
        sans_agence = User.objects.get(pk=sans_agence.pk)
        inactif = User.objects.create_user("inactif", "i@x.fr", "x", is_active=False)
        for utilisateur in (None, AnonymousUser(), sans_agence, inactif):
            with self.subTest(str(utilisateur)):
                self.assertEqual(role_et_permissions(utilisateur), (None, frozenset()))

    def test_it_reads_the_membership_once(self):
        from core.autorisation import role_et_permissions
        recharge = User.objects.get(pk=self.gerant.pk)
        with CaptureQueriesContext(connection) as contexte:
            role_et_permissions(recharge)
            role_et_permissions(recharge)             # la seconde lecture réutilise la relation chargée
        self.assertEqual(sum('FROM "core_membre"' in q["sql"] for q in contexte.captured_queries), 1)
