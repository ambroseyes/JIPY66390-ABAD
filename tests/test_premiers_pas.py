"""Arrivée dans l'application : premiers pas adaptés au type de compte, liens vivants, états vides, profil progressif réutilisé."""
import re

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from annonces.home import construire_accueil
from annonces.premiers_pas import ETAPES_MAX, premiers_pas
from core.models import Role
from tests.factories import make
from tests.juridique import cgu_publiee, donnees_acceptation
from tests.support_graphe import BaseGraphe
from tests.test_inscription_parcours import MOT_DE_PASSE, PARCOURS
from md_GED.models import FICHE_DOCUMENT

TYPES = {"accounts_register_particulier": "personnel", "accounts_register_pro": "professionnel", "accounts_register_entrep": "entreprise"}


def pleins_droits(type_compte, **surcharge):
    return premiers_pas(type_compte, **{"profil_complet": False, "peut_ecrire": True, "peut_gerer_equipe": True, **surcharge})


class SelonLeTypeTests(SimpleTestCase):
    def cles(self, type_compte, **surcharge):
        return [etape.cle for etape in pleins_droits(type_compte, **surcharge).etapes]

    def test_each_type_gets_its_own_steps_starting_with_the_profile(self):
        self.assertEqual(self.cles("personnel"), ["profil", "bien", "locataire", "document"])
        self.assertEqual(self.cles("professionnel"), ["profil", "mandat", "bien", "locataire"])
        self.assertEqual(self.cles("entreprise"), ["profil", "mandat", "bien", "equipe"])

    def test_an_unknown_type_gets_a_generic_start_never_an_error(self):
        self.assertEqual(self.cles(""), ["profil", "mandat", "bien", "document"])

    def test_a_professional_profile_step_opens_the_professional_screen_an_individual_one_the_personal_screen(self):
        self.assertEqual(pleins_droits("personnel").etapes[0].url_name, "profils_informations")
        self.assertEqual(pleins_droits("entreprise").etapes[0].url_name, "profils_professionnel")

    def test_creation_steps_need_the_right_to_write_and_the_team_step_the_right_to_manage_it(self):
        self.assertEqual(self.cles("entreprise", peut_ecrire=False, peut_gerer_equipe=False), ["profil"])
        self.assertNotIn("equipe", self.cles("entreprise", peut_gerer_equipe=False))
        self.assertNotIn("equipe", self.cles("professionnel"))

    def test_the_list_never_exceeds_the_limit_and_a_complete_profile_is_marked_done(self):
        for type_compte in ("personnel", "professionnel", "entreprise", ""):
            self.assertLessEqual(len(pleins_droits(type_compte).etapes), ETAPES_MAX)
        self.assertTrue(pleins_droits("personnel", profil_complet=True).etapes[0].faite)
        self.assertFalse(pleins_droits("personnel").etapes[0].faite)


class ArriveeApresInscriptionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cgu = cgu_publiee()

    def arriver(self, nom):
        donnees = PARCOURS[nom]
        self.client.logout()
        self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu)})
        self.client.post(reverse("accounts_login"), {"email": donnees["email"], "password": MOT_DE_PASSE})
        return self.client.get(reverse("index_annones"))

    def test_each_new_account_sees_the_steps_of_its_type(self):
        attendus = {"accounts_register_particulier": "démarrez avec vos biens", "accounts_register_pro": "démarrez avec vos mandats",
                    "accounts_register_entrep": "mettez votre entreprise en route"}
        for nom, titre in attendus.items():
            with self.subTest(type=nom):
                page = self.arriver(nom)
                self.assertEqual(page.status_code, 200)
                self.assertContains(page, titre)
                self.assertContains(page, "Compléter votre profil")

    def test_every_link_of_the_welcome_steps_resolves_for_that_user(self):
        for nom in PARCOURS:
            with self.subTest(type=nom):
                page = self.arriver(nom)
                section = page.content.decode().split('id="titre-premiers-pas"')[1].split("</section>")[0]
                liens = re.findall(r'<a class="bouton[^"]*" href="([^"]+)"', section)
                self.assertGreaterEqual(len(liens), 3)
                for lien in liens:
                    reponse = self.client.get(lien)
                    self.assertIn(reponse.status_code, (200, 302), lien)
                    if reponse.status_code == 302:
                        self.assertNotIn(reverse("accounts_login"), reponse["Location"], lien)

    def test_the_welcome_page_adds_no_navigation_no_inline_style_in_the_steps_and_the_profile_gauge(self):
        page = self.arriver("accounts_register_pro")
        texte = page.content.decode()
        self.assertEqual(texte.count('aria-label="Navigation principale"'), 1)     # le pied de page a son propre repère (mentions légales publiées par cgu_publiee)
        self.assertNotIn("<nav", texte.split("<main")[1].split("</main>")[0])      # aucun repère de navigation ajouté dans le contenu
        section = texte.split('id="titre-premiers-pas"')[1].split("</section>")[0]
        self.assertNotIn("style=", section)
        self.assertContains(page, 'role="progressbar"')
        self.assertContains(page, "complété")

    def test_the_profile_step_comes_from_the_progressive_profile_and_reflects_what_signup_already_collected(self):
        from profils.completude import progression
        page = self.arriver("accounts_register_particulier")
        utilisateur = User.objects.get(email=PARCOURS["accounts_register_particulier"]["email"])
        self.assertFalse(progression(utilisateur).complet)
        self.assertContains(page, f"<strong>{progression(utilisateur).pourcentage} %</strong> complété")


class EtatsDeLAccueilTests(BaseGraphe):
    def test_a_read_only_member_gets_the_profile_step_and_no_creation_link(self):
        accueil = construire_accueil(self.lecteur)
        self.assertEqual([e.cle for e in accueil.premiers_pas.etapes], ["profil"])
        self.client.force_login(self.lecteur)
        page = self.client.get(reverse("index_annones"))
        self.assertContains(page, "Votre agence n'a encore rien enregistré")
        self.assertNotContains(page, reverse("add_bien"))

    def test_a_writer_with_an_empty_space_gets_the_creation_steps(self):
        accueil = construire_accueil(self.moi)
        self.assertIn("bien", [e.cle for e in accueil.premiers_pas.etapes])

    def test_the_steps_disappear_once_the_space_holds_data(self):
        make(FICHE_DOCUMENT, self.moi)
        self.assertIsNone(construire_accueil(self.moi).premiers_pas)
        self.client.force_login(self.moi)
        self.assertNotContains(self.client.get(reverse("index_annones")), "titre-premiers-pas")

    def test_the_other_agency_data_never_hides_the_steps(self):
        make(FICHE_DOCUMENT, self.etranger)
        self.assertIsNotNone(construire_accueil(self.moi).premiers_pas)

    def test_a_user_without_agency_role_still_gets_a_page(self):
        self.client.force_login(self.moi)
        self.assertEqual(self.client.get(reverse("index_annones")).status_code, 200)
