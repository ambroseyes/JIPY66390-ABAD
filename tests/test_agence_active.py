"""IAM-3, incrément C3a : un compte peut appartenir à PLUSIEURS agences ; une seule est ACTIVE à la fois (choisie en session).

Sans choix, l'agence active est la plus ancienne adhésion (comportement identique à avant pour un compte à une agence). Une agence dont le compte n'est pas
membre n'est JAMAIS active : refus par défaut. Les fiches, droits et rôles suivent l'agence active, jamais les autres agences du même compte.
"""
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from core import services
from core.autorisation import peut
from core.catalogue import DONNEES_ECRIRE
from core.models import Membre, Organisation, Role
from core.scope import fiches_de_l_agence
from md_GED.models import FICHE_CLASSEUR
from tests.factories import make


class Base(TestCase):
    def setUp(self):
        User = get_user_model()
        self.agence_a = Organisation.objects.create(nom="A")
        self.agence_b = Organisation.objects.create(nom="B")
        self.zoe = User.objects.create_user("zoe", "zoe@x.fr")
        Membre.objects.filter(user=self.zoe).update(organisation=self.agence_a, role=Role.GERANT)
        self.chez_b = Membre.objects.create(user=self.zoe, organisation=self.agence_b, role=Role.LECTURE_SEULE)
        self.zoe = User.objects.get(pk=self.zoe.pk)


class ModeleTests(Base):
    def test_an_account_can_be_a_member_of_two_agencies_but_only_once_of_each(self):
        self.assertEqual(Membre.objects.filter(user=self.zoe).count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Membre.objects.create(user=self.zoe, organisation=self.agence_b, role=Role.COLLABORATEUR)

    def test_without_a_choice_the_oldest_membership_is_active(self):
        self.assertEqual(services.organisation_de(self.zoe), self.agence_a)
        self.assertEqual(self.zoe.membre.organisation, self.agence_a)

    def test_choosing_an_agency_switches_the_role_the_records_and_the_rights(self):
        make(FICHE_CLASSEUR, self.zoe, name="de-a", organisation=self.agence_a)
        make(FICHE_CLASSEUR, self.zoe, name="de-b", organisation=self.agence_b)
        self.assertTrue(peut(self.zoe, DONNEES_ECRIRE))
        self.assertEqual(sorted(fiches_de_l_agence(FICHE_CLASSEUR.objects.all(), self.zoe).values_list("name", flat=True)), ["de-a"])
        services.activer_agence(self.zoe, self.agence_b.pk)
        self.assertEqual(services.organisation_de(self.zoe), self.agence_b)
        self.assertEqual(self.zoe.membre.role, Role.LECTURE_SEULE)
        self.assertFalse(peut(self.zoe, DONNEES_ECRIRE))
        self.assertEqual(sorted(fiches_de_l_agence(FICHE_CLASSEUR.objects.all(), self.zoe).values_list("name", flat=True)), ["de-b"])

    def test_an_agency_the_account_does_not_belong_to_is_never_active(self):
        etrangere = Organisation.objects.create(nom="C")
        services.activer_agence(self.zoe, etrangere.pk)
        self.assertIsNone(services.organisation_de(self.zoe))
        self.assertFalse(peut(self.zoe, DONNEES_ECRIRE))
        self.assertEqual(fiches_de_l_agence(FICHE_CLASSEUR.objects.all(), self.zoe).count(), 0)

    def test_a_new_record_takes_the_active_agency(self):
        services.activer_agence(self.zoe, self.agence_b.pk)
        fiche = make(FICHE_CLASSEUR, self.zoe, name="x")
        fiche.refresh_from_db()
        self.assertEqual(fiche.organisation, self.agence_b)

    def test_the_agencies_of_an_account_are_listed_oldest_first(self):
        self.assertEqual([m.organisation for m in services.adhesions_de(self.zoe)], [self.agence_a, self.agence_b])


class SessionTests(Base):
    def test_the_session_choice_is_honoured_and_a_forged_one_is_ignored(self):
        self.client.force_login(self.zoe)
        session = self.client.session
        session["agence_active_id"] = self.agence_b.pk
        session.save()
        self.client.get(reverse("accueil")) if False else None
        reponse = self.client.get("/XXL-IMMO/equipe/")      # réservé au gérant : zoe est lecture seule dans B
        self.assertEqual(reponse.status_code, 403)
        session["agence_active_id"] = Organisation.objects.create(nom="Z").pk   # non membre : retombe sur la plus ancienne
        session.save()
        self.assertEqual(self.client.get("/XXL-IMMO/equipe/").status_code, 200)

    def test_the_session_value_is_never_trusted_for_an_agency_without_membership(self):
        self.client.force_login(self.zoe)
        session = self.client.session
        session["agence_active_id"] = "pas-un-nombre"
        session.save()
        self.assertEqual(self.client.get("/XXL-IMMO/equipe/").status_code, 200)
