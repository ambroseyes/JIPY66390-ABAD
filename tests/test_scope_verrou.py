"""`verrouiller_agence` : verrou de ligne sur l'organisation (ou, sans organisation, sur le compte), pour sérialiser les contrôles « puis écrire »."""
from django.db import transaction

from core.models import Membre, Role
from core.scope import verrouiller_agence
from tests.support_graphe import BaseGraphe, membre


class VerrouillerAgenceTests(BaseGraphe):
    def test_it_accepts_an_organisation_or_a_user_and_returns_the_locked_organisation_or_none(self):
        autre = membre("gerant2", self.agence, Role.GERANT)
        with transaction.atomic():
            self.assertEqual(verrouiller_agence(self.agence), self.agence)
            self.assertEqual(verrouiller_agence(autre), self.agence)

    def test_a_user_without_organisation_locks_nothing_but_does_not_fail(self):
        from django.contrib.auth import get_user_model
        seul = get_user_model().objects.create_user("seul", password="x-" + "y" * 12)
        Membre.objects.filter(user=seul).delete()      # un signal crée une agence à chaque nouveau compte
        with transaction.atomic():
            self.assertIsNone(verrouiller_agence(seul))
