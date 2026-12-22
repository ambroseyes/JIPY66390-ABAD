"""UI-02 : nouvelle version des CGU pour un compte existant.

Étant donné un compte qui a accepté une version des CGU et une version plus récente, exigeant une acceptation, en vigueur,
Quand il utilise une session déjà ouverte ou appelle directement une adresse,
Alors le serveur le renvoie vers la page d'acceptation (403 hors navigation), sauf les voies de sortie ; l'acceptation écrit une preuve serveur
(version, empreinte, date UTC, contexte « update ») ; une version périmée ou une empreinte inexacte est refusée sans preuve."""
from datetime import timedelta
from unittest import mock

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from core import reacceptation
from core.models import AcceptationJuridique, DocumentJuridique, Role
from tests.juridique import cgu_publiee
from tests.test_droit_ecriture import utilisateur

PAGE_METIER = "taches_liste"
SUITE_EXTERNE = "https://autre-site.example/piege"


def compte_ayant_accepte(nom, role, version):
    """Un compte connecté, dont l'acceptation de `version` est enregistrée par le service (comme à l'inscription)."""
    from core.acceptations import enregistrer_acceptation
    compte = utilisateur(nom, role)
    enregistrer_acceptation(compte, version.pk, version.empreinte, "signup")
    client = Client()
    client.force_login(compte)
    return compte, client


def renouveler_la_verification(client):
    """Rend la vérification de la session ancienne : le serveur recalcule à la requête suivante (publication faite après l'ouverture de session)."""
    session = client.session
    session[reacceptation.CLE_SESSION] = {"verifie": 0, "version": 0}
    session.save()


class NouvelleVersionExigeeTests(TestCase):
    def setUp(self):
        self.v1 = cgu_publiee("1.0")
        self.compte, self.client = compte_ayant_accepte("ancien", Role.GERANT, self.v1)
        self.v2 = cgu_publiee("2.0", contenu="## Objet\n\nDeuxième version approuvée de test.\n", resume_des_changements="Durée de conservation précisée.")
        renouveler_la_verification(self.client)

    def test_a_navigation_request_is_sent_to_the_acceptance_page_with_its_return_address(self):
        reponse = self.client.get(reverse(PAGE_METIER))
        self.assertRedirects(reponse, f"{reverse('reacceptation_cgu')}?suite={reverse(PAGE_METIER)}", fetch_redirect_response=False)

    def test_a_direct_write_call_is_refused_without_effect(self):
        reponse = self.client.post(reverse("equipe_inviter"), {"email": "x@y.fr"})
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(AcceptationJuridique.objects.filter(document=self.v2).count(), 0)

    def test_the_exit_routes_stay_reachable(self):
        for nom in ("conditions_generales", "politique_de_confidentialite", "aide", "reacceptation_cgu", "reacceptation_cgu_refus"):
            with self.subTest(nom):
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)
        self.assertIn(self.client.post(reverse("accounts_logout")).status_code, (200, 302))

    def test_the_page_shows_version_date_summary_and_the_full_approved_text(self):
        html = self.client.get(reverse("reacceptation_cgu")).content.decode()
        self.assertIn("2.0", html)
        self.assertIn("Durée de conservation précisée.", html)
        self.assertIn("Deuxième version approuvée de test.", html)
        self.assertIn(self.v2.en_vigueur_le.strftime("%d/%m/%Y"), html)
        self.assertNotIn("checked", html.split('name="accepte_cgu"')[1].split(">")[0])     # case non précochée

    def test_accepting_writes_the_server_proof_and_reopens_the_service(self):
        avant = timezone.now()
        reponse = self.client.post(reverse("reacceptation_cgu"), {"accepte_cgu": "on", "version_cgu": self.v2.pk, "empreinte_cgu": self.v2.empreinte,
                                                                   "suite": reverse(PAGE_METIER)})
        self.assertRedirects(reponse, reverse(PAGE_METIER), fetch_redirect_response=False)
        preuve = AcceptationJuridique.objects.get(document=self.v2, identifiant_utilisateur=self.compte.pk)
        self.assertEqual((preuve.contexte, preuve.empreinte_acceptee), ("update", self.v2.empreinte))
        self.assertTrue(avant <= preuve.acceptee_le <= timezone.now())
        self.assertEqual(preuve.acceptee_le.utcoffset(), timedelta(0))
        self.assertEqual(self.client.get(reverse(PAGE_METIER)).status_code, 200)

    def test_an_unchecked_box_records_nothing_and_the_error_is_announced(self):
        reponse = self.client.post(reverse("reacceptation_cgu"), {"version_cgu": self.v2.pk, "empreinte_cgu": self.v2.empreinte})
        self.assertEqual(reponse.status_code, 400)
        self.assertContains(reponse, 'role="alert"', status_code=400)
        self.assertEqual(AcceptationJuridique.objects.filter(document=self.v2).count(), 0)

    def test_an_outdated_version_is_refused_and_the_current_one_is_shown(self):
        v3 = cgu_publiee("3.0", contenu="## Objet\n\nTroisième version de test.\n")
        reponse = self.client.post(reverse("reacceptation_cgu"), {"accepte_cgu": "on", "version_cgu": self.v2.pk, "empreinte_cgu": self.v2.empreinte})
        self.assertEqual(reponse.status_code, 409)
        self.assertContains(reponse, "Troisième version de test.", status_code=409)
        self.assertEqual(AcceptationJuridique.objects.filter(identifiant_utilisateur=self.compte.pk).exclude(document=self.v1).count(), 0)
        self.assertEqual(v3.pk, DocumentJuridique.en_vigueur("cgu").pk)

    def test_a_wrong_fingerprint_is_refused_without_proof(self):
        reponse = self.client.post(reverse("reacceptation_cgu"), {"accepte_cgu": "on", "version_cgu": self.v2.pk, "empreinte_cgu": "0" * 64})
        self.assertEqual(reponse.status_code, 409)
        self.assertEqual(AcceptationJuridique.objects.filter(document=self.v2).count(), 0)

    def test_an_external_return_address_is_ignored(self):
        reponse = self.client.post(reverse("reacceptation_cgu"), {"accepte_cgu": "on", "version_cgu": self.v2.pk, "empreinte_cgu": self.v2.empreinte,
                                                                   "suite": SUITE_EXTERNE})
        self.assertEqual(reponse.status_code, 302)
        self.assertNotIn("autre-site", reponse["Location"])

    def test_refusing_keeps_the_account_writes_no_proof_and_ends_the_session(self):
        page = self.client.get(reverse("reacceptation_cgu_refus"))
        self.assertContains(page, reverse("aide"))                                            # voie de sortie : assistance
        reponse = self.client.post(reverse("reacceptation_cgu_refus"))
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(AcceptationJuridique.objects.filter(document=self.v2).count(), 0)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.compte.refresh_from_db()
        self.assertTrue(self.compte.is_active)


class PorteeDeLExigenceTests(TestCase):
    def test_a_read_only_member_can_accept_and_cannot_write(self):
        v1 = cgu_publiee("1.0")
        compte, client = compte_ayant_accepte("lecteur-cgu", Role.LECTURE_SEULE, v1)
        v2 = cgu_publiee("2.0", contenu="## Objet\n\nDeuxième version de test.\n")
        renouveler_la_verification(client)
        self.assertEqual(client.post(reverse("reacceptation_cgu"), {"accepte_cgu": "on", "version_cgu": v2.pk, "empreinte_cgu": v2.empreinte}).status_code, 302)
        self.assertEqual(client.post(reverse("equipe_inviter"), {"email": "x@y.fr"}).status_code, 403)

    def test_an_editorial_correction_does_not_block_anyone(self):
        v1 = cgu_publiee("1.0")
        _, client = compte_ayant_accepte("editorial", Role.GERANT, v1)
        cgu_publiee("1.1", contenu="## Objet\n\nCorrection de forme.\n", requiert_acceptation=False)
        renouveler_la_verification(client)
        self.assertEqual(client.get(reverse(PAGE_METIER)).status_code, 200)

    def test_an_account_with_no_prior_proof_is_not_blocked_by_this_mechanism(self):
        """Décision documentée (dette L2-ui) : un compte antérieur à la preuve n'est pas verrouillé ; sa régularisation est une décision humaine."""
        cgu_publiee("1.0")
        client = Client()
        client.force_login(utilisateur("sans-preuve", Role.GERANT))
        renouveler_la_verification(client)
        self.assertEqual(client.get(reverse(PAGE_METIER)).status_code, 200)

    def test_without_any_published_text_nothing_changes(self):
        client = Client()
        client.force_login(utilisateur("sans-cgu", Role.GERANT))
        self.assertEqual(client.get(reverse(PAGE_METIER)).status_code, 200)

    def test_an_anonymous_visitor_is_sent_to_the_real_login_page_with_the_way_back(self):
        """UX-02/UX-03 : sans LOGIN_URL, `@login_required` nu renvoyait vers /accounts/login/ (404)."""
        cible = reverse("reacceptation_cgu")
        reponse = Client().get(cible)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse["Location"], f"/XXL-IMMO?next={cible}")
        self.assertNotIn("/accounts/login", reponse["Location"])

    def test_mixin_views_send_an_anonymous_visitor_to_the_same_login_page(self):
        for nom in ("list_classe_comptable", "list_cpt_comptable", "supprimer_echeance_conformite"):
            with self.subTest(nom):
                url = reverse(nom, args=[1]) if nom.startswith("supprimer") else reverse(nom)
                reponse = Client().get(url)
                self.assertEqual(reponse.status_code, 302)
                self.assertEqual(reponse["Location"], f"/XXL-IMMO?next={url}")

    def test_a_fresh_verification_costs_no_check_on_the_next_requests(self):
        v1 = cgu_publiee("1.0")
        _, client = compte_ayant_accepte("frais", Role.GERANT, v1)
        client.get(reverse(PAGE_METIER))                                                   # ouvre la fenêtre de vérification
        with mock.patch("core.reacceptation.exigence") as exigence:
            client.get(reverse(PAGE_METIER))
        exigence.assert_not_called()

    def test_a_publication_made_after_login_is_seen_within_the_verification_delay(self):
        v1 = cgu_publiee("1.0")
        _, client = compte_ayant_accepte("delai", Role.GERANT, v1)
        client.get(reverse(PAGE_METIER))
        cgu_publiee("2.0", contenu="## Objet\n\nSuite.\n")
        session = client.session
        session[reacceptation.CLE_SESSION]["verifie"] -= reacceptation.DELAI_VERIFICATION_SECONDES + 1
        session.save()
        self.assertEqual(client.get(reverse(PAGE_METIER)).status_code, 302)
