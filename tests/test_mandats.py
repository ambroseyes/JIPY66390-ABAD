"""Module des mandats : pages complètes, formulaires accessibles, protection CSRF, isolation entre comptes."""
import datetime
import importlib
import re
import shutil
import tempfile

from django.apps import apps as django_apps
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from md_locative.models import FICHE_INFOS_PROPRIETAIRE_EXTRANET, FICHE_PROPRIETAIRE_locat
from md_reg.models import FICHE_AUTRE_INFOS, FICHE_PROJET_MANDAT
from tests.factories import make

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="xxl-tests-media-")
TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)

LIST_PAGES = ["index_reg", "liste_mandat", "liste_projet_mandat", "add_mandat_reg", "add_proj_mandat_reg",
              "liste_proprietaires", "add_proprietaire"]


def tearDownModule():
    shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class MandatsBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", "alice@agence-a.fr", "Alice-2026-pass!", first_name="Alice")
        cls.bob = User.objects.create_user("bob", "bob@agence-b.fr", "Bob-2026-pass!", first_name="Bob")
        cls.owner_a = make(FICHE_PROPRIETAIRE_locat, cls.alice)
        cls.owner_a.adress = "12 rue des Lilas, 97118 Saint-François"
        cls.owner_a.save()
        cls.owner_b = make(FICHE_PROPRIETAIRE_locat, cls.bob)

    def as_user(self, user):
        self.client.force_login(user)
        return self.client

    def mandate_of(self, user, is_mandat=True, ends_in=100):
        mandate = make(FICHE_AUTRE_INFOS, user).projet_mandat
        mandate.date_deb = TODAY - 10 * DAY
        mandate.date_fin = TODAY + ends_in * DAY
        mandate.is_mandat = is_mandat
        mandate.save()
        return mandate

    def valid_post(self, number="M-2026-001", owner=None, **extra):
        data = {"numero_projet_mandat": number, "proprio_mandat": (owner or self.owner_a).pk,
                "date_deb": "2026-01-01", "date_fin": "2026-12-31", "observations": ""}
        data.update(extra)
        return data


class PagesTests(MandatsBase):
    def test_every_page_uses_the_shared_shell_and_no_external_script(self):
        self.as_user(self.alice)
        for name in LIST_PAGES:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                self.assertIn('aria-label="Navigation principale"', html)
                self.assertIn("<h1", html)
                self.assertNotIn("unpkg.com", html)

    def test_anonymous_visitors_are_sent_to_login(self):
        for name in LIST_PAGES:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 302)

    def test_old_index_routes_redirect_to_the_lists(self):
        self.as_user(self.alice)
        self.assertRedirects(self.client.get(reverse("index_md_reg_mandats")), reverse("liste_mandat"))
        self.assertRedirects(self.client.get(reverse("index_md_reg_projet_mandats")), reverse("liste_projet_mandat"))

    def test_lists_explain_when_empty_and_offer_a_first_step(self):
        self.as_user(self.bob)
        html = self.client.get(reverse("liste_mandat")).content.decode()
        self.assertIn("Aucun mandat", html)
        self.assertIn(reverse("add_mandat_reg"), html)
        self.assertNotIn("Pas de données", html)

    def test_an_expired_mandate_is_labelled_in_words(self):
        self.mandate_of(self.alice, ends_in=-3)
        html = self.as_user(self.alice).get(reverse("liste_mandat")).content.decode()
        self.assertIn("Expiré", html)

    def test_every_form_control_has_a_label(self):
        self.as_user(self.alice)
        for name in ("add_mandat_reg", "add_proj_mandat_reg", "add_proprietaire"):
            with self.subTest(page=name):
                html = self.client.get(reverse(name)).content.decode()
                controls = re.findall(r"<(?:input|select|textarea)\b[^>]*>", html)
                visible = [c for c in controls if not re.search(r'type="(hidden|submit)"', c)]
                self.assertGreaterEqual(len(visible), 3)
                for control in visible:
                    field_id = re.search(r'\bid="([^"]+)"', control)
                    self.assertIsNotNone(field_id, f"champ sans id : {control}")
                    self.assertIn(f'for="{field_id.group(1)}"', html, f"champ sans libellé : {control}")


class SecurityTests(MandatsBase):
    def test_state_changing_requests_need_a_csrf_token(self):
        mandate = self.mandate_of(self.alice)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.alice)
        for url in (reverse("add_mandat_reg"), reverse("modifier_mandat_reg", args=[mandate.pk]),
                    reverse("supprimer_mandat_reg", args=[mandate.pk]), reverse("add_proprietaire")):
            with self.subTest(url=url):
                self.assertEqual(client.post(url, self.valid_post()).status_code, 403)
        self.assertTrue(FICHE_PROJET_MANDAT.objects.filter(pk=mandate.pk).exists())

    def test_other_account_gets_404_on_every_mandate_page(self):
        mandate = self.mandate_of(self.alice)
        project = self.mandate_of(self.alice, is_mandat=False)
        self.as_user(self.bob)
        urls = [reverse("modifier_mandat_reg", args=[mandate.pk]), reverse("supprimer_mandat_reg", args=[mandate.pk]),
                reverse("modifier_proj_mandat_reg", args=[project.pk]),
                reverse("proj_supprimer_mandat_reg", args=[project.pk]),
                reverse("transform_projet_mandat_en_mandat", args=[project.pk])]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, self.valid_post()).status_code, 404)
        self.assertEqual(FICHE_PROJET_MANDAT.objects.filter(user=self.alice).count(), 2)
        self.assertFalse(FICHE_PROJET_MANDAT.objects.get(pk=project.pk).is_mandat)

    def test_a_mandate_url_never_opens_a_project_and_vice_versa(self):
        mandate = self.mandate_of(self.alice)
        project = self.mandate_of(self.alice, is_mandat=False)
        self.as_user(self.alice)
        self.assertEqual(self.client.get(reverse("modifier_mandat_reg", args=[project.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("modifier_proj_mandat_reg", args=[mandate.pk])).status_code, 404)

    def test_owner_choices_are_limited_to_the_account(self):
        html = self.as_user(self.alice).get(reverse("add_mandat_reg")).content.decode()
        self.assertIn(self.owner_a.name, html)
        self.assertNotIn(self.owner_b.name, html)
        response = self.client.post(reverse("add_mandat_reg"), self.valid_post(owner=self.owner_b))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(FICHE_PROJET_MANDAT.objects.filter(user=self.alice).exists())


class MandateFlowTests(MandatsBase):
    def test_create_mandate_copies_owner_address_and_returns_to_the_list(self):
        self.as_user(self.alice)
        response = self.client.post(reverse("add_mandat_reg"), self.valid_post(), follow=True)
        self.assertRedirects(response, reverse("liste_mandat"))
        mandate = FICHE_PROJET_MANDAT.objects.get(numero_projet_mandat="M-2026-001")
        self.assertTrue(mandate.is_mandat)
        self.assertEqual(mandate.user, self.alice)
        self.assertEqual(mandate.adress_mandat, self.owner_a.adress)
        self.assertTrue(FICHE_AUTRE_INFOS.objects.filter(projet_mandat=mandate).exists())
        self.assertIn("Mandat enregistré", response.content.decode())

    def test_create_project_is_not_a_mandate(self):
        self.as_user(self.alice).post(reverse("add_proj_mandat_reg"), self.valid_post("P-1"))
        self.assertFalse(FICHE_PROJET_MANDAT.objects.get(numero_projet_mandat="P-1").is_mandat)

    def test_invalid_dates_show_a_clear_error_and_keep_what_was_typed(self):
        self.as_user(self.alice)
        response = self.client.post(reverse("add_mandat_reg"),
                                    self.valid_post("M-ERREUR", date_deb="2026-06-01", date_fin="2026-01-01"))
        html = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assertIn("La date de fin doit être postérieure ou égale à la date de début", html)
        self.assertIn('role="alert"', html)
        self.assertIn('value="M-ERREUR"', html)
        self.assertIn('aria-invalid="true"', html)
        self.assertFalse(FICHE_PROJET_MANDAT.objects.filter(numero_projet_mandat="M-ERREUR").exists())

    def test_mandate_number_is_unique_per_account_not_globally(self):
        self.as_user(self.alice).post(reverse("add_mandat_reg"), self.valid_post("N-1"))
        again = self.client.post(reverse("add_mandat_reg"), self.valid_post("N-1"))
        self.assertEqual(again.status_code, 200)
        self.assertIn("déjà utilisé", again.content.decode())
        other = self.as_user(self.bob).post(reverse("add_mandat_reg"), self.valid_post("N-1", owner=self.owner_b))
        self.assertEqual(other.status_code, 302)
        self.assertEqual(FICHE_PROJET_MANDAT.objects.filter(numero_projet_mandat="N-1").count(), 2)

    def test_edit_shows_current_values_and_saves_changes(self):
        mandate = self.mandate_of(self.alice)
        self.as_user(self.alice)
        url = reverse("modifier_mandat_reg", args=[mandate.pk])
        self.assertIn(f'value="{mandate.numero_projet_mandat}"', self.client.get(url).content.decode())
        data = self.valid_post(mandate.numero_projet_mandat, date_fin="2027-03-15")
        self.assertRedirects(self.client.post(url, data), reverse("liste_mandat"))
        mandate.refresh_from_db()
        self.assertEqual(mandate.date_fin, datetime.date(2027, 3, 15))
        self.assertTrue(mandate.is_mandat)

    def test_delete_asks_first_and_only_a_post_deletes(self):
        mandate = self.mandate_of(self.alice)
        self.as_user(self.alice)
        url = reverse("supprimer_mandat_reg", args=[mandate.pk])
        html = self.client.get(url).content.decode()
        self.assertIn("Cette action est définitive", html)
        self.assertIn(mandate.numero_projet_mandat, html)
        self.assertTrue(FICHE_PROJET_MANDAT.objects.filter(pk=mandate.pk).exists())
        response = self.client.post(url, follow=True)
        self.assertRedirects(response, reverse("liste_mandat"))
        self.assertFalse(FICHE_PROJET_MANDAT.objects.filter(pk=mandate.pk).exists())
        self.assertIn("supprimé", response.content.decode())

    def test_transform_project_into_mandate_after_confirmation(self):
        project = self.mandate_of(self.alice, is_mandat=False)
        self.as_user(self.alice)
        url = reverse("transform_projet_mandat_en_mandat", args=[project.pk])
        self.assertIn("transformer", self.client.get(url).content.decode().lower())
        project.refresh_from_db()
        self.assertFalse(project.is_mandat)
        self.client.post(url)
        project.refresh_from_db()
        self.assertTrue(project.is_mandat)


class OwnerTests(MandatsBase):
    def test_create_owner_for_the_account(self):
        self.as_user(self.alice)
        data = {"name": "Mme Martin", "email": "martin@example.fr", "adress": "3 rue du Port"}
        self.assertRedirects(self.client.post(reverse("add_proprietaire"), data), reverse("liste_proprietaires"))
        owner = FICHE_PROPRIETAIRE_locat.objects.get(email="martin@example.fr")
        self.assertEqual(owner.user, self.alice)
        self.assertIn("Mme Martin", self.client.get(reverse("liste_proprietaires")).content.decode())

    def test_owner_email_is_unique_per_account_not_globally(self):
        data = {"name": "Mme Martin", "email": "martin@example.fr", "adress": ""}
        self.as_user(self.alice).post(reverse("add_proprietaire"), data)
        again = self.client.post(reverse("add_proprietaire"), data)
        self.assertEqual(again.status_code, 200)
        self.assertIn("déjà", again.content.decode())
        self.assertEqual(self.as_user(self.bob).post(reverse("add_proprietaire"), data).status_code, 302)

    def test_invalid_email_is_explained(self):
        response = self.as_user(self.alice).post(reverse("add_proprietaire"), {"name": "X", "email": "pas-un-mail"})
        self.assertEqual(response.status_code, 200)
        self.assertIn('aria-invalid="true"', response.content.decode())

    def test_owner_list_shows_only_own_owners(self):
        html = self.as_user(self.alice).get(reverse("liste_proprietaires")).content.decode()
        self.assertIn(self.owner_a.name, html)
        self.assertNotIn(self.owner_b.name, html)

    def test_after_creating_an_owner_the_user_can_continue_the_mandate(self):
        self.as_user(self.alice)
        data = {"name": "Mme Dubois", "email": "dubois@example.fr", "adress": ""}
        response = self.client.post(reverse("add_proprietaire") + "?suite=mandat", data)
        self.assertRedirects(response, reverse("add_mandat_reg"))

    def test_unknown_continuation_is_ignored(self):
        self.as_user(self.alice)
        data = {"name": "Mme Durand", "email": "durand@example.fr", "adress": ""}
        response = self.client.post(reverse("add_proprietaire") + "?suite=http://evil.example", data)
        self.assertRedirects(response, reverse("liste_proprietaires"))

    def test_migration_gives_existing_owners_the_account_of_their_extranet(self):
        info = make(FICHE_INFOS_PROPRIETAIRE_EXTRANET, self.alice)
        owner = info.proprietaire
        FICHE_PROPRIETAIRE_locat.objects.filter(pk=owner.pk).update(user=None)
        migration = importlib.import_module("md_locative.migrations.0002_proprietaire_user")
        migration.donner_un_compte_aux_proprietaires(django_apps, None)
        owner.refresh_from_db()
        self.assertEqual(owner.user, self.alice)


class FormRenderingTests(MandatsBase):
    def test_yes_no_options_are_checkboxes_and_can_be_saved(self):
        html = self.as_user(self.alice).get(reverse("add_mandat_reg")).content.decode()
        for name in ("depot_garantie_conserv", "provision_charge", "mandataire_rech_loc"):
            self.assertRegex(html, rf'<input[^>]*type="checkbox"[^>]*name="{name}"|<input[^>]*name="{name}"[^>]*type="checkbox"')
        data = self.valid_post("CASE-1", depot_garantie_conserv="on", provision_charge="on")
        self.client.post(reverse("add_mandat_reg"), data)
        infos = FICHE_AUTRE_INFOS.objects.get(projet_mandat__numero_projet_mandat="CASE-1")
        self.assertTrue(infos.depot_garantie_conserv)
        self.assertTrue(infos.provision_charge)
        self.assertFalse(infos.mandataire_rech_loc)
