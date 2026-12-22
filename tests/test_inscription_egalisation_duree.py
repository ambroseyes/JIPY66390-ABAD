"""D-R-03 (durée) : une adresse déjà utilisée ne doit pas se deviner à la durée de la réponse.

On ne mesure PAS de temps (instable) : on compte le travail coûteux. La branche « adresse connue » doit faire le même hachage de mot de passe
(même hacheur, même coût) et le même envoi d'e-mail que la branche « adresse neuve », sans jamais stocker ni journaliser le mot de passe."""
import logging
import smtplib
from unittest import mock

from django.contrib.auth.hashers import PBKDF2PasswordHasher
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from tests.juridique import cgu_publiee, donnees_acceptation
from tests.test_inscription_parcours import MOT_DE_PASSE, PARCOURS

_ENCODE_REEL = PBKDF2PasswordHasher.encode


class _Hachages:
    """Enregistre chaque hachage PBKDF2 (mot de passe, itérations) tout en gardant le vrai comportement."""

    def __init__(self):
        self.appels = []

    def __enter__(self):
        def espion(hacheur, password, salt, iterations=None):
            self.appels.append((password, iterations or hacheur.iterations))
            return _ENCODE_REEL(hacheur, password, salt, iterations)

        self._patch = mock.patch.object(PBKDF2PasswordHasher, "encode", autospec=True, side_effect=espion)
        self._patch.start()
        return self

    def __exit__(self, *exc):
        self._patch.stop()


class EgalisationDureeInscriptionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cgu = cgu_publiee()

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _poster(self, nom, donnees):
        self.client.logout()
        return self.client.post(reverse(nom), {**donnees, **donnees_acceptation(self.cgu)}, follow=True)

    def _travail(self, nom, donnees, adresse_connue):
        """Renvoie (hachages, e-mails envoyés) pour une inscription sur adresse neuve ou connue."""
        User.objects.all().delete()
        cache.clear()
        mail.outbox.clear()
        if adresse_connue:
            User.objects.create_user(username=donnees["email"], email=donnees["email"], password="Titulaire!" + MOT_DE_PASSE)
        with _Hachages() as hachages:
            self._poster(nom, donnees)
        return hachages.appels, list(mail.outbox)

    def test_known_address_hashes_the_submitted_password_with_the_same_cost_as_a_new_address(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                neuve, _ = self._travail(nom, donnees, adresse_connue=False)
                connue, _ = self._travail(nom, donnees, adresse_connue=True)
                self.assertEqual([c for c in neuve if c[0] == MOT_DE_PASSE], [(MOT_DE_PASSE, neuve[0][1])])
                self.assertEqual(connue, neuve, "même nombre de hachages, même mot de passe, même nombre d'itérations")

    def test_both_branches_send_exactly_one_text_email_of_the_same_kind(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                _, envoyes_neuve = self._travail(nom, donnees, adresse_connue=False)
                _, envoyes_connue = self._travail(nom, donnees, adresse_connue=True)
                self.assertEqual((len(envoyes_neuve), len(envoyes_connue)), (1, 1))
                self.assertEqual(envoyes_connue[0].to, [donnees["email"]])
                self.assertEqual(envoyes_connue[0].alternatives, [], "l'e-mail d'information reste du texte seul")
                self.assertNotRegex(envoyes_connue[0].body, r"https?://")

    def test_the_dummy_hash_is_never_stored_and_the_holder_keeps_their_password(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                User.objects.all().delete()
                titulaire = User.objects.create_user(username=donnees["email"], email=donnees["email"], password="Titulaire!" + MOT_DE_PASSE)
                avant = User.objects.get(pk=titulaire.pk).password
                self._poster(nom, donnees)
                self.assertEqual(list(User.objects.values_list("password", flat=True)), [avant])
                self.assertFalse(User.objects.get(pk=titulaire.pk).check_password(MOT_DE_PASSE))

    def test_the_submitted_password_is_never_logged_even_when_the_email_fails(self):
        for nom, donnees in PARCOURS.items():
            with self.subTest(type=nom):
                User.objects.all().delete()
                cache.clear()
                User.objects.create_user(username=donnees["email"], email=donnees["email"], password="Titulaire!" + MOT_DE_PASSE)
                with self.assertLogs(level=logging.DEBUG) as journal, mock.patch(
                    "accounts.utility.function.send_mail", side_effect=smtplib.SMTPException("panne")
                ):
                    reponse = self._poster(nom, donnees)
                self.assertEqual(reponse.status_code, 200)
                sortie = "\n".join(journal.output) + "\n".join(r.getMessage() for r in journal.records)
                self.assertNotIn(MOT_DE_PASSE, sortie)
                self.assertNotIn(donnees["email"], sortie)
