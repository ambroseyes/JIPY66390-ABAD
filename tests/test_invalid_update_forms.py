"""Une modification refusée par la validation réaffiche le formulaire au lieu de planter (500).

Découvert en activant la journalisation : les vues de modification ne remettaient pas l'objet dans le
contexte lors d'un POST invalide, et le gabarit, qui construit son action avec cet objet, échouait.
"""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from md_extranet.models import FICHE_EXTRANET
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from tests.factories import make

# (route, fabrique des arguments d'URL à partir de l'objet, modèle)
ROUTES = [
    ("update_classe_comptable", lambda o: {"classe_id": o.pk}, FICHE_CLASSE_COMPTABLE),
    ("update_cpt_comptable", lambda o: {"cpt_id": o.pk}, FICHE_COMPTE_COMPTABLE),
    ("update_typCpt_comptable", lambda o: {"typCpt_id": o.pk}, FICHE_TYPE_COMPTABILITE),
    ("update_journalCpt_comptable", lambda o: {"journal_id": o.pk}, FICHE_JOURNAL_COMPTABLE),
    ("update_ODCpt_comptable", lambda o: {"od_id": o.pk}, OPERATION_DIVERSE),
    ("update_APIs", lambda o: {"api_id": o.pk}, FICHE_PAIEMENT_CARTE_BANCAIRE),
    ("update_pret_immo", lambda o: {"pret_id": o.pk}, FICHE_PRET_IMMOBILIER),
    ("update_echeance_immo", lambda o: {"pret_id": o.pret_immo_id, "echean_id": o.pk}, FICHE_ECHEANCE),
    ("update_extranet", lambda o: {"extra_id": o.pk}, FICHE_EXTRANET),
]


class InvalidUpdateFormTests(TestCase):
    def test_an_invalid_post_redisplays_the_form(self):
        user = User.objects.create_user("alice", "alice@agence-a.fr")
        self.client.force_login(user)
        self.client.raise_request_exception = False
        for name, kwargs, model in ROUTES:
            with self.subTest(route=name):
                obj = make(model, user)
                response = self.client.post(reverse(name, kwargs=kwargs(obj)), {})
                self.assertEqual(response.status_code, 200)
