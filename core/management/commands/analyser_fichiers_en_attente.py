"""Relance l'analyse antivirale des fichiers « en attente » (SEC-12) : validé si propre, refusé si infecté, inchangé si le moteur ne répond pas.

Sans moteur configuré, ne fait rien (aucun fichier n'est validé sans analyse). Affiche des nombres, jamais de nom de fichier.
"""
from django.core.management.base import BaseCommand

from core import antivirus
from core.antivirus import Verdict


class Command(BaseCommand):
    help = "Ré-analyse les fichiers en attente avec le moteur antivirus configuré."

    def handle(self, *args, **options):
        if not antivirus.moteur_actif():
            self.stdout.write("Aucun moteur antivirus configuré : rien n'est analysé, les fichiers en attente restent en attente.")
            return
        from md_etat_lieu.models import PhotoEtatDesLieux
        from md_GED.models import FICHE_DOCUMENT
        from md_locative.models import DepotBail
        bilan = {antivirus.VALIDE: 0, antivirus.REFUSE: 0, "inchange": 0, "illisible": 0}
        for modele in (FICHE_DOCUMENT, DepotBail, PhotoEtatDesLieux):
            for objet in modele.objects.filter(statut_controle=antivirus.EN_ATTENTE).exclude(fichier=""):
                try:
                    with objet.fichier.open("rb") as flux:
                        verdict = antivirus.analyser(flux)
                except OSError:
                    bilan["illisible"] += 1               # fichier absent ou illisible : à traiter par l'exploitation, jamais « inchangé » en silence
                    continue
                if verdict == Verdict.PROPRE:
                    nouveau = antivirus.VALIDE
                elif verdict == Verdict.INFECTE:
                    nouveau = antivirus.REFUSE
                else:
                    bilan["inchange"] += 1
                    continue
                modele.objects.filter(pk=objet.pk).update(statut_controle=nouveau)
                bilan[nouveau] += 1
        self.stdout.write(f"Validés : {bilan[antivirus.VALIDE]} ; refusés : {bilan[antivirus.REFUSE]} ; inchangés : {bilan['inchange']} ; illisibles : {bilan['illisible']}.")
