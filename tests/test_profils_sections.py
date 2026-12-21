"""Registre des sections des paramètres du compte : sept emplacements, extensible, inertes tant que personne ne les branche."""
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from profils import sections
from profils.sections import Section, enregistrer_section, sections_du_compte

User = get_user_model()
ORDRE = ["informations_personnelles", "profil_professionnel", "organisation", "methodes_connexion", "securite", "offre_abonnement", "evolution_compte"]


class RegistreTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ines", "ines@exemple.test")
        patcher = mock.patch.dict(sections._REGISTRE, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_seven_sections_in_the_documented_order(self):
        self.assertEqual([s.cle for s in sections_du_compte(self.user)], ORDRE)

    def test_the_seven_sections_are_plugged_to_real_screens(self):
        par_cle = {s.cle: s for s in sections_du_compte(self.user)}
        self.assertEqual(len(par_cle), 7)
        self.assertEqual(par_cle["informations_personnelles"].url, reverse("profils_informations"))
        self.assertEqual(par_cle["methodes_connexion"].url, reverse("identites_methodes"))
        self.assertEqual(par_cle["offre_abonnement"].url, reverse("offre_abonnement"))
        self.assertEqual(par_cle["evolution_compte"].url, reverse("comptes_evolution"))
        self.assertTrue(all(section.disponible for section in par_cle.values()))

    def test_another_app_can_plug_its_section_by_key(self):
        enregistrer_section(Section(cle="methodes_connexion", libelle="Méthodes de connexion", icone="cles", url_name="accounts_mon_compte"))
        section = next(s for s in sections_du_compte(self.user) if s.cle == "methodes_connexion")
        self.assertTrue(section.disponible)
        self.assertEqual(section.url, reverse("accounts_mon_compte"))

    def test_a_section_with_an_unknown_route_stays_inert_instead_of_breaking_the_page(self):
        enregistrer_section(Section(cle="securite", libelle="Sécurité", icone="securite", url_name="route_qui_nexiste_pas"))
        section = next(s for s in sections_du_compte(self.user) if s.cle == "securite")
        self.assertFalse(section.disponible)
        self.assertEqual(self.client.get(reverse("accounts_mon_compte")).status_code, 302)   # anonyme : la page répond encore

    def test_a_condition_hides_a_section_for_those_it_does_not_concern(self):
        enregistrer_section(Section(cle="organisation", libelle="Organisation", icone="equipe", url_name="accounts_mon_compte",
                                    condition=lambda user: False))
        self.assertNotIn("organisation", [s.cle for s in sections_du_compte(self.user)])

    def test_the_active_section_is_flagged(self):
        actives = [s.cle for s in sections_du_compte(self.user, active="profil_professionnel") if s.active]
        self.assertEqual(actives, ["profil_professionnel"])

    def test_a_new_key_is_inserted_by_its_order(self):
        enregistrer_section(Section(cle="extra", libelle="Extra", icone="aide", url_name="accounts_mon_compte", ordre=15))
        cles = [s.cle for s in sections_du_compte(self.user)]
        self.assertEqual(cles.index("extra"), 1)    # entre « Informations personnelles » (10) et « Profil professionnel » (20)

    def test_sections_are_frozen(self):
        with self.assertRaises(AttributeError):
            sections_du_compte(self.user)[0].libelle = "x"  # type: ignore[misc]

    def test_my_account_page_lists_every_section_as_available(self):
        self.client.force_login(self.user)
        reponse = self.client.get(reverse("accounts_mon_compte"))
        self.assertContains(reponse, "Informations personnelles")
        self.assertContains(reponse, "Évolution du compte")
        self.assertContains(reponse, reverse("comptes_evolution"))
        self.assertNotContains(reponse, 'aria-disabled="true"')
