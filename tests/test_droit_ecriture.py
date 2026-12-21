"""Phases D2 et D3 : `peut_ecrire`, l'indicateur de droit partagé par tous les gabarits (comme `peut_supprimer`), et ce que chaque rôle se voit proposer."""
import re
import secrets
from collections import deque
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from core.catalogue import DONNEES_ECRIRE, ROLES_SYSTEME, permissions_du_role_systeme
from core.context_processors import droits_d_ecriture
from core.demo import graine
from core.models import Membre, Organisation, Role, RoleDefini
from md_conformite.models import EcheanceConformite
from md_GED.models import FICHE_DOCUMENT


def utilisateur(nom: str, role) -> User:
    cree = User.objects.create_user(nom, f"{nom}@droits.fr", "x")
    Membre.objects.filter(user=cree).update(organisation=Organisation.objects.create(nom=f"Agence {nom}"), role=role)
    return User.objects.get(pk=cree.pk)


def indicateur(user) -> bool:
    requete = RequestFactory().get("/")
    requete.user = user
    return droits_d_ecriture(requete)["peut_ecrire"]


class IndicateurPeutEcrireTests(TestCase):
    def test_a_manager_and_a_collaborator_may_write_a_read_only_member_may_not(self):
        self.assertIs(indicateur(utilisateur("chef", Role.GERANT)), True)
        self.assertIs(indicateur(utilisateur("collab", Role.COLLABORATEUR)), True)
        self.assertIs(indicateur(utilisateur("lecteur", Role.LECTURE_SEULE)), False)

    def test_a_visitor_a_request_without_user_and_an_account_without_agency_may_not(self):
        self.assertIs(indicateur(AnonymousUser()), False)
        requete = RequestFactory().get("/")
        self.assertIs(droits_d_ecriture(requete)["peut_ecrire"], False)
        sans_agence = User.objects.create_user("sans-agence-d2", "s@droits.fr", "x")
        Membre.objects.filter(user=sans_agence).delete()
        self.assertIs(indicateur(User.objects.get(pk=sans_agence.pk)), False)

    def test_an_unknown_role_code_grants_nothing(self):
        self.assertEqual(permissions_du_role_systeme("role-inconnu"), frozenset())

    def test_it_costs_no_query_once_the_membership_is_loaded(self):
        lecteur = utilisateur("lecteur-sql", Role.LECTURE_SEULE)
        lecteur.membre                           # la relation est chargée une fois par requête (navigation, autres processeurs)
        with self.assertNumQueries(0):
            indicateur(lecteur)

    def test_the_catalogue_constant_still_matches_the_roles_stored_in_the_database(self):
        """Dérive : l'indicateur lit le catalogue (sans requête) alors que `peut` lit la base ; les deux doivent dire la même chose."""
        for role, attendues in ROLES_SYSTEME.items():
            with self.subTest(role.value):
                stockees = set(RoleDefini.objects.get(organisation__isnull=True, code=role.value).permissions.values_list("code", flat=True))
                self.assertEqual(stockees, set(attendues))
                self.assertEqual(DONNEES_ECRIRE in stockees, DONNEES_ECRIRE in permissions_du_role_systeme(role.value))

    def test_the_flag_is_available_in_every_rendered_page(self):
        for role, attendu in ((Role.GERANT, True), (Role.COLLABORATEUR, True), (Role.LECTURE_SEULE, False)):
            with self.subTest(role.value):
                self.client.force_login(utilisateur(f"page-{role.value}", role))
                self.assertIs(self.client.get(reverse("index_annones")).context["peut_ecrire"], attendu)


# --- parcours : ce que chaque rôle se voit proposer -------------------------------------------------------------------------------

IGNORES = ("/logout", "/deconnexion", "/static/", "/media/", "/admin/")
LIEN = re.compile(r'href="(/[^"#]*)"')
LIEN_D_ECRITURE = re.compile(r"/(ajouter|ajout|add)(?![a-z])|/transforme-mandat|/reglement(?![a-z])")
PAGE_DE_FORMULAIRE = re.compile(r"/(ajouter|ajout|add|modifier|reglement|transforme-mandat)")
MOT_DE_PASSE_DE_TEST = f"Essai-{secrets.token_hex(8)}-Xq9"     # tiré à chaque exécution : aucune valeur de mot de passe dans le dépôt


def semer_le_parcours():
    """Données de démonstration, plus une échéance de conformité avec sa pièce : la démonstration n'en a pas, et sans elles le parcours
    n'atteindrait pas ces pages (lignes d'échéances, détail, ajout de pièce)."""
    graine.semer(ecrire=lambda *_a, **_k: None, choisi=MOT_DE_PASSE_DE_TEST)
    gerant = get_user_model().objects.filter(membre__role=Role.GERANT).order_by("pk").first()
    echeance = EcheanceConformite.objects.create(user=gerant, intitule="Échéance d'essai", date_echeance=date.today())
    FICHE_DOCUMENT.objects.create(user=gerant, name="Pièce d'essai", echeance_conformite=echeance,
                                  fichier=SimpleUploadedFile("piece.pdf", b"%PDF-1.4 essai", content_type="application/pdf"))


def pages_visitees(utilisateur, limite=400):
    """Suit les liens depuis l'accueil comme `test_liens_sans_refus` ; renvoie {url: html} des pages 200."""
    client = Client(raise_request_exception=False)
    client.force_login(utilisateur)
    file, pages = deque([reverse("index_annones")]), {}
    while file and len(pages) < limite:
        url = file.popleft()
        if url in pages or any(i in url for i in IGNORES):
            continue
        reponse = client.get(url)
        if reponse.status_code in (301, 302, 303, 307, 308) and reponse["Location"].startswith("/"):
            file.append(reponse["Location"])
        elif reponse.status_code == 200 and "text/html" in reponse["Content-Type"]:
            pages[url] = reponse.content.decode("utf-8", "replace")
            file.extend(lien for lien in LIEN.findall(pages[url]) if lien not in pages)
    return pages


def liens_d_ecriture(pages):
    """{page: liens d'écriture proposés}, hors pages qui sont elles-mêmes un formulaire (leur « Annuler » ou « Ajouter un classeur » n'y change rien)."""
    trouves = {}
    for url, html in pages.items():
        if PAGE_DE_FORMULAIRE.search(url):
            continue
        liens = sorted(set(lien for lien in LIEN.findall(html) if LIEN_D_ECRITURE.search(lien)))
        if liens:
            trouves[url] = liens
    return trouves


class ParcoursSelonLeDroitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        semer_le_parcours()

    def pages(self, role):
        return pages_visitees(get_user_model().objects.filter(membre__role=role).order_by("pk").first())

    def test_a_read_only_member_is_offered_no_link_to_create_or_register(self):
        pages = self.pages(Role.LECTURE_SEULE)
        self.assertGreater(len(pages), 100, "le parcours doit atteindre l'essentiel du site")
        self.assertEqual(liens_d_ecriture(pages), {})

    def test_the_crawl_does_detect_those_links_for_a_writer(self):
        """Garde-fou du test précédent : si le parcours ne voyait rien pour un rédacteur, son verdict « aucun lien » ne prouverait rien."""
        for role in (Role.GERANT, Role.COLLABORATEUR):
            with self.subTest(role.value):
                trouves = liens_d_ecriture(self.pages(role))
                self.assertGreater(len(trouves), 20, "les listes et les accueils de module proposent des ajouts")


FORMULAIRE_POST = re.compile(r'(<form\b[^>]*method="post"[^>]*>)(.*?)</form>', re.I | re.S)
COMPTE_PERSONNEL = ("logout", "deconnexion", "/accounts/", "mon-compte", "mon_compte", "password", "/compte/")


def formulaires_d_ecriture(pages):
    """{page: nb} des formulaires POST qu'on peut soumettre (ils contiennent un bouton) ; hors compte personnel (déconnexion, mot de passe, profil).

    Un formulaire sans bouton (page de saisie ouverte en lecture seule) ne peut pas être envoyé : il n'est pas compté."""
    trouves = {}
    for url, html in pages.items():
        if any(m in url for m in COMPTE_PERSONNEL):
            continue
        nb = sum(1 for balise, corps in FORMULAIRE_POST.findall(html)
                 if 'type="submit"' in corps and not any(m in balise for m in COMPTE_PERSONNEL))
        if nb:
            trouves[url] = nb
    return trouves


class FormulairesSelonLeDroitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        semer_le_parcours()

    def pages(self, role):
        return pages_visitees(get_user_model().objects.filter(membre__role=role).order_by("pk").first())

    def test_a_read_only_member_is_offered_no_form_that_saves_or_acts(self):
        pages = self.pages(Role.LECTURE_SEULE)
        self.assertGreater(len(pages), 100)
        self.assertEqual(formulaires_d_ecriture(pages), {})

    def test_the_same_crawl_finds_such_forms_for_a_writer(self):
        for role in (Role.GERANT, Role.COLLABORATEUR):
            with self.subTest(role.value):
                self.assertGreater(len(formulaires_d_ecriture(self.pages(role))), 20)

    def test_a_read_only_member_who_opens_an_edit_page_is_told_it_is_read_only(self):
        pages = self.pages(Role.LECTURE_SEULE)
        saisies = [url for url in pages if re.search(r"/(modifier|ajouter|ajout)\b|/modifier-", url) and "<form" in pages[url]]
        self.assertGreater(len(saisies), 10, "le parcours atteint des pages de saisie par les liens « Modifier »")
        sans_note = [url for url in saisies if "lecture seule" not in pages[url]]
        self.assertEqual(sans_note, [])
