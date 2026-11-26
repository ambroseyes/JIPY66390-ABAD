"""D2 : contrôle, en LECTURE SEULE, des taux (prêts, mandats), des honoraires et du montant des ordres de service avant leur conversion en décimal.

    python manage.py controler_valeurs_financieres

Dit combien de lignes sont lisibles et liste, par table, colonne et motif, les identifiants de celles qui ne le sont pas (jamais leurs valeurs :
un texte saisi au mauvais endroit peut être une donnée personnelle). Sort avec une erreur s'il y a une anomalie : les migrations de ces colonnes
refuseraient de s'appliquer. À lancer sur chaque base réelle avant de migrer ; corriger les lignes signalées depuis l'application.
"""
import logging

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection

from core.lecture_valeurs import Colonne, analyser, lire_montant_positif_ou_nul, lire_taux, resume_des_anomalies

logger = logging.getLogger(__name__)

CONTROLES = (
    ("Prêts immobiliers", "md_finance", "FICHE_PRET_IMMOBILIER", (Colonne("taux_interet", lire_taux, obligatoire=True),)),
    ("Informations complémentaires des mandats", "md_reg", "FICHE_AUTRE_INFOS",
     (Colonne("taux_ht", lire_taux), Colonne("taux_tva", lire_taux),
      Colonne("honoraire_ht_rech_locat", lire_montant_positif_ou_nul), Colonne("honoraire_ht_etat_lieu", lire_montant_positif_ou_nul))),
    ("Ordres de service", "md_travaux", "FICHE_ORDRE_SERVICE", (Colonne("montant_os", lire_montant_positif_ou_nul, obligatoire=True),)),
)


def lire_la_table(modele, colonnes):
    """(identifiant, valeurs…) de chaque ligne, par lecture SQL directe : fonctionne avant comme après la migration."""
    nom = connection.ops.quote_name
    champs = ", ".join(nom(modele._meta.get_field(c.nom).column) for c in colonnes)
    cle = nom(modele._meta.pk.column)
    with connection.cursor() as curseur:
        curseur.execute(f"SELECT {cle}, {champs} FROM {nom(modele._meta.db_table)} ORDER BY {cle}")   # noqa: S608 - noms issus des modèles
        return curseur.fetchall()


class Command(BaseCommand):
    """Commande d'administration : contrôle de lecture seule, aucune écriture."""

    help = "Contrôle (lecture seule) les taux, honoraires et montants avant leur conversion en décimal."

    def handle(self, *args, **options):
        en_anomalie = False
        for titre, application, nom_du_modele, colonnes in CONTROLES:
            modele = apps.get_model(application, nom_du_modele)
            try:
                analyse = analyser(lire_la_table(modele, colonnes), colonnes)
            except DatabaseError as erreur:
                logger.error("controler_valeurs_financieres : lecture impossible de %s (%s)", nom_du_modele, type(erreur).__name__)
                raise CommandError(f"Lecture impossible de la table « {titre} » : rien n'a été modifié. "
                                   "Vérifier que la base est accessible et que les migrations sont appliquées.") from None
            if analyse.anomalies:
                en_anomalie = True
                self.stdout.write(f"{titre} :\n{resume_des_anomalies(analyse)}")
            else:
                self.stdout.write(f"{titre} : {analyse.total} ligne(s) examinée(s), aucune anomalie.")
        if en_anomalie:
            raise CommandError("Anomalies à corriger depuis l'application avant la migration : les migrations de ces colonnes "
                               "refuseraient de s'appliquer. Rien n'a été modifié.")
        self.stdout.write("Aucune anomalie. Rien n'a été modifié.")
