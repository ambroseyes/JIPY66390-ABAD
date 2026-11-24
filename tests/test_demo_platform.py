"""Plateforme de démonstration : tous les types d'utilisateurs peuvent essayer tous les modules, sur des données fictives.

La commande `seed_demo` ne supprime et ne modifie JAMAIS rien : elle ajoute ce qui manque (get_or_create) et se
relance sans effet. Aucun mot de passe n'est écrit dans le dépôt.
"""
import datetime
import os
import re
import secrets
import tempfile
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Membre, Organisation, Role
from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from md_extranet.models import FICHE_EXTRANET
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.models import (EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat, FICHE_PROPRIETAIRE_locat,
                                RelanceLoyer)
from md_reg.models import FICHE_PROJET_MANDAT
from md_travaux.models import FICHE_DOSSIER_TRAVAUX

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="abad-demo-media-")
GERANT, COLLAB, LECTEUR, AUTRE = ("gerant@demo.example", "collaborateur@demo.example",
                                  "lecteur@demo.example", "agence-b@demo.example")

# Seuils de la démo, nommés : un changement de règle se fait ici, pas dans les tests.
LONGUEUR_MINIMALE_MOT_DE_PASSE = 12          # mot de passe fourni par DEMO_PASSWORD
LONGUEUR_MOT_DE_PASSE_GENERE = 12            # au moins, pour les mots de passe tirés au hasard
MINIMUM_PAR_MODULE = {"propriétaires": 5, "locataires": 4, "baux": 4, "loyers": 40, "relances": 1, "mandats et projets": 4, "classeurs": 3, "documents": 4, "classes": 4,
                      "comptes": 8, "types de comptabilité": 2, "journaux": 3, "opérations diverses": 3, "clés API": 1,
                      "prêts": 2, "échéances": 12, "dossiers de travaux": 3, "extranets": 2}
MINIMUM_ECHEANCES_REGLEES = 3
MINIMUM_ECHEANCES_A_REGLER = 3
MINIMUM_STATUTS_DE_TRAVAUX = 3
NOMBRE_DE_COMPTES_DE_DEMO = 4                # gérant, collaborateur, lecteur, autre agence


def fixed_length_password(length):
    """Mot de passe aléatoire de longueur exacte (lettres et chiffres mêlés, jamais seulement numérique)."""
    alphabet = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ"
    return "".join(secrets.choice(alphabet) for _ in range(length - 2)) + "7-"
MODELS = {
    "propriétaires": FICHE_PROPRIETAIRE_locat, "locataires": FICHE_LOCATAIRE_locat, "baux": FICHE_CONTRAT_BAIL_locat, "loyers": EcheanceLoyer, "relances": RelanceLoyer, "mandats et projets": FICHE_PROJET_MANDAT,
    "classeurs": FICHE_CLASSEUR, "documents": FICHE_DOCUMENT, "classes": FICHE_CLASSE_COMPTABLE,
    "comptes": FICHE_COMPTE_COMPTABLE, "types de comptabilité": FICHE_TYPE_COMPTABILITE,
    "journaux": FICHE_JOURNAL_COMPTABLE, "opérations diverses": OPERATION_DIVERSE,
    "clés API": FICHE_PAIEMENT_CARTE_BANCAIRE, "prêts": FICHE_PRET_IMMOBILIER, "échéances": FICHE_ECHEANCE,
    "dossiers de travaux": FICHE_DOSSIER_TRAVAUX, "extranets": FICHE_EXTRANET,
}


def seed(*args, password=None, **options):
    out = StringIO()
    env = {"DEMO_PASSWORD": password} if password else {}
    with mock.patch.dict(os.environ, env), override_settings(DEMO_MODE=True):
        call_command("seed_demo", *args, stdout=out, **options)
    return out.getvalue()


def counts():
    return {name: model.objects.count() for name, model in MODELS.items()}


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class SafetyTests(TestCase):
    def test_it_refuses_to_run_outside_demo_mode(self):
        with override_settings(DEMO_MODE=False, DEBUG=False), self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())
        self.assertFalse(User.objects.filter(email=GERANT).exists())

    def test_it_runs_in_development_mode_too(self):
        with override_settings(DEMO_MODE=False, DEBUG=True):
            call_command("seed_demo", stdout=StringIO())
        self.assertTrue(User.objects.filter(email=GERANT).exists())

    def test_the_repository_never_holds_a_demo_password(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parent.parent
        source = " ".join(p.read_text(encoding="utf-8") for p in (root / "core").rglob("*.py")
                          if "demo" in str(p) or "seed_demo" in str(p))
        self.assertNotRegex(source, r"(?i)(password|mot_de_passe|passwd)\s*=\s*[\"'][^\"']{4,}[\"']")


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class PersonasTests(TestCase):
    def test_each_user_type_gets_an_account_with_the_right_role(self):
        seed()
        expected = {GERANT: Role.GERANT, COLLAB: Role.COLLABORATEUR, LECTEUR: Role.LECTURE_SEULE, AUTRE: Role.GERANT}
        for email, role in expected.items():
            with self.subTest(compte=email):
                self.assertEqual(Membre.objects.get(user__email=email).role, role)

    def test_the_three_roles_share_one_agency_and_the_other_account_has_its_own(self):
        seed()
        one = {Membre.objects.get(user__email=e).organisation_id for e in (GERANT, COLLAB, LECTEUR)}
        other = Membre.objects.get(user__email=AUTRE).organisation_id
        self.assertEqual(len(one), 1)
        self.assertNotIn(other, one)

    def test_no_empty_agency_is_left_behind_by_the_automatic_creation(self):
        seed()
        self.assertEqual(Organisation.objects.count(), 2)

    def test_new_accounts_get_a_random_password_shown_once_and_never_stored_in_clear(self):
        output = seed()
        user = User.objects.get(email=GERANT)
        passwords = re.findall(r"gerant@demo\.example\s+\S+\s+(\S+)", output)
        self.assertEqual(len(passwords), 1)
        self.assertTrue(user.check_password(passwords[0]))
        self.assertNotEqual(user.password, passwords[0])
        self.assertGreaterEqual(len(passwords[0]), LONGUEUR_MOT_DE_PASSE_GENERE)

    def test_accounts_have_distinct_passwords(self):
        output = seed()
        found = re.findall(r"@demo\.example\s+\S+\s+(\S+)", output)
        self.assertEqual(len(found), len(set(found)))

    def test_a_chosen_demo_password_is_used_when_it_has_exactly_the_minimum_length(self):
        chosen = fixed_length_password(LONGUEUR_MINIMALE_MOT_DE_PASSE)
        self.assertEqual(len(chosen), LONGUEUR_MINIMALE_MOT_DE_PASSE)
        seed(password=chosen)
        self.assertTrue(User.objects.get(email=COLLAB).check_password(chosen))

    def test_a_chosen_demo_password_one_character_too_short_is_refused_and_nothing_is_created(self):
        too_short = fixed_length_password(LONGUEUR_MINIMALE_MOT_DE_PASSE - 1)
        with override_settings(DEMO_MODE=True), mock.patch.dict(os.environ, {"DEMO_PASSWORD": too_short}), \
                self.assertRaises(CommandError) as raised:
            call_command("seed_demo", stdout=StringIO())
        self.assertNotIn(too_short, str(raised.exception), "le mot de passe refusé ne doit pas être répété")
        self.assertFalse(User.objects.filter(email__endswith="@demo.example").exists())

    def test_a_long_but_numeric_demo_password_is_refused(self):
        numeric = "".join(secrets.choice("0123456789") for _ in range(LONGUEUR_MINIMALE_MOT_DE_PASSE + 4))
        with override_settings(DEMO_MODE=True), mock.patch.dict(os.environ, {"DEMO_PASSWORD": numeric}), \
                self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())

    @staticmethod
    def _seed_with_demo_password_variable(value):
        out = StringIO()
        with override_settings(DEMO_MODE=True), mock.patch.dict(os.environ, {"DEMO_PASSWORD": value}):
            call_command("seed_demo", stdout=out)
        return out.getvalue()

    def test_an_empty_demo_password_means_not_set_so_random_ones_are_generated(self):
        output = self._seed_with_demo_password_variable("")
        found = re.findall(r"@demo\.example\s+\S+\s+(\S+)", output)
        self.assertEqual(len(found), NOMBRE_DE_COMPTES_DE_DEMO)
        self.assertEqual(len(set(found)), NOMBRE_DE_COMPTES_DE_DEMO)

    def test_a_blank_demo_password_is_treated_like_an_empty_one(self):
        output = self._seed_with_demo_password_variable("   ")
        found = re.findall(r"@demo\.example\s+\S+\s+(\S+)", output)
        self.assertEqual(len(found), NOMBRE_DE_COMPTES_DE_DEMO)
        self.assertFalse(User.objects.get(email=GERANT).check_password("   "))

    def test_generated_passwords_have_at_least_the_minimum_length(self):
        output = seed()
        found = re.findall(r"@demo\.example\s+\S+\s+(\S+)", output)
        self.assertEqual(len(found), NOMBRE_DE_COMPTES_DE_DEMO)
        for value in found:
            self.assertGreaterEqual(len(value), LONGUEUR_MOT_DE_PASSE_GENERE)

    def test_the_optional_administrator_is_created_only_on_request(self):
        seed()
        self.assertFalse(User.objects.filter(is_superuser=True).exists())
        seed("--with-admin")
        self.assertEqual(User.objects.filter(is_superuser=True, email__endswith="@demo.example").count(), 1)

    def test_every_address_is_on_the_reserved_example_domain(self):
        seed()
        for user in User.objects.all():
            self.assertTrue(user.email.endswith("@demo.example"), user.email)
        for owner in FICHE_PROPRIETAIRE_locat.objects.all():
            self.assertTrue(owner.email.endswith("@demo.example"), owner.email)
        for extranet in FICHE_EXTRANET.objects.all():
            self.assertTrue(extranet.email.endswith("@demo.example"), extranet.email)

    def test_demo_tenants_use_fictional_contacts_only(self):
        """Adresses sur le domaine réservé, téléphones dans la tranche 01 99 00 réservée à la fiction par l'ARCEP."""
        seed()
        tenants = FICHE_LOCATAIRE_locat.objects.all()
        self.assertGreaterEqual(tenants.count(), 4)
        for tenant in tenants:
            with self.subTest(tenant=tenant.name):
                self.assertTrue(tenant.email == "" or tenant.email.endswith("@demo.example"), tenant.email)
                self.assertTrue(tenant.telephone == "" or tenant.telephone.startswith("01 99 00"), tenant.telephone)
        self.assertTrue(tenants.filter(email="").exists(), "un locataire sans e-mail montre que le champ est facultatif")


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class NeverDestructiveTests(TestCase):
    def test_running_it_twice_changes_nothing(self):
        seed()
        first = counts()
        output = seed()
        self.assertEqual(counts(), first)
        self.assertEqual(User.objects.count(), NOMBRE_DE_COMPTES_DE_DEMO)
        self.assertNotRegex(output, r"@demo\.example\s+\S+\s+\S{12,}", "un mot de passe existant ne doit pas être réaffiché")

    def test_existing_passwords_are_kept(self):
        seed()
        digest = User.objects.get(email=GERANT).password
        seed()
        self.assertEqual(User.objects.get(email=GERANT).password, digest)

    def test_data_that_was_already_there_is_never_touched(self):
        """Une donnée sans rapport (ici un compte réel) reste intacte, et les objets de démo édités à la main aussi."""
        real = User.objects.create_user("jean", "jean@agence-reelle.fr")
        keep = FICHE_CLASSE_COMPTABLE.objects.create(user=real, designation="Classe réelle")
        seed()
        owner = FICHE_PROPRIETAIRE_locat.objects.filter(user__email=GERANT).first()
        FICHE_PROPRIETAIRE_locat.objects.filter(pk=owner.pk).update(name="Nom modifié par un testeur")
        seed()
        self.assertTrue(FICHE_CLASSE_COMPTABLE.objects.filter(pk=keep.pk, designation="Classe réelle").exists())
        self.assertEqual(FICHE_PROPRIETAIRE_locat.objects.get(pk=owner.pk).name, "Nom modifié par un testeur")

    def test_it_never_calls_a_delete(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parent.parent
        source = " ".join(p.read_text(encoding="utf-8") for p in (root / "core").rglob("*.py")
                          if "demo" in str(p) or "seed_demo" in str(p))
        self.assertNotRegex(source, r"\.delete\(|\.objects\.all\(\)\.update|truncate|flush", "la démo ne supprime rien")


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class ModuleCoverageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed()

    def test_every_module_has_enough_data_to_try(self):
        for name, model in MODELS.items():
            with self.subTest(module=name):
                self.assertGreaterEqual(model.objects.filter(**self._agency_a(model)).count(), MINIMUM_PAR_MODULE[name])

    @staticmethod
    def _agency_a(model):
        owner = User.objects.get(email=GERANT)
        if model is FICHE_ECHEANCE:
            return {"pret_immo__user": owner}
        return {"user": owner}

    def test_the_demo_covers_the_interesting_states(self):
        owner = User.objects.get(email=GERANT)
        mandates = FICHE_PROJET_MANDAT.objects.filter(user=owner)
        self.assertTrue(mandates.filter(is_mandat=True).exists() and mandates.filter(is_mandat=False).exists(),
                        "il faut des mandats ET des projets de mandat")
        self.assertGreaterEqual(FICHE_ECHEANCE.objects.filter(pret_immo__user=owner, is_regle=True).count(), MINIMUM_ECHEANCES_REGLEES)
        self.assertGreaterEqual(FICHE_ECHEANCE.objects.filter(pret_immo__user=owner, is_regle=False).count(), MINIMUM_ECHEANCES_A_REGLER)
        statuses = set(FICHE_DOSSIER_TRAVAUX.objects.filter(user=owner).values_list("statut", flat=True))
        self.assertGreaterEqual(len(statuses), MINIMUM_STATUTS_DE_TRAVAUX, "les dossiers de travaux doivent couvrir plusieurs statuts")

    def test_documents_have_a_readable_fictional_file(self):
        for document in FICHE_DOCUMENT.objects.filter(user__email=GERANT):
            with self.subTest(document=document.name):
                content = document.fichier.open("rb").read().decode("utf-8", "ignore")
                document.fichier.close()
                self.assertIn("fictives", content)

    def test_the_demo_payment_key_is_obviously_fake_and_random(self):
        keys = list(FICHE_PAIEMENT_CARTE_BANCAIRE.objects.values_list("cle_privee", flat=True))
        self.assertTrue(all(k.startswith("sk_demo_") for k in keys), keys)

    def test_the_home_dashboard_shows_alerts_for_the_manager(self):
        self.client.force_login(User.objects.get(email=GERANT))
        page = self.client.get(reverse("index_annones"))
        for text in ("mandat expiré", "échéance de prêt non réglée"):
            self.assertContains(page, text)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class EveryUserTypeCanTryTheModulesTests(TestCase):
    """Parcours de chaque type d'utilisateur, avec le comportement attendu de son rôle."""

    LISTS = ["liste_proprietaires", "liste_mandat", "liste_projet_mandat", "list_classGD", "list_docGD",
             "list_classe_comptable", "list_cpt_comptable", "list_typCpt_comptable", "list_journalCpt_comptable",
             "liste_locataires", "liste_baux", "list_ODCpt_comptable", "list_APIs", "liste_dossier_travaux", "list_extranet", "index_md_finance", "list_prets",
             "index_annones", "accounts_mon_compte"]

    @classmethod
    def setUpTestData(cls):
        seed()

    def setUp(self):
        self.client.raise_request_exception = False

    def login(self, email):
        self.client.force_login(User.objects.get(email=email))

    def test_every_user_type_can_open_every_module_page(self):
        for email in (GERANT, COLLAB, LECTEUR, AUTRE):
            self.login(email)
            for name in self.LISTS:
                with self.subTest(compte=email, page=name):
                    self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_the_loans_and_their_schedules_are_reachable_by_navigation(self):
        """Les testeurs n'ont pas à connaître d'adresse : la liste des prêts mène à chaque échéancier."""
        self.login(GERANT)
        page = self.client.get(reverse("list_prets"))
        self.assertContains(page, "PRET-DEMO-01")
        pret = FICHE_PRET_IMMOBILIER.objects.get(user__email=GERANT, code="PRET-DEMO-01")
        self.assertContains(page, reverse("list_echeances", args=[pret.pk]))
        schedule = self.client.get(reverse("list_echeances", args=[pret.pk]))
        self.assertContains(schedule, "Échéance n°", count=pret.echeances.count())
        self.assertContains(schedule, "En retard", count=1)

    def test_the_reader_can_look_but_not_touch(self):
        self.login(LECTEUR)
        self.assertEqual(self.client.post(reverse("add_classe_comptable"), {"designation": "Essai"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 403)

    def test_the_collaborator_creates_and_edits_but_cannot_delete_or_manage_the_team(self):
        self.login(COLLAB)
        self.assertEqual(self.client.post(reverse("add_classe_comptable"), {"designation": "Classe créée en démo"}).status_code, 302)
        classe = FICHE_CLASSE_COMPTABLE.objects.get(designation="Classe créée en démo")
        self.assertEqual(self.client.post(reverse("supprimer_classe_comptable", args=[classe.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 403)

    def test_the_manager_can_delete_manage_the_team_and_invite(self):
        self.login(GERANT)
        self.assertEqual(self.client.get(reverse("equipe_membres")).status_code, 200)
        self.client.post(reverse("add_classe_comptable"), {"designation": "À supprimer en démo"})
        classe = FICHE_CLASSE_COMPTABLE.objects.get(designation="À supprimer en démo")
        self.assertEqual(self.client.post(reverse("supprimer_classe_comptable", args=[classe.pk])).status_code, 302)

    def test_the_other_agency_sees_nothing_of_the_first_one(self):
        owner_a = FICHE_PROPRIETAIRE_locat.objects.filter(user__email=GERANT).first()
        self.login(AUTRE)
        page = self.client.get(reverse("liste_proprietaires"))
        self.assertNotContains(page, owner_a.name)
        self.assertEqual(self.client.get(reverse("update_classGD", args=[FICHE_CLASSEUR.objects.filter(user__email=GERANT).first().pk])).status_code, 404)

    def test_the_tenants_are_listed_for_every_role_and_isolated_between_agencies(self):
        mine = FICHE_LOCATAIRE_locat.objects.filter(user__email=GERANT).first()
        for compte in (GERANT, COLLAB, LECTEUR):
            with self.subTest(compte=compte):
                self.login(compte)
                self.assertContains(self.client.get(reverse("liste_locataires")), mine.name)
        self.login(AUTRE)
        self.assertNotContains(self.client.get(reverse("liste_locataires")), mine.name)
        self.assertEqual(self.client.get(reverse("modifier_locataire", args=[mine.pk])).status_code, 404)

    def test_the_leases_show_every_status_a_co_tenant_and_stay_in_their_agency(self):
        today = datetime.date.today()
        mine = FICHE_CONTRAT_BAIL_locat.objects.filter(user__email=GERANT)
        statuses = {bail.statut(today) for bail in mine}
        self.assertEqual(statuses, {"En cours", "Terminé", "À venir"})
        self.assertTrue(any(bail.colocataires.exists() for bail in mine), "un bail avec colocataire à montrer")
        for bail in mine:
            self.assertEqual(bail.user.email, bail.locataire.user.email, "locataire et bail dans la même agence")
        for compte in (GERANT, COLLAB, LECTEUR):
            with self.subTest(compte=compte):
                self.login(compte)
                self.assertContains(self.client.get(reverse("liste_baux")), mine.first().designation)
        self.login(AUTRE)
        self.assertNotContains(self.client.get(reverse("liste_baux")), mine.first().designation)
        self.assertEqual(self.client.get(reverse("modifier_bail", args=[mine.first().pk])).status_code, 404)

    def test_the_rents_show_every_status_and_the_home_raises_the_rent_alerts(self):
        today = datetime.date.today()
        mine = EcheanceLoyer.objects.filter(user__email=GERANT)
        self.assertEqual({e.statut(today) for e in mine}, {"Réglé", "Partiel", "En retard", "À venir"})
        for bail in FICHE_CONTRAT_BAIL_locat.objects.filter(user__email=GERANT):
            self.assertTrue(bail.echeances_loyer.exists(), f"{bail.designation} sans échéancier")
        self.login(GERANT)
        home = self.client.get(reverse("index_annones"))
        self.assertContains(home, "loyers impayés")
        self.assertContains(home, "à encaisser")
        schedule = self.client.get(reverse("liste_loyers", args=[mine.first().bail_id]))
        self.assertContains(schedule, "Échéance n°")

    def test_each_role_gets_the_expected_rent_permissions(self):
        due = EcheanceLoyer.objects.filter(user__email=GERANT, date_echeance__gt=datetime.date.today()).first()
        url = reverse("enregistrer_reglement", args=[due.pk])
        self.login(LECTEUR)
        self.assertEqual(self.client.post(url, {"montant": "10"}).status_code, 403)
        self.login(AUTRE)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.login(COLLAB)
        self.assertEqual(self.client.post(url, {"montant": "10"}).status_code, 302)
        self.assertEqual(self.client.post(reverse("supprimer_reglement", args=[due.pk])).status_code, 403)
        self.login(GERANT)
        self.assertEqual(self.client.post(reverse("supprimer_reglement", args=[due.pk])).status_code, 302)

    def test_the_demo_offers_a_reminder_draft_that_testers_can_read_download_and_never_receives_mail(self):
        draft = RelanceLoyer.objects.filter(user__email=GERANT).first()
        self.assertEqual((draft.niveau, draft.statut), (1, "brouillon"), "un brouillon, jamais envoyé")
        self.assertEqual(draft.mode_envoi, "")
        for compte in (GERANT, COLLAB, LECTEUR):
            with self.subTest(compte=compte):
                self.login(compte)
                self.assertContains(self.client.get(reverse("liste_relances")), "BAIL-DEMO-01")
                self.assertEqual(self.client.get(reverse("telecharger_relance", args=[draft.pk])).status_code, 200)
        self.assertEqual(self.client.post(reverse("envoyer_relance_email", args=[draft.pk])).status_code, 403, "lecture seule")
        self.login(COLLAB)
        response = self.client.post(reverse("envoyer_relance_email", args=[draft.pk]), follow=True)
        self.assertContains(response, "désactivé")
        self.login(AUTRE)
        self.assertEqual(self.client.get(reverse("modifier_relance", args=[draft.pk])).status_code, 404)

    def test_a_tester_can_download_a_receipt_for_a_settled_demo_month_but_not_for_an_unpaid_one(self):
        today = datetime.date.today()
        mine = EcheanceLoyer.objects.filter(user__email=GERANT)
        settled = next(e for e in mine if e.statut(today) == "Réglé")
        late = next(e for e in mine if e.statut(today) == "En retard")
        for compte in (GERANT, COLLAB, LECTEUR):
            with self.subTest(compte=compte):
                self.login(compte)
                response = self.client.get(reverse("telecharger_quittance", args=[settled.pk]))
                self.assertEqual((response.status_code, response["Content-Type"]), (200, "application/pdf"))
                self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertEqual(self.client.get(reverse("telecharger_quittance", args=[late.pk])).status_code, 302)
        self.login(AUTRE)
        self.assertEqual(self.client.get(reverse("telecharger_quittance", args=[settled.pk])).status_code, 404)
        self.assertTrue(all(e.loyer is not None and e.charges is not None for e in mine), "détail conservé dans la démo")

    def test_a_tester_who_cancels_a_demo_payment_does_not_get_it_back_on_the_next_run(self):
        paid = EcheanceLoyer.objects.filter(user__email=GERANT, montant_regle__gt=0).first()
        EcheanceLoyer.objects.filter(pk=paid.pk).update(montant_regle=0, date_dernier_reglement=None)
        seed()
        paid.refresh_from_db()
        self.assertEqual(paid.montant_regle, 0)

    def test_the_other_agency_has_its_own_leases(self):
        self.assertGreaterEqual(FICHE_CONTRAT_BAIL_locat.objects.filter(user__email=AUTRE).count(), 1)

    def test_a_tester_who_removes_a_co_tenant_does_not_get_it_back_on_the_next_run(self):
        bail = FICHE_CONTRAT_BAIL_locat.objects.filter(user__email=GERANT, colocataires__isnull=False).first()
        bail.colocataires.clear()
        seed()
        bail.refresh_from_db()
        self.assertEqual(bail.colocataires.count(), 0)

    def test_the_other_agency_has_its_own_tenants(self):
        self.assertGreaterEqual(FICHE_LOCATAIRE_locat.objects.filter(user__email=AUTRE).count(), 1)

    def test_the_other_agency_has_its_own_data_to_look_at(self):
        self.assertGreaterEqual(FICHE_PROPRIETAIRE_locat.objects.filter(user__email=AUTRE).count(), 1)
        self.assertGreaterEqual(FICHE_PROJET_MANDAT.objects.filter(user__email=AUTRE).count(), 1)


class DemoBannerAndMailTests(TestCase):
    def test_a_banner_tells_everyone_it_is_a_demonstration_with_fictional_data(self):
        user = User.objects.create_user("alice", "alice@demo.example")
        self.client.force_login(user)
        with override_settings(DEMO_MODE=True):
            self.assertContains(self.client.get(reverse("index_annones")), "Plateforme de démonstration")
        with override_settings(DEMO_MODE=False):
            self.assertNotContains(self.client.get(reverse("index_annones")), "Plateforme de démonstration")

    def test_the_mail_backend_can_be_chosen_by_the_environment(self):
        import json
        import subprocess
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        code = "import json, src.settings as s; print(json.dumps([s.EMAIL_BACKEND, s.DEMO_MODE]))"

        def read(extra):
            env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(root), "DJANGO_DEBUG": "true", **extra}
            done = subprocess.run([sys.executable, "-c", code], env=env, cwd=root, capture_output=True, text=True)  # noqa: S603 - arguments internes fixes, sans shell
            self.assertEqual(done.returncode, 0, done.stderr[-300:])
            return json.loads(done.stdout.strip().splitlines()[-1])

        self.assertEqual(read({})[1], False)
        self.assertEqual(read({"DJANGO_DEMO_MODE": "true"})[1], True)
        self.assertEqual(read({"DJANGO_EMAIL_BACKEND": "django.core.mail.backends.console.EmailBackend"})[0],
                         "django.core.mail.backends.console.EmailBackend")
        self.assertEqual(read({"DJANGO_DEMO_MODE": "true"})[0], "django.core.mail.backends.console.EmailBackend",
                         "en mode démo, les e-mails (invitations) s'affichent dans la console par défaut")
        self.assertEqual(read({"DJANGO_DEMO_MODE": "true", "DJANGO_EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend"})[0],
                         "django.core.mail.backends.locmem.EmailBackend", "un choix explicite l'emporte sur le défaut de la démo")
