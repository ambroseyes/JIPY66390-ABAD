"""Acceptation des conditions générales : une preuve exacte, serveur, horodatée en UTC, liée à une version publiée et applicable ; une inscription
impossible sans CGU publiée ; jamais de preuve simulée (LEG-01 à LEG-04 et LEG-10 du cahier des charges)."""
import hashlib
from datetime import timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.acceptations import AcceptationRefusee, enregistrer_acceptation
from core.immuable import ImmuabiliteError
from core.models import AcceptationJuridique, DocumentJuridique, DocumentJuridiqueError, Organisation
from tests.juridique import cgu_publiee, donnees_acceptation

STRONG = "Zx9!vK2#pQ7wLm4"  # noqa: S105 - mot de passe de test, aucun secret
PARTICULIER = {"nom": "Dupont", "prenom": "Jean", "email": "jean@exemple.test", "password": STRONG, "password2": STRONG,
               "adresse": "1 rue de l'Exemple", "code_postal": "75000", "cplt_adresse": "", "numero_tel1": "+33612345678",
               "numero_tel2": "+33698765432", "actived": "on"}
ENTREPRISE = {"numero_siret": "12345678901234", "nom_entreprise": "Agence Exemple", "nom_representant": "Jean Dupont",
              "numero_tva_entrep": "FR12345678901", "fax_entrep": "+33100000001", "email_entrep": "contact@exemple.test",
              "numero_tel1": "+33612345678", "numero_tel2": "+33698765432", "email": "gerant@exemple.test", "password": STRONG,
              "password2": STRONG, "code_postal": "75000", "adresse": "1 rue de l'Exemple", "cplt_adresse": "", "actived": "on"}
ROUTES = ("accounts_register_particulier", "accounts_register_pro", "accounts_register_entrep")


class CycleDeVieTests(TestCase):
    def test_a_published_version_can_be_archived_and_is_then_no_longer_in_force(self):
        document = cgu_publiee()
        self.assertEqual(DocumentJuridique.en_vigueur("cgu"), document)
        document.archiver()
        document.refresh_from_db()
        self.assertEqual(document.statut, "archive")
        self.assertIsNone(DocumentJuridique.en_vigueur("cgu"))

    def test_an_archived_version_stays_frozen_and_cannot_be_deleted(self):
        document = cgu_publiee()
        document.archiver()
        modifie = DocumentJuridique.objects.get(pk=document.pk)
        modifie.contenu = "Autre."
        with self.assertRaises(DocumentJuridiqueError):
            modifie.save()
        with self.assertRaises(DocumentJuridiqueError):
            document.delete()
        with self.assertRaises(DocumentJuridiqueError):
            DocumentJuridique.objects.filter(pk=document.pk).delete()

    def test_only_a_published_version_can_be_archived(self):
        brouillon = DocumentJuridique.objects.create(type="cgu", version="2.0", langue="fr", titre="T", contenu="x")
        with self.assertRaises(DocumentJuridiqueError):
            brouillon.archiver()

    def test_publishing_records_its_author_and_a_summary_of_changes_can_be_kept(self):
        auteur = User.objects.create_user("juriste", "j@x.fr", "x")
        document = DocumentJuridique.objects.create(type="cgu", version="1.1", langue="fr", titre="T", contenu="Texte propre.\n",
                                                    resume_des_changements="Clarification de l'article sur les données.")
        document.publier(par=auteur)
        document.refresh_from_db()
        self.assertEqual(document.publie_par, auteur)
        self.assertEqual(document.requiert_acceptation, True)
        self.assertIn("Clarification", document.resume_des_changements)

    def test_the_summary_of_changes_is_frozen_once_published(self):
        document = DocumentJuridique.objects.create(type="cgu", version="1.1", langue="fr", titre="T", contenu="Texte propre.\n", resume_des_changements="A")
        document.publier()
        modifie = DocumentJuridique.objects.get(pk=document.pk)
        modifie.resume_des_changements = "B"
        with self.assertRaises(DocumentJuridiqueError):
            modifie.save()


class PreuveTests(TestCase):
    def setUp(self):
        self.utilisateur = User.objects.create_user("alice", "alice@x.fr", STRONG)
        self.document = cgu_publiee()

    def accepter(self, **champs):
        return enregistrer_acceptation(self.utilisateur, **{"version_id": self.document.pk, "empreinte_presentee": self.document.empreinte,
                                                            "contexte": "signup", **champs})

    def test_the_proof_holds_the_server_values_and_the_exact_hash_of_the_published_text(self):
        avant = timezone.now()
        preuve = self.accepter()
        self.assertEqual(preuve.utilisateur, self.utilisateur)
        self.assertEqual(preuve.identifiant_utilisateur, self.utilisateur.pk)
        self.assertEqual(preuve.document, self.document)
        self.assertEqual(preuve.empreinte_acceptee, hashlib.sha256(self.document.contenu.encode("utf-8")).hexdigest())
        self.assertEqual(preuve.contexte, "signup")
        self.assertGreaterEqual(preuve.acceptee_le, avant)
        self.assertLessEqual(preuve.acceptee_le, timezone.now())
        self.assertEqual(preuve.acceptee_le.utcoffset(), timedelta(0))                  # UTC, fixé par le serveur
        self.assertTrue(preuve.identifiant_de_requete)

    def test_a_second_acceptance_returns_the_first_one_and_keeps_its_date(self):
        premiere = self.accepter()
        seconde = self.accepter()
        self.assertEqual(premiere.pk, seconde.pk)
        self.assertEqual(AcceptationJuridique.objects.count(), 1)
        self.assertEqual(AcceptationJuridique.objects.get().acceptee_le, premiere.acceptee_le)

    def test_every_unacceptable_case_is_refused_and_leaves_no_proof(self):
        brouillon = DocumentJuridique.objects.create(type="cgu", version="2.0", langue="fr", titre="T", contenu="x")
        futur = DocumentJuridique.objects.create(type="cgu", version="3.0", langue="fr", titre="T", contenu="Texte propre futur.\n")
        futur.publier(en_vigueur_le=timezone.now() + timedelta(days=10))
        archive = cgu_publiee(version="0.9", contenu="Ancien texte propre.\n")
        archive.archiver()
        sans_acceptation = DocumentJuridique.objects.create(type="cgu", version="4.0", langue="fr", titre="T", contenu="Texte propre éditorial.\n",
                                                            requiert_acceptation=False)
        sans_acceptation.publier()
        cas = {"inconnue": {"version_id": 999999}, "non_publiee": {"version_id": brouillon.pk, "empreinte_presentee": brouillon.empreinte},
               "non_effective": {"version_id": futur.pk, "empreinte_presentee": futur.empreinte},
               "archivee": {"version_id": archive.pk, "empreinte_presentee": archive.empreinte},
               "non_requise": {"version_id": sans_acceptation.pk, "empreinte_presentee": sans_acceptation.empreinte},
               "empreinte": {"empreinte_presentee": "0" * 64}, "empreinte_vide": {"empreinte_presentee": ""}}
        for nom, champs in cas.items():
            with self.subTest(nom), self.assertRaises(AcceptationRefusee):
                self.accepter(**champs)
        self.assertEqual(AcceptationJuridique.objects.count(), 0)

    def test_an_older_published_version_is_obsolete_once_a_newer_one_is_in_force(self):
        nouvelle = DocumentJuridique.objects.create(type="cgu", version="2.0", langue="fr", titre="T", contenu="Texte propre v2.\n")
        nouvelle.publier(en_vigueur_le=timezone.now() + timedelta(seconds=1))
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(days=1)):
            with self.assertRaises(AcceptationRefusee) as erreur:
                self.accepter()                                    # on présente encore la 1.0
        self.assertEqual(erreur.exception.code, "obsolete")
        self.assertEqual(AcceptationJuridique.objects.count(), 0)

    def test_the_proof_cannot_be_changed_or_deleted(self):
        preuve = self.accepter()
        preuve.contexte = "update"
        with self.assertRaises(ImmuabiliteError):
            preuve.save()
        with self.assertRaises(ImmuabiliteError):
            preuve.delete()
        with self.assertRaises(ImmuabiliteError):
            AcceptationJuridique.objects.all().update(contexte="update")
        with self.assertRaises(ImmuabiliteError):
            AcceptationJuridique.objects.all().delete()

    def test_one_proof_per_user_and_version_without_a_contracting_customer(self):
        self.accepter()
        with self.assertRaises(IntegrityError), transaction.atomic():
            AcceptationJuridique.objects.create(utilisateur=self.utilisateur, identifiant_utilisateur=self.utilisateur.pk, document=self.document,
                                                empreinte_acceptee=self.document.empreinte, contexte="signup")

    def test_a_contracting_customer_gets_its_own_proof_for_the_same_version(self):
        agence = Organisation.objects.create(nom="Agence cliente")
        self.accepter()
        self.accepter(client=agence)
        self.assertEqual(AcceptationJuridique.objects.count(), 2)

    def test_deleting_the_account_keeps_the_proof_with_a_pseudonymous_identifier_only(self):
        preuve = self.accepter()
        identifiant = self.utilisateur.pk
        self.utilisateur.delete()
        preuve.refresh_from_db()
        self.assertIsNone(preuve.utilisateur)
        self.assertEqual(preuve.identifiant_utilisateur, identifiant)

    def test_a_proof_stores_neither_an_ip_address_nor_a_user_agent(self):
        noms = {champ.name for champ in AcceptationJuridique._meta.get_fields()}
        self.assertFalse({"adresse_ip", "ip", "user_agent"} & noms)

    def test_the_document_of_a_proof_cannot_be_deleted(self):
        self.accepter()
        champ = AcceptationJuridique._meta.get_field("document")
        from django.db.models import PROTECT
        self.assertIs(champ.remote_field.on_delete, PROTECT)


@override_settings(PUBLIC_SIGNUP=True)
class InscriptionSansCguPublieeTests(TestCase):
    """LEG-10 : aucune CGU publiée ⇒ pas d'inscription publique (et jamais de preuve simulée)."""

    def setUp(self):
        self.client.raise_request_exception = False

    def test_every_registration_form_is_closed_with_an_explanation_and_creates_nothing(self):
        DocumentJuridique.objects.create(type="cgu", version="1.0", langue="fr", titre="T", contenu="Texte [À COMPLÉTER].\n")     # un brouillon seulement
        for nom in ROUTES:
            with self.subTest(nom):
                page = self.client.get(reverse(nom))
                self.assertEqual(page.status_code, 503)
                self.assertContains(page, "momentanément fermées", status_code=503)
                envoi = self.client.post(reverse(nom), {**PARTICULIER, "accepte_cgu": "on", "version_cgu": "1", "empreinte_cgu": "x"})
                self.assertEqual(envoi.status_code, 503)
        self.assertFalse(User.objects.exists())
        self.assertFalse(AcceptationJuridique.objects.exists())

    def test_the_choice_page_says_that_registration_is_closed_instead_of_leading_to_a_closed_form(self):
        page = self.client.get(reverse("accounts_register_index"))
        self.assertContains(page, "momentanément fermées", status_code=503)
        self.assertNotContains(page, reverse("accounts_register_particulier"), status_code=503)


@override_settings(PUBLIC_SIGNUP=True)
class InscriptionAvecCguTests(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.document = cgu_publiee()

    def envoyer(self, nom="accounts_register_particulier", donnees=None, **acceptation):
        base = {**(donnees or PARTICULIER), **donnees_acceptation(self.document)}
        for cle, valeur in acceptation.items():
            if valeur is None:
                base.pop(cle, None)
            else:
                base[cle] = valeur
        return self.client.post(reverse(nom), base)

    def test_the_form_presents_an_unchecked_box_the_version_and_the_fingerprint_with_a_link_to_the_text(self):
        for nom in ROUTES:
            with self.subTest(nom):
                page = self.client.get(reverse(nom)).content.decode()
                self.assertIn('name="accepte_cgu"', page)
                self.assertNotRegex(page, r'name="accepte_cgu"[^>]*checked|checked[^>]*name="accepte_cgu"')
                self.assertIn(f'name="version_cgu" value="{self.document.pk}"', page)
                self.assertIn(f'name="empreinte_cgu" value="{self.document.empreinte}"', page)
                self.assertIn(reverse("conditions_generales"), page)

    def test_a_ticked_box_creates_the_account_and_the_exact_proof(self):       # LEG-01
        reponse = self.envoyer()
        self.assertEqual(reponse.status_code, 302)
        utilisateur = User.objects.get(email="jean@exemple.test")
        preuve = AcceptationJuridique.objects.get()
        self.assertEqual((preuve.utilisateur, preuve.document, preuve.contexte), (utilisateur, self.document, "signup"))
        self.assertEqual(preuve.empreinte_acceptee, self.document.empreinte)

    def test_an_enterprise_registration_records_the_proof_too(self):
        reponse = self.envoyer("accounts_register_entrep", ENTREPRISE)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(AcceptationJuridique.objects.count(), 1)

    def test_a_missing_box_a_draft_a_future_version_or_a_wrong_fingerprint_create_neither_account_nor_proof(self):    # LEG-02
        brouillon = DocumentJuridique.objects.create(type="cgu", version="2.0", langue="fr", titre="T", contenu="x")
        futur = DocumentJuridique.objects.create(type="cgu", version="3.0", langue="fr", titre="T", contenu="Texte propre futur.\n")
        futur.publier(en_vigueur_le=timezone.now() + timedelta(days=10))
        cas = {"case absente": {"accepte_cgu": None}, "case vide": {"accepte_cgu": ""},
               "brouillon": {"version_cgu": str(brouillon.pk), "empreinte_cgu": brouillon.empreinte},
               "version future": {"version_cgu": str(futur.pk), "empreinte_cgu": futur.empreinte},
               "empreinte différente": {"empreinte_cgu": "0" * 64}, "empreinte absente": {"empreinte_cgu": None},
               "version absente": {"version_cgu": None}, "version illisible": {"version_cgu": "abc"}}
        for nom, surcharges in cas.items():
            with self.subTest(nom):
                reponse = self.envoyer(**surcharges)
                attendu = 200 if "case" in nom else 409                      # case manquante : on réaffiche ; version inacceptable : conflit
                self.assertEqual(reponse.status_code, attendu, nom)
                self.assertFalse(User.objects.filter(email="jean@exemple.test").exists())
        self.assertFalse(AcceptationJuridique.objects.exists())

    def test_a_missing_box_explains_what_to_do(self):
        self.assertContains(self.envoyer(accepte_cgu=None), "accepter les conditions générales")

    def test_a_version_published_between_display_and_submit_gives_a_conflict_and_presents_the_new_one(self):   # LEG-03
        nouvelle = DocumentJuridique.objects.create(type="cgu", version="2.0", langue="fr", titre="T", contenu="Texte propre v2.\n")
        nouvelle.publier(en_vigueur_le=timezone.now() + timedelta(seconds=1))
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(days=1)):
            reponse = self.envoyer()                                         # le formulaire présentait encore la 1.0
        self.assertEqual(reponse.status_code, 409)
        self.assertContains(reponse, f'name="version_cgu" value="{nouvelle.pk}"', status_code=409)
        self.assertContains(reponse, "ont changé", status_code=409)
        self.assertFalse(User.objects.exists())
        self.assertFalse(AcceptationJuridique.objects.exists())

    def test_a_double_submission_gives_one_account_one_proof_and_keeps_the_first_date(self):       # LEG-04
        self.envoyer()
        premiere = AcceptationJuridique.objects.get().acceptee_le
        self.envoyer()
        self.assertEqual(User.objects.filter(email="jean@exemple.test").count(), 1)
        self.assertEqual(AcceptationJuridique.objects.count(), 1)
        self.assertEqual(AcceptationJuridique.objects.get().acceptee_le, premiere)

    def test_if_the_proof_cannot_be_recorded_the_account_is_not_created(self):
        with mock.patch("accounts.views.enregistrer_acceptation", side_effect=AcceptationRefusee("obsolete")):
            reponse = self.envoyer()
        self.assertEqual(reponse.status_code, 409)
        self.assertFalse(User.objects.exists())

    def test_the_posted_fingerprint_is_checked_not_trusted(self):
        """Une empreinte libre fournie par le navigateur n'est jamais enregistrée : la preuve porte l'empreinte du texte publié."""
        self.envoyer()
        self.assertEqual(AcceptationJuridique.objects.get().empreinte_acceptee, hashlib.sha256(self.document.contenu.encode("utf-8")).hexdigest())

    def test_the_registration_closed_by_the_setting_is_still_a_404(self):
        with override_settings(PUBLIC_SIGNUP=False):
            self.assertEqual(self.client.get(reverse("accounts_register_particulier")).status_code, 404)


class AdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("admin-acceptation", "a@acceptation.fr", "x")

    def setUp(self):
        self.client.force_login(self.admin)

    def action(self, nom, *documents):
        return self.client.post(reverse("admin:core_documentjuridique_changelist"),
                                {"action": nom, "_selected_action": [d.pk for d in documents]}, follow=True)

    def test_the_publish_action_records_who_published(self):
        document = DocumentJuridique.objects.create(type="cgu", version="5.0", langue="fr", titre="T", contenu="Texte propre.\n")
        self.action("publier_les_documents", document)
        document.refresh_from_db()
        self.assertEqual((document.statut, document.publie_par), ("publie", self.admin))

    def test_the_archive_action_archives_a_published_version_and_refuses_a_draft(self):
        publie = cgu_publiee()
        brouillon = DocumentJuridique.objects.create(type="cgu", version="6.0", langue="fr", titre="T", contenu="x")
        reponse = self.action("archiver_les_documents", publie, brouillon)
        publie.refresh_from_db()
        brouillon.refresh_from_db()
        self.assertEqual((publie.statut, brouillon.statut), ("archive", "brouillon"))
        self.assertContains(reponse, "Seule une version publiée peut être archivée")

    def test_the_proofs_can_be_read_but_never_created_changed_or_deleted_from_the_admin(self):
        document = cgu_publiee()
        preuve = enregistrer_acceptation(self.admin, version_id=document.pk, empreinte_presentee=document.empreinte, contexte="signup")
        self.assertEqual(self.client.get(reverse("admin:core_acceptationjuridique_changelist")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:core_acceptationjuridique_change", args=[preuve.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:core_acceptationjuridique_add")).status_code, 403)
        self.assertEqual(self.client.post(reverse("admin:core_acceptationjuridique_delete", args=[preuve.pk]), {"post": "yes"}).status_code, 403)
        self.assertTrue(AcceptationJuridique.objects.filter(pk=preuve.pk).exists())
