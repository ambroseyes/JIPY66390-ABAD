"""La graine de démonstration respecte les référentiels PAR AGENCE (D-IAM-8).

Défaut trouvé au déploiement du 2026-12-21 : après l'éclatement des référentiels, un lieu existe en un exemplaire par agence ;
la graine cherchait par nom seul, trouvait deux lieux et s'arrêtait (`MultipleObjectsReturned`), donc l'étape `init` échouait.
"""
import tempfile

from django.test import TestCase, override_settings

from core.models import Organisation
from md_locative.models import (
    TYPE_BAIL,
    FICHE_BIEN_LOCATIVE_locat,
    FICHE_LOCATION_locat,
)
from md_travaux.models import FICHE_TYPE_TRAVAUX
from tests.test_demo_platform import seed

RACINE_MEDIA = tempfile.mkdtemp(prefix="abad-graine-media-")
REFERENTIELS = (FICHE_LOCATION_locat, FICHE_BIEN_LOCATIVE_locat, TYPE_BAIL, FICHE_TYPE_TRAVAUX)


def _comptes_de_chaque_referentiel():
    return {modele.__name__: modele.objects.count() for modele in REFERENTIELS}


@override_settings(MEDIA_ROOT=RACINE_MEDIA, PRIVATE_MEDIA_ROOT=RACINE_MEDIA)
class GraineEtReferentielsParAgenceTests(TestCase):
    def test_chaque_referentiel_de_demo_appartient_a_une_agence(self):
        seed()
        for modele in REFERENTIELS:
            with self.subTest(modele=modele.__name__):
                self.assertFalse(modele.objects.filter(organisation__isnull=True).exists())

    def test_chaque_agence_de_demo_a_son_propre_exemplaire(self):
        seed()
        agences = Organisation.objects.count()
        self.assertEqual(agences, 2)
        for modele in REFERENTIELS:
            with self.subTest(modele=modele.__name__):
                par_agence = {a.pk: modele.objects.filter(organisation=a).count() for a in Organisation.objects.all()}
                self.assertEqual(len(set(par_agence.values())), 1, par_agence)
                self.assertTrue(all(nombre > 0 for nombre in par_agence.values()))

    def test_la_graine_se_rejoue_sans_rien_ajouter(self):
        seed()
        avant = _comptes_de_chaque_referentiel()
        seed()
        self.assertEqual(_comptes_de_chaque_referentiel(), avant)

    def test_la_graine_sur_une_base_deja_eclatee_par_agence(self):
        """Le cas du déploiement : l'ancienne graine avait laissé un exemplaire commun, la reprise l'a copié pour chaque agence."""
        seed()
        agences = list(Organisation.objects.all())
        for modele in REFERENTIELS:  # état d'une base migrée : l'exemplaire commun (sans agence) puis un par agence
            for fiche in list(modele.objects.all()):
                fiche.pk, fiche.organisation = None, None
                fiche.save()
        avant = _comptes_de_chaque_referentiel()
        seed()  # ne doit pas lever MultipleObjectsReturned
        for modele in REFERENTIELS:
            with self.subTest(modele=modele.__name__):
                for agence in agences:
                    self.assertTrue(modele.objects.filter(organisation=agence).exists())
        self.assertEqual(_comptes_de_chaque_referentiel(), avant)
