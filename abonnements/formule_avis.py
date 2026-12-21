"""Information de l'utilisateur après un changement de formule : un e-mail récapitulatif (le mécanisme du projet : `django.core.mail`). Un échec d'envoi est journalisé, jamais bloquant."""
import logging

from django.core.mail import send_mail

journal = logging.getLogger(__name__)


def _lignes(changement) -> list[str]:
    cible = changement.plan_cible
    lignes = [f"Votre formule passe à « {cible.nom} », effective le {changement.effectif_le:%d/%m/%Y}."]
    if changement.transition:
        lignes.append("Votre formule actuelle reste en vigueur jusqu'à cette date (période de transition). Aucune donnée n'est supprimée.")
    if changement.depassements:
        details = ", ".join(f"{d['ressource']} : {d['consommation']} pour {d['limite']} autorisés" for d in changement.depassements)
        lignes.append(f"Au-delà de la limite ({details}), vos données restent lisibles mais les créations seront bloquées.")
    if changement.fonctionnalites_desactivees:
        lignes.append("Fonctionnalités qui ne seront plus disponibles : " + ", ".join(changement.fonctionnalites_desactivees) + ".")
    if changement.reglement == "a_regler":
        lignes.append(f"Montant calculé : {changement.frais} € À RÉGLER. Aucun paiement n'a été effectué ni débité par cette opération.")
    else:
        lignes.append("Aucun frais n'est dû pour ce changement.")
    return lignes


def notifier(changement, auteur) -> None:
    if auteur is None or not getattr(auteur, "email", ""):
        return
    try:
        send_mail("Changement de formule enregistré", "\n".join(_lignes(changement)), None, [auteur.email])
    except Exception:  # noqa: BLE001 - l'envoi d'un e-mail ne doit jamais défaire un changement déjà enregistré
        journal.exception("avis de changement de formule non envoyé")
