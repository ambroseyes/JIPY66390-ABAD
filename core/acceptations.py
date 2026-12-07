"""Acceptation d'un document juridique : le service transactionnel partagé (inscription, nouvelle version, souscription).

Une acceptation n'est enregistrée que pour une version PUBLIÉE, dont la date d'entrée en vigueur est atteinte, qui exige une acceptation, qui est
encore LA version applicable de son type et de sa langue, et dont l'empreinte présentée est celle du texte publié. Tout est recalculé dans la
transaction, sur la ligne du document verrouillée : une publication concurrente entre l'affichage et l'envoi est vue (« obsolète »). Rejouée,
l'acceptation renvoie la preuve existante sans toucher à sa date. Aucune exception ne laisse de preuve à moitié écrite.
"""
import hmac

from django.db import transaction
from django.utils import timezone

from core.journalisation import identifiant_courant
from core.models import AcceptationJuridique, DocumentJuridique


class AcceptationRefusee(Exception):  # noqa: N818 - nom du domaine, utilisé partout (refus métier, pas une « erreur » technique)
    """L'acceptation est refusée ; `code` dit pourquoi (jamais la valeur reçue)."""

    CODES = ("inconnue", "non_publiee", "archivee", "non_effective", "non_requise", "obsolete", "empreinte")

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def enregistrer_acceptation(utilisateur, version_id, empreinte_presentee, contexte, client=None) -> AcceptationJuridique:
    with transaction.atomic():
        document = DocumentJuridique.objects.select_for_update().filter(pk=version_id).first()
        if document is None:
            raise AcceptationRefusee("inconnue")
        if document.statut == DocumentJuridique.ARCHIVE:
            raise AcceptationRefusee("archivee")
        if document.statut != DocumentJuridique.PUBLIE:
            raise AcceptationRefusee("non_publiee")
        maintenant = timezone.now()
        if document.en_vigueur_le > maintenant:
            raise AcceptationRefusee("non_effective")
        if not document.requiert_acceptation:
            raise AcceptationRefusee("non_requise")
        applicable = DocumentJuridique.en_vigueur(document.type, document.langue, maintenant=maintenant)
        if applicable is None or applicable.pk != document.pk:
            raise AcceptationRefusee("obsolete")
        if not empreinte_presentee or not hmac.compare_digest(str(empreinte_presentee), document.empreinte):
            raise AcceptationRefusee("empreinte")
        existante = AcceptationJuridique.objects.filter(identifiant_utilisateur=utilisateur.pk, document=document, client=client).first()
        if existante is not None:
            return existante
        return AcceptationJuridique.objects.create(
            utilisateur=utilisateur, identifiant_utilisateur=utilisateur.pk, document=document, empreinte_acceptee=document.empreinte,
            acceptee_le=maintenant, contexte=contexte, identifiant_de_requete=identifiant_courant()[:64], client=client)
