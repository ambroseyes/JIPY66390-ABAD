"""Aucun lien affiché par le site ne mène à un refus, une page introuvable ou une erreur, quel que soit le rôle.

On sème les données de démonstration (fictives), puis, pour chaque rôle, on suit les liens du site à partir de l'accueil. Un lien visible
qui répond 403 est un défaut de présentation : une action qu'on ne peut pas faire ne doit pas être proposée.
"""
import re
import secrets
from collections import deque
from datetime import date

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from core.demo import graine
from core.models import Role
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT

LIMITE_PAGES = 400
IGNORES = ("/logout", "/deconnexion", "/static/", "/media/", "/admin/")
LIEN = re.compile(r'href="(/[^"#]*)"')
MOT_DE_PASSE_DE_TEST = f"Essai-{secrets.token_hex(8)}-Xq9"   # tiré à chaque exécution : aucune valeur de mot de passe dans le dépôt


def parcourir_les_liens_depuis_l_accueil(utilisateur):
    """Suit les liens internes depuis l'accueil ; renvoie (liste des (url, statut) refusés ou en erreur, nombre de pages visitées)."""
    client = Client(raise_request_exception=False)
    client.force_login(utilisateur)
    file, vus, refus = deque([reverse("index_annones")]), set(), []
    while file and len(vus) < LIMITE_PAGES:
        url = file.popleft()
        if url in vus or any(i in url for i in IGNORES):
            continue
        vus.add(url)
        reponse = client.get(url)
        if reponse.status_code in (301, 302, 303, 307, 308):
            cible = reponse["Location"]
            if cible.startswith("/"):
                file.append(cible)
        elif reponse.status_code != 200:
            refus.append((url, reponse.status_code))
        elif "text/html" in reponse["Content-Type"]:
            file.extend(lien for lien in LIEN.findall(reponse.content.decode("utf-8", "replace")) if lien not in vus)
    return refus, len(vus)


class LiensSansRefusTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        graine.semer(ecrire=lambda *_a, **_k: None, choisi=MOT_DE_PASSE_DE_TEST)
        # La démonstration n'a pas d'échéance de conformité : on en ajoute une, avec sa pièce, pour que le parcours atteigne ces pages.
        gerant = get_user_model().objects.filter(membre__role=Role.GERANT).order_by("pk").first()
        echeance = EcheanceConformite.objects.create(user=gerant, intitule="Échéance d'essai", date_echeance=date.today())
        FICHE_DOCUMENT.objects.create(user=gerant, name="Pièce d'essai", echeance_conformite=echeance,
                                      fichier=SimpleUploadedFile("piece.pdf", b"%PDF-1.4 essai", content_type="application/pdf"))

    def utilisateur(self, role):
        return get_user_model().objects.filter(membre__role=role).order_by("pk").first()

    def test_the_demo_data_has_an_account_for_each_role_tested(self):
        for role in (Role.GERANT, Role.COLLABORATEUR, Role.LECTURE_SEULE):
            self.assertIsNotNone(self.utilisateur(role), role)

    def test_a_manager_never_sees_a_link_that_leads_to_a_refusal(self):
        refus, visitees = parcourir_les_liens_depuis_l_accueil(self.utilisateur(Role.GERANT))
        self.assertGreater(visitees, 100, "le parcours doit atteindre l'essentiel du site")
        self.assertEqual(refus, [])

    def test_a_collaborator_never_sees_a_link_that_leads_to_a_refusal(self):
        refus, visitees = parcourir_les_liens_depuis_l_accueil(self.utilisateur(Role.COLLABORATEUR))
        self.assertGreater(visitees, 100)
        self.assertEqual(refus, [])

    def test_a_read_only_member_never_sees_a_link_that_leads_to_a_refusal(self):
        refus, visitees = parcourir_les_liens_depuis_l_accueil(self.utilisateur(Role.LECTURE_SEULE))
        self.assertGreater(visitees, 100)
        self.assertEqual(refus, [])


class IndicateurPeutSupprimerTests(TestCase):
    """Règle D9 : seul le gérant supprime ; les gabarits ne proposent la suppression qu'à lui."""

    @classmethod
    def setUpTestData(cls):
        graine.semer(ecrire=lambda *_a, **_k: None, choisi=MOT_DE_PASSE_DE_TEST)

    def indicateur(self, utilisateur):
        from django.contrib.auth.models import AnonymousUser
        from django.test import RequestFactory

        from core.context_processors import droit_de_suppression
        requete = RequestFactory().get("/")
        requete.user = utilisateur if utilisateur is not None else AnonymousUser()
        return droit_de_suppression(requete)["peut_supprimer"]

    def test_only_the_manager_may_delete(self):
        utilisateurs = get_user_model().objects
        for role, attendu in ((Role.GERANT, True), (Role.COLLABORATEUR, False), (Role.LECTURE_SEULE, False)):
            with self.subTest(role=role):
                compte = utilisateurs.filter(membre__role=role).first()
                self.assertIsNotNone(compte, "la démonstration doit fournir un compte de ce rôle")
                self.assertIs(self.indicateur(compte), attendu)

    def test_an_anonymous_visitor_and_an_account_without_membership_may_not_delete(self):
        self.assertIs(self.indicateur(None), False)
        sans_membre = get_user_model()(username="sans-membre")
        sans_membre.sans_agence_automatique = True      # comme le jeu de démonstration : aucune agence créée à l'enregistrement
        sans_membre.set_password(MOT_DE_PASSE_DE_TEST)
        sans_membre.save()
        self.assertIs(self.indicateur(sans_membre), False)

    def test_the_flag_is_available_in_a_rendered_page(self):
        client = Client()
        client.force_login(get_user_model().objects.filter(membre__role=Role.GERANT).first())
        self.assertTrue(client.get(reverse("index_annones")).context["peut_supprimer"])
