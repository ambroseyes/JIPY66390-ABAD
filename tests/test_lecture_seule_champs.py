"""Lecture seule : l'interface désactive les champs ET le serveur refuse l'écriture, même si quelqu'un réactive les champs ou envoie la requête à la main.

Trois niveaux : (1) l'interface (champs désactivés, bouton absent, note) ; (2) le serveur (toute écriture d'un membre en lecture seule est refusée,
sans effet en base) ; (3) l'absence de régression pour un rédacteur (ses champs restent modifiables)."""
import re
from html.parser import HTMLParser

from django.apps import apps
from django.contrib.auth import get_user_model
from django.template import engines
from django.test import Client, SimpleTestCase, TestCase

from core.models import Role
from tests.test_droit_ecriture import COMPTE_PERSONNEL, pages_visitees, semer_le_parcours

PROPRES = {"annonces", "accounts", "core", "md_reg", "md_cptable", "md_etat_lieu", "md_extranet", "md_GED", "md_finance", "md_conformite",
           "md_locative", "md_travaux", "abonnements"}


class Analyse(HTMLParser):
    """Champs d'un formulaire POST, avec leur état : désactivés (par un `fieldset disabled` parent ou par eux-mêmes) ou modifiables."""

    def __init__(self):
        super().__init__()
        self.pile, self.formulaires, self.modifiables = [], [], []
        self.dans_post = 0

    def handle_starttag(self, balise, attrs):
        a = dict(attrs)
        if balise == "form":
            est_post = (a.get("method") or "").lower() == "post"
            self.pile.append(("form", est_post))
            self.dans_post += est_post
            if est_post:
                self.formulaires.append({"action": a.get("action"), "bouton": False})
        elif balise == "fieldset":
            self.pile.append(("fieldset", "disabled" in a))
        elif balise in ("input", "select", "textarea", "button") and self.dans_post:
            if a.get("type") in ("hidden",) or a.get("name") == "csrfmiddlewaretoken":
                return
            if balise == "button" or a.get("type") in ("submit",):
                if (a.get("type") or "submit") == "submit" and "disabled" not in a:
                    self.formulaires[-1]["bouton"] = True
                return
            desactive = "disabled" in a or any(genre == "fieldset" and etat for genre, etat in self.pile)
            if not desactive and "readonly" not in a:
                self.modifiables.append(a.get("name") or a.get("id") or balise)

    def handle_endtag(self, balise):
        if balise in ("form", "fieldset") and self.pile:
            genre, valeur = self.pile.pop()
            if genre == "form":
                self.dans_post -= bool(valeur)


def analyser(html):
    a = Analyse()
    a.feed(html)
    return a


def champs_modifiables_par_page(pages):
    resultat = {}
    for url, html in pages.items():
        if any(m in url for m in COMPTE_PERSONNEL):
            continue
        modifiables = analyser(html).modifiables
        if modifiables:
            resultat[url] = modifiables
    return resultat


class ComposantTests(SimpleTestCase):
    def rendre(self, **contexte):
        from django import forms

        class Exemple(forms.Form):
            nom = forms.CharField()
        return engines["django"].from_string('{% include "composants/formulaire.html" %}').render(
            {"form": Exemple(), "bouton": "Enregistrer", "legende": "La fiche", **contexte})

    def test_a_post_form_is_wrapped_in_a_disabled_fieldset_without_the_right_to_write(self):
        for droit in ({"peut_ecrire": False}, {}):
            with self.subTest(droit):
                self.assertIn('<fieldset class="sans-cadre" disabled>', self.rendre(**droit))

    def test_a_writer_gets_an_enabled_form(self):
        self.assertNotIn("disabled", self.rendre(peut_ecrire=True))

    def test_a_get_form_is_never_disabled(self):
        for droit in ({"peut_ecrire": False}, {"peut_ecrire": True}):
            self.assertNotIn("disabled", self.rendre(methode="get", **droit))

    def test_the_parser_sees_a_disabled_and_an_enabled_field(self):
        """Garde du test lui-même : il doit distinguer un champ désactivé d'un champ modifiable."""
        self.assertEqual(analyser(self.rendre(peut_ecrire=True)).modifiables, ["nom"])
        self.assertEqual(analyser(self.rendre(peut_ecrire=False)).modifiables, [])


class ParcoursTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        semer_le_parcours()

    def pages(self, role):
        return pages_visitees(get_user_model().objects.filter(membre__role=role).order_by("pk").first())

    def test_a_read_only_member_finds_no_editable_field_in_any_form(self):
        pages = self.pages(Role.LECTURE_SEULE)
        self.assertGreater(len(pages), 100)
        self.assertEqual(champs_modifiables_par_page(pages), {})

    def test_the_same_crawl_finds_editable_fields_for_a_writer(self):
        for role in (Role.GERANT, Role.COLLABORATEUR):
            with self.subTest(role.value):
                self.assertGreater(len(champs_modifiables_par_page(self.pages(role))), 15)


class ContournementTests(TestCase):
    """Un membre en lecture seule qui réactive les champs depuis les outils du navigateur, ou envoie la requête à la main, ne modifie rien."""

    @classmethod
    def setUpTestData(cls):
        semer_le_parcours()

    def cibles_d_ecriture(self):
        gerant = get_user_model().objects.filter(membre__role=Role.GERANT).order_by("pk").first()
        cibles = set()
        for url, html in pages_visitees(gerant).items():
            if any(m in url for m in COMPTE_PERSONNEL):
                continue
            analyse = analyser(html)
            for formulaire in analyse.formulaires:
                if formulaire["bouton"]:
                    cibles.add(formulaire["action"] or url)
        return sorted(cible for cible in cibles if cible.startswith("/"))

    def comptage(self):
        return {m._meta.label: m.objects.count() for m in apps.get_models()
                if m._meta.app_label in PROPRES and m._meta.managed}

    def test_every_write_endpoint_offered_to_a_manager_is_refused_to_a_read_only_member_without_effect(self):
        cibles = self.cibles_d_ecriture()
        self.assertGreater(len(cibles), 40, "le parcours du gérant doit atteindre l'essentiel des formulaires d'écriture")
        lecteur = get_user_model().objects.filter(membre__role=Role.LECTURE_SEULE).order_by("pk").first()
        client = Client(raise_request_exception=False)
        client.force_login(lecteur)
        avant = self.comptage()
        acceptees = []
        for cible in cibles:
            reponse = client.post(cible, {"nom": "x", "name": "x", "designation": "x"})
            if reponse.status_code != 403:
                acceptees.append((cible, reponse.status_code))
        self.assertEqual(acceptees, [], "écritures non refusées à un membre en lecture seule")
        self.assertEqual(self.comptage(), avant, "aucune ligne ne doit être créée ni supprimée")

    def test_the_same_endpoints_do_answer_a_writer_so_the_refusal_is_the_role_and_not_a_wrong_address(self):
        collaborateur = get_user_model().objects.filter(membre__role=Role.COLLABORATEUR).order_by("pk").first()
        client = Client(raise_request_exception=False)
        client.force_login(collaborateur)
        reponses = {client.post(c, {}).status_code for c in self.cibles_d_ecriture()[:15]}
        self.assertFalse(reponses <= {403}, "un rédacteur ne doit pas recevoir que des refus")


class LiensDansLesFormulairesTests(TestCase):
    """Un lien « Ajouter … » placé dans un formulaire de saisie (propriétaire du mandat, classeur du document) n'est pas proposé à la lecture seule."""

    @classmethod
    def setUpTestData(cls):
        semer_le_parcours()

    def test_a_read_only_member_is_offered_no_add_link_inside_a_form_page(self):
        pages = pages_visitees(get_user_model().objects.filter(membre__role=Role.LECTURE_SEULE).order_by("pk").first())
        saisies = {u: h for u, h in pages.items() if re.search(r"/(modifier|ajouter)", u) and "<form" in h}
        self.assertGreater(len(saisies), 10)
        fautives = {u: re.findall(r'href="([^"]*/(?:ajouter|add)[^"]*)"', h) for u, h in saisies.items() if re.search(r'href="[^"]*/(?:ajouter|add)', h)}
        self.assertEqual(fautives, {})
