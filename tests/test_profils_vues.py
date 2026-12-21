"""Profil progressif : écrans, redirection contextuelle, `next` sûr, validation, CSRF, isolation, compte utilisable."""
import secrets
from unittest import mock
from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from profils.completude import Progression
from profils.models import ProfilUtilisateur
from profils.services import assurer_profil

User = get_user_model()


class Base(TestCase):
    def setUp(self):
        self.mot_de_passe = secrets.token_urlsafe(16)
        self.ines = User.objects.create_user("ines", "ines@exemple.test", self.mot_de_passe, first_name="Ines", last_name="Mba")
        self.client.force_login(self.ines)


class InformationsPersonnellesTests(Base):
    url = "profils_informations"

    def test_anonymous_visitors_are_sent_to_login(self):
        reponse = Client().get(reverse(self.url))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("accounts_login"), reponse.url)

    def test_the_page_renders_for_an_account_without_any_profile(self):
        reponse = self.client.get(reverse(self.url))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Informations personnelles")
        self.assertContains(reponse, "csrfmiddlewaretoken")
        self.assertContains(reponse, 'type="submit"')
        self.assertFalse(ProfilUtilisateur.objects.filter(user=self.ines).exists())   # consulter ne crée rien

    def test_partial_save_is_accepted_and_creates_the_profile(self):
        reponse = self.client.post(reverse(self.url), {"telephone": "06 12 34 56 78", "pays": "FR"})
        self.assertEqual(reponse.status_code, 302)
        profil = ProfilUtilisateur.objects.get(user=self.ines)
        self.assertEqual(profil.pays, "FR")
        self.assertEqual(profil.telephone, "+33612345678" if profil.telephone.startswith("+") else profil.telephone)
        self.assertTrue(profil.telephone.replace("+", "").isdigit())

    def test_name_is_saved_on_the_user(self):
        self.client.post(reverse(self.url), {"prenom": "Inès", "nom": "Mbarga"})
        self.ines.refresh_from_db()
        self.assertEqual((self.ines.first_name, self.ines.last_name), ("Inès", "Mbarga"))

    def test_invalid_phone_is_refused_with_a_message(self):
        reponse = self.client.post(reverse(self.url), {"telephone": "abc"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "téléphone")
        self.assertFalse(ProfilUtilisateur.objects.filter(user=self.ines).exists())

    def test_unknown_country_is_refused(self):
        reponse = self.client.post(reverse(self.url), {"pays": "ZZ"})
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].errors.get("pays"))

    def test_postal_code_is_checked_against_the_country(self):
        mauvais = self.client.post(reverse(self.url), {"pays": "FR", "code_postal": "7500"})
        self.assertTrue(mauvais.context["form"].errors.get("code_postal"))
        bon = self.client.post(reverse(self.url), {"pays": "FR", "code_postal": "75001"})
        self.assertEqual(bon.status_code, 302)

    def test_script_in_a_field_is_stored_inert_and_escaped(self):
        self.client.post(reverse(self.url), {"ville": "<script>alert(1)</script>"})
        reponse = self.client.get(reverse(self.url))
        self.assertNotContains(reponse, "<script>alert(1)</script>")

    def test_one_user_never_sees_or_changes_another_profile(self):
        autre = User.objects.create_user("zoe", "zoe@exemple.test", secrets.token_urlsafe(16))
        profil_zoe = assurer_profil(autre)
        profil_zoe.telephone = "+33699999999"
        profil_zoe.save()
        reponse = self.client.get(reverse(self.url))
        self.assertNotContains(reponse, "99999999")
        self.client.post(reverse(self.url), {"telephone": "+33611111111", "user": autre.pk, "id": profil_zoe.pk})
        profil_zoe.refresh_from_db()
        self.assertEqual(profil_zoe.telephone, "+33699999999")

    def test_post_without_csrf_token_is_refused(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.ines)
        self.assertEqual(strict.post(reverse(self.url), {"ville": "Paris"}).status_code, 403)


class ProfilProfessionnelTests(Base):
    def test_page_and_save(self):
        url = reverse("profils_professionnel")
        self.assertContains(self.client.get(url), "Profil professionnel")
        reponse = self.client.post(url, {"type_utilisateur": "professionnel", "type_activite": "agence_immobiliere",
                                         "raison_sociale": "Agence Mba", "pays": "FR", "identifiant_entreprise": "123 456 789 00012"})
        self.assertEqual(reponse.status_code, 302, getattr(reponse, "context", None) and reponse.context["form"].errors)
        profil = ProfilUtilisateur.objects.get(user=self.ines)
        self.assertEqual(profil.raison_sociale, "Agence Mba")
        self.assertEqual(profil.identifiant_entreprise, "12345678900012")

    def test_invalid_siret_for_france_is_refused(self):
        profil = assurer_profil(self.ines)
        profil.pays = "FR"
        profil.save()
        reponse = self.client.post(reverse("profils_professionnel"), {"identifiant_entreprise": "123"})
        self.assertTrue(reponse.context["form"].errors.get("identifiant_entreprise"))

    def test_unknown_activity_type_is_refused(self):
        reponse = self.client.post(reverse("profils_professionnel"), {"type_activite": "pirate"})
        self.assertTrue(reponse.context["form"].errors.get("type_activite"))


class CompleterTests(Base):
    def url(self, **parametres):
        from urllib.parse import urlencode
        return reverse("profils_completer") + "?" + urlencode(parametres)

    def test_form_asks_only_for_the_missing_fields_of_the_feature(self):
        reponse = self.client.get(self.url(fonctionnalite="alertes_sms", next="/XXL-IMMO/mon-compte/"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(list(reponse.context["form"].fields), ["telephone"])

    def test_saving_returns_to_the_requested_operation(self):
        reponse = self.client.post(self.url(fonctionnalite="alertes_sms", next="/XXL-IMMO/aide/"), {"telephone": "+237699806665"})
        self.assertRedirects(reponse, "/XXL-IMMO/aide/", fetch_redirect_response=False)
        self.assertEqual(ProfilUtilisateur.objects.get(user=self.ines).telephone, "+237699806665")

    def test_form_is_not_needed_when_nothing_is_missing(self):
        profil = assurer_profil(self.ines)
        profil.telephone = "+33612345678"
        profil.save()
        reponse = self.client.get(self.url(fonctionnalite="alertes_sms", next="/XXL-IMMO/aide/"))
        self.assertRedirects(reponse, "/XXL-IMMO/aide/", fetch_redirect_response=False)

    def test_missing_value_stays_required_in_the_contextual_form(self):
        reponse = self.client.post(self.url(fonctionnalite="alertes_sms", next="/XXL-IMMO/aide/"), {"telephone": ""})
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["form"].errors.get("telephone"))

    def test_unknown_feature_is_a_404(self):
        self.assertEqual(self.client.get(self.url(fonctionnalite="nimporte")).status_code, 404)

    def test_malicious_next_is_replaced_by_the_account_page(self):
        profil = assurer_profil(self.ines)
        profil.telephone = "+33612345678"
        profil.save()
        for hostile in ("https://evil.example/x", "//evil.example/x", "javascript:alert(1)", "/\\evil.example", "http:evil.example"):
            reponse = self.client.get(self.url(fonctionnalite="alertes_sms", next=hostile))
            self.assertEqual(reponse.status_code, 302, hostile)
            self.assertEqual(reponse.url, reverse("accounts_mon_compte"), hostile)

    def test_malicious_next_is_also_ignored_after_a_save(self):
        reponse = self.client.post(self.url(fonctionnalite="alertes_sms", next="https://evil.example/"), {"telephone": "+33612345678"})
        self.assertRedirects(reponse, reverse("accounts_mon_compte"), fetch_redirect_response=False)

    def test_anonymous_is_sent_to_login(self):
        self.assertEqual(Client().get(self.url(fonctionnalite="alertes_sms")).status_code, 302)

    def test_post_without_csrf_token_is_refused(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.ines)
        self.assertEqual(strict.post(self.url(fonctionnalite="alertes_sms"), {"telephone": "+33612345678"}).status_code, 403)


@override_settings(ROOT_URLCONF="tests.urls_profils")
class ProfilRequisTests(Base):
    def test_operation_runs_when_the_profile_is_sufficient(self):
        profil = assurer_profil(self.ines)
        profil.telephone = "+33612345678"
        profil.save()
        self.assertContains(self.client.get("/test/sms/"), "sms activés")

    def test_missing_field_redirects_to_the_contextual_form_with_a_safe_next(self):
        reponse = self.client.get("/test/sms/?x=1")
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("profils_completer"), reponse.url)
        self.assertIn("fonctionnalite=alertes_sms", reponse.url)
        self.assertIn("next=" + quote("/test/sms/?x=1", safe=""), reponse.url)

    def test_full_round_trip_returns_to_the_operation(self):
        reponse = self.client.get("/test/sms/", follow=True)
        self.assertEqual(list(reponse.context["form"].fields), ["telephone"])
        envoi = self.client.post(reponse.request["PATH_INFO"] + "?" + reponse.request["QUERY_STRING"], {"telephone": "+33612345678"}, follow=True)
        self.assertContains(envoi, "sms activés")

    def test_class_based_mixin_behaves_the_same(self):
        reponse = self.client.get("/test/souscrire/")
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("fonctionnalite=souscrire_offre", reponse.url)

    def test_anonymous_goes_to_login_not_to_the_profile_form(self):
        reponse = Client().get("/test/sms/")
        self.assertEqual(reponse.status_code, 302)
        self.assertNotIn("completer", reponse.url)

    def test_unknown_feature_fails_at_decoration_time(self):
        from django.core.exceptions import ImproperlyConfigured

        from profils.acces import profil_requis
        with self.assertRaises(ImproperlyConfigured):
            profil_requis("inconnue")


class CompteUtilisableSansProfilCompletTests(Base):
    def test_account_pages_and_dashboard_work_with_an_empty_profile(self):
        for nom in ("accounts_mon_compte", "index_annones", "profils_informations", "profils_professionnel"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200, nom)

    def test_my_account_shows_progress_and_remaining_items(self):
        reponse = self.client.get(reverse("accounts_mon_compte"))
        self.assertContains(reponse, 'role="progressbar"')
        self.assertContains(reponse, "À compléter")
        self.assertContains(reponse, "Téléphone")

    def test_dashboard_shows_the_progress_widget(self):
        self.assertContains(self.client.get(reverse("index_annones")), 'role="progressbar"')

    def test_progress_widget_disappears_when_the_profile_is_complete(self):
        complet = Progression(pourcentage=100, renseignes=1, total=1, restants=())
        with mock.patch("profils.templatetags.profils_tags.progression", return_value=complet):
            self.assertNotContains(self.client.get(reverse("index_annones")), 'role="progressbar"')
