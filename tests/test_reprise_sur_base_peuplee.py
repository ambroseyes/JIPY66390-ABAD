"""IAM-3 / B / D-IAM-8 : la reprise des données est jouée sur une base PEUPLÉE, de bout en bout par les vraies migrations.

On revient avant les colonnes d'agence, on insère des fiches avec les modèles de l'ANCIEN schéma (deux agences, un type de travaux et un bien cités par les deux,
deux biens qui ne diffèrent que par la casse), puis on migre en avant. Les tests unitaires de `core.rattachement` ne prouvent pas cela : ils partent du schéma final.
"""
from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from tests.factories import make_old

MARQUE = "reprise-peuplee"
PREMIERES_MIGRATIONS_D_AGENCE = [
    ("core", "0011_reprise_agence_des_fiches"), ("md_GED", "0007_agence_de_la_fiche"), ("md_conformite", "0005_agence_de_la_fiche"),
    ("md_cptable", "0010_agence_de_la_fiche"), ("md_etat_lieu", "0002_agence_de_la_fiche"), ("md_extranet", "0004_agence_de_la_fiche"),
    ("md_finance", "0007_agence_de_la_fiche"), ("md_locative", "0010_agence_de_la_fiche"), ("md_reg", "0006_agence_de_la_fiche"),
    ("md_travaux", "0007_agence_de_la_fiche"),
]


def avant(chargeur, cle):
    """La migration précédente de la même application."""
    return next(parent.key for parent in chargeur.graph.node_map[cle].parents if parent.key[0] == cle[0])


class RepriseSurBasePeupleeTests(TransactionTestCase):
    def _fixture_teardown(self):
        pass        # le nettoyage d'un TransactionTestCase viderait aussi la piste d'audit, protégée en ajout seul (voir test_loan_amounts.py)

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        from core.models import Organisation
        from md_locative.models import FICHE_BIEN_LOCATIVE_locat, FICHE_LOCATION_locat, TYPE_BAIL
        from md_travaux.models import FICHE_TYPE_TRAVAUX
        User.objects.filter(username__startswith=MARQUE).delete()       # emporte les fiches et les adhésions
        for modele, champ in ((FICHE_BIEN_LOCATIVE_locat, "designation"), (TYPE_BAIL, "designation"), (FICHE_TYPE_TRAVAUX, "designation"), (FICHE_LOCATION_locat, "name")):
            modele._base_manager.filter(**{f"{champ}__startswith": MARQUE}).delete()
        Organisation.objects.filter(nom__startswith=MARQUE).delete()

    def _peupler_l_ancien_schema(self, ancien):
        utilisateur, organisation = ancien.get_model("auth", "User"), ancien.get_model("core", "Organisation")
        membre = ancien.get_model("core", "Membre")
        agence_a, agence_b = (make_old(ancien, organisation, None, nom=f"{MARQUE}-{n}") for n in "AB")
        alice, bob = (utilisateur.objects.create(username=f"{MARQUE}-{n}", password="!") for n in ("alice", "bob"))   # noqa: S106 - marqueur Django, pas un secret
        membre.objects.create(user=alice, organisation=agence_a, role="gerant")
        membre.objects.create(user=bob, organisation=agence_b, role="gerant")
        bien, type_, lieu = (make_old(ancien, ancien.get_model(app, nom), alice, **{champ: f"{MARQUE}-{etiquette}"})
                             for app, nom, champ, etiquette in (("md_locative", "FICHE_BIEN_LOCATIVE_locat", "designation", "Villa"),
                                                                ("md_travaux", "FICHE_TYPE_TRAVAUX", "designation", "Plomberie"),
                                                                ("md_locative", "FICHE_LOCATION_locat", "name", "Cave")))
        jumeau = make_old(ancien, ancien.get_model("md_locative", "FICHE_BIEN_LOCATIVE_locat"), alice, designation=f"{MARQUE}-VILLA")
        make_old(ancien, ancien.get_model("md_locative", "TYPE_BAIL"), alice, designation=f"{MARQUE}-Inutilisé")
        dossier = ancien.get_model("md_travaux", "FICHE_DOSSIER_TRAVAUX")
        fiches = [make_old(ancien, dossier, auteur, type_travaux=type_, location=lieu, bien=cite, reference_travaux=f"{MARQUE}-{n}", designation=f"{MARQUE}-{n}")
                  for n, (auteur, cite) in enumerate(((alice, bien), (alice, jumeau), (bob, bien)))]
        return [fiche.pk for fiche in fiches]

    def test_the_whole_backfill_on_a_populated_database(self):
        executor = MigrationExecutor(connection)
        cibles = [avant(executor.loader, cle) for cle in PREMIERES_MIGRATIONS_D_AGENCE]
        executor.migrate(cibles)
        pks = self._peupler_l_ancien_schema(executor.loader.project_state(cibles).apps)

        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

        from md_locative.models import FICHE_BIEN_LOCATIVE_locat, TYPE_BAIL
        from md_travaux.models import FICHE_DOSSIER_TRAVAUX
        dossiers = {d.pk: d for d in FICHE_DOSSIER_TRAVAUX.objects.filter(pk__in=pks).select_related("organisation", "type_travaux", "location", "bien")}
        d_alice_1, d_alice_2, d_bob = (dossiers[pk] for pk in pks)
        self.assertEqual(len(dossiers), 3)                                                       # aucune fiche perdue
        agence_a, agence_b = d_alice_1.organisation, d_bob.organisation
        self.assertEqual((agence_a.nom, agence_b.nom), (f"{MARQUE}-A", f"{MARQUE}-B"))        # core.0011 : l'agence de l'auteur
        self.assertEqual(d_alice_2.organisation, agence_a)
        # Un type et un lieu cités par deux agences : une copie chacune, même libellé.
        self.assertEqual((d_alice_1.type_travaux.organisation, d_bob.type_travaux.organisation), (agence_a, agence_b))
        self.assertEqual((d_alice_1.location.organisation, d_bob.location.organisation), (agence_a, agence_b))
        self.assertEqual(d_alice_1.type_travaux_id, d_alice_2.type_travaux_id)                  # même agence : même copie
        self.assertEqual({d_alice_1.type_travaux.designation, d_bob.type_travaux.designation}, {f"{MARQUE}-Plomberie"})
        # Deux biens de même nom à la casse près, dans une même agence : fusionnés ; le bien partagé avec l'autre agence est éclaté.
        self.assertEqual(d_alice_1.bien_id, d_alice_2.bien_id)
        self.assertEqual((d_alice_1.bien.organisation, d_bob.bien.organisation), (agence_a, agence_b))
        self.assertEqual(FICHE_BIEN_LOCATIVE_locat.objects.filter(designation__istartswith=MARQUE).count(), 2)       # Alpha, Bravo ; plus aucun orphelin
        # Un type de bail que personne ne cite : intact, sans agence.
        (inutilise,) = TYPE_BAIL.objects.filter(designation=f"{MARQUE}-Inutilisé")
        self.assertIsNone(inutilise.organisation)
