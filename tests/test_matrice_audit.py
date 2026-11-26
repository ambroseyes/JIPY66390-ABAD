"""P5.4 : chaque modification de la matrice réglementaire laisse une trace dans la piste d'audit.

Qui a créé, modifié, validé ou retiré quelle règle, et quand : c'est ce qui rendra la matrice défendable le jour où un juriste l'aura validée.
La piste ne contient JAMAIS le texte de la source ni la référence de validation (seulement le code, la version, le statut et l'opération).
Toutes les règles ci-dessous sont FICTIVES (jeu de test) : aucune règle légale réelle.
"""
import datetime
from unittest import mock

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from audit.models import Action, AuditEvent
from md_conformite.models import MARQUE_FICTIVE, RegleConformite

D = datetime.date
CODE, PROFIL = "regle-fictive-audit", "profil-fictif"
TEXTE_DE_SOURCE = "SOURCE FICTIVE UNIQUE-4417 ne doit jamais apparaître dans la piste"
TEXTE_DE_REFERENCE = "VALIDATION FICTIVE UNIQUE-8823"


def champs(**overrides):
    return {"code": CODE, "version": 1, "profil": PROFIL, "intitule": f"{MARQUE_FICTIVE} Règle d'audit", "fictive": True,
            "periodicite_mois": 12, "source": TEXTE_DE_SOURCE, "date_consultation": D(2026, 1, 10),
            "reference_validation": TEXTE_DE_REFERENCE, "date_validation": D(2026, 2, 1), "valide_du": D(2026, 1, 1),
            "statut": RegleConformite.BROUILLON, **overrides}


def evenements():
    return list(AuditEvent.objects.filter(action=Action.REGLE_CONFORMITE).order_by("pk"))


def formulaire_admin(**overrides):
    """Champs postés par le formulaire d'administration d'un brouillon."""
    donnees = {"code": CODE, "version": 1, "profil": PROFIL, "intitule": f"{MARQUE_FICTIVE} Règle d'audit", "fictive": "on",
               "periodicite_mois": 12, "source": TEXTE_DE_SOURCE, "date_consultation": "2026-01-10",
               "reference_validation": TEXTE_DE_REFERENCE, "date_validation": "2026-02-01", "valide_du": "2026-01-01",
               "statut": "brouillon", **overrides}
    return donnees


class TraceTests(TestCase):
    def test_creating_a_rule_is_recorded_with_its_identity_and_never_its_texts(self):
        r = RegleConformite.objects.create(**champs())
        (evenement,) = evenements()
        self.assertEqual(evenement.objet_type, "md_conformite.regleconformite")
        self.assertEqual(evenement.objet_id, str(r.pk))
        self.assertEqual(evenement.details, {"operation": "creee", "code": CODE, "version": 1, "statut": "brouillon"})
        trace = str(AuditEvent.objects.values_list("details", "objet_type", "objet_id"))
        self.assertNotIn("UNIQUE-4417", trace)
        self.assertNotIn("UNIQUE-8823", trace)

    def test_editing_a_draft_is_recorded_once_and_a_save_without_change_is_not(self):
        r = RegleConformite.objects.create(**champs())
        r.save()                                                   # rien n'a changé
        self.assertEqual(len(evenements()), 1)
        r.periodicite_mois = 6
        r.save()
        self.assertEqual([e.details["operation"] for e in evenements()], ["creee", "modifiee"])

    def test_validating_and_retiring_are_recorded_as_such(self):
        r = RegleConformite.objects.create(**champs())
        r.statut = RegleConformite.VALIDEE
        r.save()
        r.statut = RegleConformite.RETIREE
        r.save()
        self.assertEqual([(e.details["operation"], e.details["statut"]) for e in evenements()],
                         [("creee", "brouillon"), ("validee", "validee"), ("retiree", "retiree")])

    def test_a_save_of_a_validated_rule_without_change_is_not_recorded(self):
        r = RegleConformite.objects.create(**champs(statut=RegleConformite.VALIDEE))
        r.save()
        self.assertEqual(len(evenements()), 1)

    def test_refused_changes_leave_no_trace(self):
        r = RegleConformite.objects.create(**champs(statut=RegleConformite.VALIDEE))
        r.source = "modifiée"
        with self.assertRaises(ValidationError):
            r.save()
        incomplet = RegleConformite.objects.create(**champs(version=2))
        incomplet.source = ""
        incomplet.statut = RegleConformite.VALIDEE
        with self.assertRaises(IntegrityError), transaction.atomic():
            incomplet.save()
        self.assertEqual([e.details["operation"] for e in evenements()], ["creee", "creee"])

    def test_an_audit_failure_never_blocks_the_change(self):
        with mock.patch("audit.services.AuditEvent.objects.create", side_effect=RuntimeError("panne")):
            r = RegleConformite.objects.create(**champs())
        self.assertTrue(RegleConformite.objects.filter(pk=r.pk).exists())

    def test_a_change_made_outside_any_request_is_recorded_without_actor(self):
        RegleConformite.objects.create(**champs())
        (evenement,) = evenements()
        self.assertIsNone(evenement.acteur_id)


class AdminTraceTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin", "admin@agence-a.fr", None)
        self.client.force_login(self.admin)
        self.client.raise_request_exception = False

    def test_a_rule_created_in_the_admin_names_the_person_who_did_it(self):
        reponse = self.client.post(reverse("admin:md_conformite_regleconformite_add"), formulaire_admin())
        self.assertEqual(reponse.status_code, 302)
        (evenement,) = evenements()
        self.assertEqual((evenement.acteur_id, evenement.details["operation"]), (self.admin.pk, "creee"))

    def test_validating_then_retiring_in_the_admin_are_both_traced_with_the_actor(self):
        r = RegleConformite.objects.create(**champs())
        url = reverse("admin:md_conformite_regleconformite_change", args=[r.pk])
        self.client.post(url, formulaire_admin(statut="validee"))
        self.client.post(url, {"statut": "retiree"})                        # règle validée : seul le statut est modifiable
        trace = [(e.details["operation"], e.acteur_id) for e in evenements()]
        self.assertEqual(trace, [("creee", None), ("validee", self.admin.pk), ("retiree", self.admin.pk)])

    def test_an_illegal_change_in_the_admin_leaves_no_trace(self):
        r = RegleConformite.objects.create(**champs(statut=RegleConformite.VALIDEE))
        url = reverse("admin:md_conformite_regleconformite_change", args=[r.pk])
        self.client.post(url, {"statut": "brouillon"})
        self.assertEqual([e.details["operation"] for e in evenements()], ["creee"])

    def test_deleting_a_draft_in_the_admin_is_recorded_as_a_deletion_with_the_actor(self):
        r = RegleConformite.objects.create(**champs())
        self.client.post(reverse("admin:md_conformite_regleconformite_delete", args=[r.pk]), {"post": "yes"})
        suppression = AuditEvent.objects.get(action=Action.SUPPRESSION, objet_type="md_conformite.regleconformite")
        self.assertEqual((suppression.acteur_id, suppression.objet_id), (self.admin.pk, str(r.pk)))
