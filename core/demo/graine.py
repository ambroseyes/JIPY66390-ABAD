"""Orchestration du jeu de données de démo : comptes, agences, puis données de chaque module."""
import secrets

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from core.demo import comptabilite, gestion
from core.demo.outils import obtenir
from core.demo.personas import (
    ADMINISTRATEUR,
    AGENCE_PRINCIPALE,
    AGENCE_TEMOIN,
    COLLABORATEUR,
    DOMAINE,
    GERANT,
    GERANT_TEMOIN,
    PERSONAS,
)
from core.models import Membre, Organisation

LONGUEUR_MINIMALE_MOT_DE_PASSE_CHOISI = 12
OCTETS_ALEATOIRES_MOT_DE_PASSE = 12  # 16 caractères une fois encodés
INCHANGE = "(inchangé)"
CHOISI = "(DEMO_PASSWORD)"


def mot_de_passe_choisi(valeur):
    """Valide DEMO_PASSWORD. Vide ou blanc = non défini. Le message d'erreur ne répète jamais la valeur."""
    if not valeur.strip():
        return None
    if len(valeur) < LONGUEUR_MINIMALE_MOT_DE_PASSE_CHOISI:
        raise ValueError(f"DEMO_PASSWORD est trop court : {LONGUEUR_MINIMALE_MOT_DE_PASSE_CHOISI} caractères au minimum.")
    try:
        validate_password(valeur)
    except ValidationError as erreur:
        raise ValueError("DEMO_PASSWORD refusé : " + " ".join(erreur.messages)) from None
    return valeur


def _compte(persona, organisation, choisi):
    """Crée le compte s'il n'existe pas ; ne touche jamais à un compte existant ni à son mot de passe."""
    user_model = get_user_model()
    existant = user_model.objects.filter(email=persona.email).first()
    if existant is not None:
        obtenir(Membre, {"user": existant}, organisation=organisation, role=persona.role)
        return existant, INCHANGE
    mot_de_passe = choisi or secrets.token_urlsafe(OCTETS_ALEATOIRES_MOT_DE_PASSE)
    utilisateur = user_model(username=persona.email, email=persona.email, first_name=persona.prenom,
                             last_name=persona.nom)
    utilisateur.sans_agence_automatique = True  # l'agence est choisie ici : aucune agence vide n'est créée puis jetée
    utilisateur.set_password(mot_de_passe)
    utilisateur.save()
    Membre.objects.create(user=utilisateur, organisation=organisation, role=persona.role)
    return utilisateur, (CHOISI if choisi else mot_de_passe)


def _administrateur(choisi):
    user_model = get_user_model()
    email = ADMINISTRATEUR.email
    if user_model.objects.filter(email=email).exists():
        return INCHANGE
    mot_de_passe = choisi or secrets.token_urlsafe(OCTETS_ALEATOIRES_MOT_DE_PASSE)
    admin = user_model(username=email, email=email, first_name=ADMINISTRATEUR.prenom, last_name=ADMINISTRATEUR.nom,
                       is_staff=True, is_superuser=True)
    admin.sans_agence_automatique = True
    admin.set_password(mot_de_passe)
    admin.save()
    return CHOISI if choisi else mot_de_passe


def semer(*, ecrire, choisi=None, avec_admin=False):
    """Ajoute ce qui manque. Tout ou rien : une erreur n'en laisse pas la moitié."""
    with transaction.atomic():
        agences = {nom: obtenir(Organisation, {"nom": nom}) for nom in (AGENCE_PRINCIPALE, AGENCE_TEMOIN)}
        comptes, rapport = {}, []
        for persona in PERSONAS:
            utilisateur, secret = _compte(persona, agences[persona.agence], choisi)
            comptes[persona.identifiant] = utilisateur
            rapport.append((persona.email, persona.role, secret, persona.agence))
        if avec_admin:
            rapport.append((ADMINISTRATEUR.email, "administrateur", _administrateur(choisi), "(site d'administration)"))
        _donnees(comptes)
    _afficher(ecrire, rapport)


def _donnees(comptes):
    for responsable, collegue, etiquette, complet in (
            (comptes[GERANT.identifiant], comptes[COLLABORATEUR.identifiant], "agence principale", True),
            (comptes[GERANT_TEMOIN.identifiant], None, "agence témoin", False)):
        gens = gestion.proprietaires(responsable, gestion.PROPRIETAIRES if complet else gestion.PROPRIETAIRES_TEMOIN)
        locs = gestion.locataires(responsable, gestion.LOCATAIRES if complet else gestion.LOCATAIRES_TEMOIN)
        gestion.baux(responsable, locs, gens, complet)
        _, _, baux = gestion.lieux_et_biens(responsable)
        gestion.mandats(responsable, collegue, gens, baux, complet)
        gestion.documents(responsable, collegue, gens, etiquette, complet)
        gestion.travaux(responsable, gens, complet)
        gestion.espaces_proprietaires(responsable, complet)
        comptes_comptables = comptabilite.comptabilite(responsable, gens, complet)
        comptabilite.prets(responsable, gens, comptes_comptables, complet)


def _afficher(ecrire, rapport):
    ecrire("Plateforme de démonstration : données fictives ajoutées (rien n'est supprimé ni remplacé).")
    ecrire("")
    ecrire("COMPTE  RÔLE  MOT DE PASSE  AGENCE")
    for email, role, secret, agence in rapport:
        ecrire(f"{email}  {role}  {secret}  {agence}")
    ecrire("")
    ecrire(f"Les mots de passe générés ne sont affichés qu'une fois. Adresses sur le domaine réservé « {DOMAINE} ».")
    ecrire("Les e-mails (invitations) s'affichent dans la console du serveur : voir docs/DEMO.md.")
