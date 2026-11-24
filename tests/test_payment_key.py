"""SEC-06 : la clé privée de paiement n'est plus exposée (affichage, formulaire, index, administration).

Ce que cela ne résout pas : la valeur reste stockée en clair en base (décision D8 : la retirer ou la chiffrer).
Rien dans l'application n'utilise cette clé pour appeler un service de paiement.
"""
import secrets

from django.contrib.admin.sites import site
from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from md_cptable.models import FICHE_PAIEMENT_CARTE_BANCAIRE


class PaymentKeyTests(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.user = User.objects.create_user("alice", "alice@agence-a.fr")
        self.secret = "sk_" + secrets.token_hex(12)
        self.public = "pk_" + secrets.token_hex(6)
        self.key = FICHE_PAIEMENT_CARTE_BANCAIRE.objects.create(user=self.user, cle_public=self.public, cle_privee=self.secret)
        self.client.force_login(self.user)

    def stored_secret(self):
        return FICHE_PAIEMENT_CARTE_BANCAIRE.objects.get(pk=self.key.pk).cle_privee

    def test_the_list_never_shows_the_private_key_but_shows_the_public_one(self):
        page = self.client.get(reverse("list_APIs"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, self.public)
        self.assertNotContains(page, self.secret)
        self.assertContains(page, "Enregistrée")

    def test_the_edit_form_never_sends_the_private_key_back(self):
        page = self.client.get(reverse("update_APIs", args=[self.key.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, self.secret)
        self.assertRegex(page.content.decode(), r'<input[^>]*name="cle_privee"[^>]*type="password"|<input[^>]*type="password"[^>]*name="cle_privee"')

    def test_the_create_form_masks_the_private_key_field(self):
        page = self.client.get(reverse("add_APIs"))
        self.assertRegex(page.content.decode(), r'<input[^>]*name="cle_privee"[^>]*type="password"|<input[^>]*type="password"[^>]*name="cle_privee"')

    def test_a_refused_submission_does_not_echo_the_typed_key(self):
        typed = "sk_" + secrets.token_hex(12)
        page = self.client.post(reverse("add_APIs"), {"cle_public": "", "cle_privee": typed})
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, typed)

    def test_leaving_the_private_key_blank_on_edit_keeps_the_stored_value(self):
        response = self.client.post(reverse("update_APIs", args=[self.key.pk]), {"cle_public": "pk_nouveau", "cle_privee": ""})
        self.assertEqual(response.status_code, 302)
        self.key.refresh_from_db()
        self.assertEqual((self.key.cle_public, self.stored_secret()), ("pk_nouveau", self.secret))

    def test_typing_a_new_private_key_replaces_it(self):
        replacement = "sk_" + secrets.token_hex(12)
        self.client.post(reverse("update_APIs", args=[self.key.pk]), {"cle_public": self.public, "cle_privee": replacement})
        self.assertEqual(self.stored_secret(), replacement)

    def test_the_private_key_is_required_when_creating(self):
        response = self.client.post(reverse("add_APIs"), {"cle_public": "pk_x", "cle_privee": ""})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FICHE_PAIEMENT_CARTE_BANCAIRE.objects.filter(cle_public="pk_x").count(), 0)

    def test_the_private_key_is_not_indexed(self):
        with connection.cursor() as cursor:
            constraints = connection.introspection.get_constraints(cursor, FICHE_PAIEMENT_CARTE_BANCAIRE._meta.db_table)
        indexed = [name for name, c in constraints.items() if "cle_privee" in c["columns"] and not c.get("primary_key")]
        self.assertEqual(indexed, [], "une clé secrète ne doit figurer dans aucun index")

    def test_the_admin_never_displays_the_private_key(self):
        admin_user = User.objects.create_superuser("root", "root@agence.fr", secrets.token_urlsafe(12))
        self.client.force_login(admin_user)
        for url in (reverse("admin:md_cptable_fiche_paiement_carte_bancaire_changelist"),
                    reverse("admin:md_cptable_fiche_paiement_carte_bancaire_change", args=[self.key.pk])):
            with self.subTest(url=url):
                page = self.client.get(url)
                self.assertEqual(page.status_code, 200)
                self.assertNotContains(page, self.secret)

    def test_the_admin_model_hides_the_field(self):
        model_admin = site._registry[FICHE_PAIEMENT_CARTE_BANCAIRE]
        self.assertIn("cle_privee", model_admin.exclude or ())

    def test_neither_str_nor_repr_leak_the_private_key(self):
        self.assertNotIn(self.secret, str(self.key))
        self.assertNotIn(self.secret, repr(self.key))

    def test_another_agency_still_cannot_read_or_edit_the_key(self):
        other = User.objects.create_user("carol", "carol@agence-c.fr")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("update_APIs", args=[self.key.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("list_APIs")), self.secret)
