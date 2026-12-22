"""Nettoyage ciblé pour les TransactionTestCase sous PostgreSQL.

Le nettoyage habituel d'un TransactionTestCase (TRUNCATE de toutes les tables) échoue sur le journal d'audit, protégé en ajout seul :
ces tests le désactivent (`_fixture_teardown`) et suppriment eux-mêmes leurs lignes. Les journaux métier immuables (règlements,
événements d'abonnement) refusent la suppression par l'ORM ; la suppression brute ci-dessous ne touche que les lignes du queryset
donné, jamais la piste d'audit.
"""


def supprimer_brut(*querysets):
    """Supprime les lignes de chaque queryset, dans l'ordre donné, sans passer par les gardes d'immuabilité du modèle."""
    for queryset in querysets:
        queryset._raw_delete(queryset.db)


class RetireLesMembresCrees:
    """À mélanger à un TransactionTestCase qui désactive `_fixture_teardown` : retire en fin de test les appartenances créées par le test.

    Un compte rattaché à plusieurs agences (fonction multi-agences) laisserait sinon des lignes `core_membre` dont le même utilisateur
    figure deux fois ; les tests de migration qui REVIENNENT avant la migration rendant `user` unique échoueraient alors sur PostgreSQL,
    qui vérifie l'unicité à la création de l'index (SQLite n'ayant jamais ces données, la base y étant recréée).
    """

    def setUp(self):
        from django.contrib.auth.models import User
        dernier = User.objects.order_by("-pk").values_list("pk", flat=True).first() or 0
        self.addCleanup(self._retirer_membres_crees, dernier)
        super().setUp()

    @staticmethod
    def _retirer_membres_crees(dernier_utilisateur):
        from core.models import Membre
        supprimer_brut(Membre.objects.filter(user_id__gt=dernier_utilisateur))
