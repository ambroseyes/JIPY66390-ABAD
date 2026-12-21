"""Profil progressif : service pur de complétude (progression et champs exigés par fonctionnalité)."""
import secrets

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from profils import completude
from profils.completude import (
    ALERTES_SMS,
    COMPTE_PROFESSIONNEL,
    CREER_ORGANISATION,
    SOUSCRIRE_OFFRE,
    ChampManquant,
    Progression,
)
from profils.models import ProfilUtilisateur
from profils.services import assurer_profil

User = get_user_model()


def nouvel_utilisateur(nom="ines", **extra):
    return User.objects.create_user(nom, f"{nom}@exemple.test", secrets.token_urlsafe(16), **extra)


class EvaluationPureTests(SimpleTestCase):
    """Aucune base : les règles ne dépendent que des valeurs fournies."""

    def test_empty_values_give_zero_percent_and_every_counted_field_remaining(self):
        resultat = completude.evaluer({})
        self.assertEqual(resultat.pourcentage, 0)
        self.assertEqual(resultat.renseignes, 0)
        self.assertGreater(len(resultat.restants), 0)
        self.assertFalse(resultat.complet)

    def test_a_filled_field_leaves_the_remaining_list(self):
        resultat = completude.evaluer({"telephone": "+33612345678"})
        self.assertNotIn("telephone", [c.nom for c in resultat.restants])
        self.assertGreater(resultat.pourcentage, 0)

    def test_blank_or_whitespace_values_do_not_count(self):
        self.assertEqual(completude.evaluer({"telephone": "   ", "ville": ""}).renseignes, 0)

    def test_professional_fields_are_not_counted_for_a_personal_user(self):
        perso = completude.evaluer({"type_utilisateur": "personnel"})
        pro = completude.evaluer({"type_utilisateur": "professionnel"})
        noms_perso = {c.nom for c in perso.restants}
        self.assertNotIn("raison_sociale", noms_perso)
        self.assertIn("raison_sociale", {c.nom for c in pro.restants})
        self.assertLess(perso.total, pro.total)

    def test_everything_filled_gives_one_hundred_percent(self):
        valeurs = {c.nom: "x" for c in completude.CHAMPS}
        valeurs["type_utilisateur"] = "professionnel"
        resultat = completude.evaluer(valeurs)
        self.assertEqual(resultat.pourcentage, 100)
        self.assertTrue(resultat.complet)
        self.assertEqual(resultat.restants, ())

    def test_results_are_frozen_dataclasses(self):
        resultat = completude.evaluer({})
        with self.assertRaises(AttributeError):
            resultat.pourcentage = 50  # type: ignore[misc]
        self.assertIsInstance(resultat, Progression)
        self.assertIsInstance(resultat.restants[0], ChampManquant)
        with self.assertRaises(AttributeError):
            resultat.restants[0].nom = "autre"  # type: ignore[misc]

    def test_each_remaining_field_names_the_features_that_need_it(self):
        phone = next(c for c in completude.evaluer({}).restants if c.nom == "telephone")
        self.assertIn(completude.FONCTIONNALITES[ALERTES_SMS].libelle, phone.fonctionnalites)

    def test_required_fields_for_sms_alerts_is_only_the_phone(self):
        manquants = completude.manquants_pour({}, ALERTES_SMS)
        self.assertEqual([c.nom for c in manquants], ["telephone"])
        self.assertEqual(completude.manquants_pour({"telephone": "+33612345678"}, ALERTES_SMS), ())

    def test_subscribing_requires_identity_and_postal_address_only(self):
        noms = {c.nom for c in completude.manquants_pour({}, SOUSCRIRE_OFFRE)}
        self.assertEqual(noms, {"prenom", "nom", "adresse", "code_postal", "ville", "pays"})
        self.assertNotIn("raison_sociale", noms)

    def test_professional_features_ignore_the_personal_only_rule(self):
        noms = {c.nom for c in completude.manquants_pour({"type_utilisateur": "personnel"}, CREER_ORGANISATION)}
        self.assertIn("raison_sociale", noms)
        self.assertIn(COMPTE_PROFESSIONNEL, completude.FONCTIONNALITES)

    def test_unknown_feature_is_refused(self):
        with self.assertRaises(KeyError):
            completude.manquants_pour({}, "inexistante")

    def test_every_feature_field_exists_in_the_registry(self):
        noms = {c.nom for c in completude.CHAMPS}
        for fonctionnalite in completude.FONCTIONNALITES.values():
            self.assertLessEqual(set(fonctionnalite.champs), noms)
            self.assertTrue(fonctionnalite.champs)


class ProgressionPourUnCompteTests(TestCase):
    def test_a_fresh_account_without_any_form_is_incomplete_but_valid(self):
        user = nouvel_utilisateur(first_name="Ines", last_name="Mba")
        resultat = completude.progression(user)
        self.assertNotIn("prenom", {c.nom for c in resultat.restants})
        self.assertNotIn("nom", {c.nom for c in resultat.restants})
        self.assertGreater(resultat.pourcentage, 0)
        self.assertLess(resultat.pourcentage, 100)
        self.assertFalse(ProfilUtilisateur.objects.filter(user=user).exists())    # lire ne crée rien

    def test_provider_account_with_only_name_and_email_has_phone_missing_for_sms(self):
        user = nouvel_utilisateur(first_name="Ines", last_name="Mba")
        self.assertEqual([c.nom for c in completude.exiger(user, ALERTES_SMS)], ["telephone"])
        self.assertEqual(completude.exiger(user, SOUSCRIRE_OFFRE)[0].nom, "adresse")

    def test_name_comes_from_the_user_and_other_values_from_the_profile(self):
        user = nouvel_utilisateur(first_name="Ines", last_name="Mba")
        profil = assurer_profil(user)
        profil.telephone = "+237699806665"
        profil.save()
        self.assertEqual(completude.exiger(user, ALERTES_SMS), ())

    def test_existing_registration_data_is_reused_not_asked_again(self):
        from accounts.models import UserImmoNoPro
        user = nouvel_utilisateur()
        UserImmoNoPro.objects.create(user=user, nom="Mba", prenom="Ines", adresse="1 rue A", code_postal="75001",
                                     numero_tel1="+33100000001", numero_tel2="+33600000002")
        self.assertEqual(completude.exiger(user, ALERTES_SMS), ())
        noms = {c.nom for c in completude.exiger(user, SOUSCRIRE_OFFRE)}
        self.assertEqual(noms, {"ville", "pays"})

    def test_two_users_are_isolated(self):
        a, b = nouvel_utilisateur("a"), nouvel_utilisateur("b")
        profil = assurer_profil(a)
        profil.telephone = "+33612345678"
        profil.save()
        self.assertEqual(completude.exiger(a, ALERTES_SMS), ())
        self.assertEqual(len(completude.exiger(b, ALERTES_SMS)), 1)

    def test_assurer_profil_is_idempotent_and_blank(self):
        user = nouvel_utilisateur()
        premier, second = assurer_profil(user), assurer_profil(user)
        self.assertEqual(premier.pk, second.pk)
        self.assertEqual(ProfilUtilisateur.objects.filter(user=user).count(), 1)
        self.assertEqual((premier.telephone, premier.pays, premier.type_utilisateur), ("", "", ""))
