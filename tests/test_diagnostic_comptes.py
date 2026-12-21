"""Diagnostic des comptes existants : LECTURE SEULE, classe les ambiguïtés, ne fusionne ni ne modifie jamais rien."""
import json
import secrets
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from core.diagnostic_comptes import (
    ABONNEMENT_MANQUANT,
    AGENCE_SANS_GERANT_ACTIF,
    COMPTE_SANS_AGENCE,
    EMAIL_DOUBLON,
    EMAIL_VIDE,
    PLUSIEURS_AGENCES,
    ROLE_D_UNE_AUTRE_AGENCE,
    diagnostiquer,
)
from core.models import Membre, Organisation, Role, RoleDefini

User = get_user_model()


def _creer(username, email, **extra):
    user = User(username=username, email=email, **extra)
    user.set_password(secrets.token_urlsafe(12))
    user.sans_agence_automatique = True
    user.save()
    return user


def _par_code(constats, code):
    return [c for c in constats if c.code == code]


class DiagnosticTests(TestCase):
    def setUp(self):
        self.alpha = Organisation.objects.create(nom="Alpha")
        self.bravo = Organisation.objects.create(nom="Bravo")

    def test_an_account_without_agency_is_reported_not_repaired(self):
        seul = _creer("seul", "seul@x.fr")
        constats = diagnostiquer()
        self.assertEqual([c.sujet for c in _par_code(constats, COMPTE_SANS_AGENCE)], [seul.pk])
        self.assertFalse(Membre.objects.filter(user=seul).exists())

    def test_an_account_with_several_agencies_is_reported(self):
        zoe = _creer("zoe", "zoe@x.fr")
        Membre.objects.create(user=zoe, organisation=self.alpha, role=Role.GERANT)
        Membre.objects.create(user=zoe, organisation=self.bravo, role=Role.GERANT)
        self.assertEqual([c.sujet for c in _par_code(diagnostiquer(), PLUSIEURS_AGENCES)], [zoe.pk])

    def test_duplicate_emails_are_grouped_ignoring_case_and_never_merged(self):
        a = _creer("a", "Bob@x.fr")
        b = _creer("b", "bob@x.fr")
        _creer("c", "carl@x.fr")
        doublons = _par_code(diagnostiquer(), EMAIL_DOUBLON)
        self.assertEqual(len(doublons), 1)
        self.assertEqual(sorted(doublons[0].sujet), sorted([a.pk, b.pk]))
        self.assertEqual(User.objects.filter(pk__in=[a.pk, b.pk]).count(), 2)

    def test_empty_emails_are_reported(self):
        vide = _creer("vide", "")
        self.assertEqual([c.sujet for c in _par_code(diagnostiquer(), EMAIL_VIDE)], [vide.pk])

    def test_an_agency_without_active_manager_and_without_subscription_is_reported(self):
        collab = _creer("collab", "c@x.fr")
        Membre.objects.create(user=collab, organisation=self.alpha, role=Role.COLLABORATEUR)
        constats = diagnostiquer()
        self.assertIn(self.alpha.pk, [c.sujet for c in _par_code(constats, AGENCE_SANS_GERANT_ACTIF)])
        self.assertIn(self.alpha.pk, [c.sujet for c in _par_code(constats, ABONNEMENT_MANQUANT)])

    def test_a_role_that_belongs_to_another_agency_is_reported(self):
        role = RoleDefini.objects.create(organisation=self.bravo, code="x", nom="X")
        membre = Membre.objects.create(user=_creer("m", "m@x.fr"), organisation=self.alpha, role=Role.LECTURE_SEULE)
        Membre.objects.filter(pk=membre.pk).update(role_agence=role)
        self.assertEqual([c.sujet for c in _par_code(diagnostiquer(), ROLE_D_UNE_AUTRE_AGENCE)], [membre.pk])

    def test_the_command_modifies_nothing_and_can_print_json(self):
        _creer("a", "dup@x.fr")
        _creer("b", "DUP@x.fr")
        avant = (User.objects.count(), Membre.objects.count(), Organisation.objects.count())
        sortie = StringIO()
        call_command("diagnostiquer_comptes", "--json", stdout=sortie)
        self.assertEqual((User.objects.count(), Membre.objects.count(), Organisation.objects.count()), avant)
        donnees = json.loads(sortie.getvalue())
        self.assertIn(EMAIL_DOUBLON, {c["code"] for c in donnees["constats"]})
        self.assertNotIn("dup@x.fr", sortie.getvalue().lower())     # jamais d'adresse dans la sortie : des identifiants seulement

    def test_the_command_text_output_summarises_counts(self):
        sortie = StringIO()
        call_command("diagnostiquer_comptes", stdout=sortie)
        self.assertIn("comptes", sortie.getvalue())
