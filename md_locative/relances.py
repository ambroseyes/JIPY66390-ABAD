"""Relances de loyers impayés : règles d'éligibilité, rédaction du brouillon, PDF et envoi par e-mail.

Rien ici ne fabrique d'acte juridique : deux niveaux de rappel poli, jamais de mise en demeure, d'huissier ni de
poursuite. Le texte est un brouillon relu et modifié par une personne avant tout envoi.
"""
import re
import smtplib

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import BadHeaderError, EmailMessage
from django.core.validators import validate_email
from django.utils.text import slugify

from md_locative.models import EcheanceLoyer
from md_locative.quittances import MOIS, Contenu, euros, nettoyer

DELAI_SECOND_RAPPEL_JOURS = 7
NIVEAUX = (1, 2)
OBJET_MAX = 200
CORPS_MAX = 4000
SIGNATAIRE_PAR_DEFAUT = "La gestion locative"
MENTION_BROUILLON = "Brouillon généré à titre indicatif : son contenu n'a pas été validé juridiquement."
MOTS_JURIDIQUES_INTERDITS = ("mise en demeure", "huissier", "commandement", "poursuite", "contentieux", "tribunal",
                             "expulsion", "résiliation", "clause résolutoire")
_CONTROLE = re.compile(r"[\x00-\x1f\x7f]+")


class RelanceImpossibleError(Exception):
    """Aucune relance de ce niveau ne peut être créée pour ce loyer (le message explique pourquoi)."""


MESSAGE_VALIDATION_REQUISE = ("Cette relance a été proposée automatiquement : une personne doit la relire et la valider "
                              "avant de pouvoir la marquer envoyée ou l'envoyer.")


class RelanceNonValideeError(Exception):
    """Une proposition automatique ne part pas tant qu'une personne ne l'a pas validée."""


class RelanceEnvoiError(Exception):
    """L'envoi n'a pas eu lieu (le message est montrable à l'utilisateur : aucun détail technique)."""


def une_ligne(texte):
    """Texte sur une seule ligne, sans caractère de contrôle (un saut de ligne ne doit jamais atteindre un en-tête d'e-mail)."""
    return re.sub(r" {2,}", " ", _CONTROLE.sub(" ", str(texte))).strip()


def verifier(echeance, niveau, aujourd_hui, relances_par_niveau):
    """Les règles, sans requête : `relances_par_niveau` est le dictionnaire niveau -> relance déjà créée pour ce loyer."""
    if niveau not in NIVEAUX:
        raise RelanceImpossibleError("Niveau de relance inconnu.")
    if echeance.statut(aujourd_hui) != EcheanceLoyer.STATUT_EN_RETARD:
        raise RelanceImpossibleError("Ce loyer n'est pas en retard : aucune relance n'est possible.")
    if niveau in relances_par_niveau:
        raise RelanceImpossibleError(f"La relance {niveau} existe déjà pour ce loyer.")
    if niveau == 2:
        premier = relances_par_niveau.get(1)
        if premier is None:
            raise RelanceImpossibleError("Le second rappel suppose un premier rappel : créez et envoyez d'abord le premier.")
        if premier.statut != "envoyee":
            raise RelanceImpossibleError("Le premier rappel doit d'abord être envoyé.")
        ecart = (aujourd_hui - premier.date_envoi).days
        if ecart < DELAI_SECOND_RAPPEL_JOURS:
            raise RelanceImpossibleError(
                f"Le second rappel est possible {DELAI_SECOND_RAPPEL_JOURS} jours après l'envoi du premier "
                f"(envoyé il y a {ecart} jour{'s' if ecart > 1 else ''}).")


def eligibilite(echeance, niveau, aujourd_hui):
    """Lève `RelanceImpossibleError` si la relance de ce niveau ne peut pas être créée aujourd'hui."""
    verifier(echeance, niveau, aujourd_hui, {r.niveau: r for r in echeance.relances.all()})


def rediger_relance(echeance, niveau, aujourd_hui):
    """(objet, corps) du brouillon : un rappel poli, le reste à payer, la date du premier rappel pour le second."""
    bail = echeance.bail
    noms = [bail.locataire.name] if bail.locataire else []
    noms += [coloc.name for coloc in bail.colocataires.all()]
    destinataires = une_ligne(", ".join(noms)) or "Madame, Monsieur"
    mois = f"{MOIS[echeance.date_echeance.month - 1]} {echeance.date_echeance.year}"
    adresse = une_ligne(bail.adresse_du_bien) or "(adresse non renseignée)"
    signataire = une_ligne(bail.proprietaire.name) if bail.proprietaire else SIGNATAIRE_PAR_DEFAUT
    reste = euros(echeance.reste_a_payer)
    echeance_le = f"{echeance.date_echeance:%d/%m/%Y}"
    reference = une_ligne(bail.designation)
    if niveau == 2:
        premier = echeance.relances.filter(niveau=1).first()
        date_premier = f"{premier.date_envoi:%d/%m/%Y}" if premier and premier.date_envoi else "précédent"
        objet = f"Second rappel de loyer impayé - {mois} - bail {reference}"
        corps = (
            f"Madame, Monsieur {destinataires},\n\n"
            f"Malgré notre rappel du {date_premier}, le loyer du mois de {mois} concernant le logement situé {adresse}, "
            f"échu le {echeance_le}, reste impayé à hauteur de {reste} au {aujourd_hui:%d/%m/%Y}.\n\n"
            "Nous vous prions de bien vouloir procéder au règlement sans nouveau délai, ou de nous contacter afin "
            "d'examiner ensemble une solution.\n\n"
            "Si vous avez effectué ce règlement entre-temps, merci de ne pas tenir compte de ce message.\n\n"
            f"Cordialement,\n{signataire}")
    else:
        objet = f"Rappel de loyer impayé - {mois} - bail {reference}"
        corps = (
            f"Madame, Monsieur {destinataires},\n\n"
            f"Sauf erreur de notre part, le loyer du mois de {mois} concernant le logement situé {adresse}, "
            f"échu le {echeance_le}, n'a pas été réglé en totalité : il reste {reste} au {aujourd_hui:%d/%m/%Y}.\n\n"
            "Nous vous remercions de bien vouloir régulariser cette situation dans les meilleurs délais.\n\n"
            "Si vous avez effectué ce règlement entre-temps, merci de ne pas tenir compte de ce message et de nous en "
            "excuser.\n\n"
            f"Cordialement,\n{signataire}")
    return objet[:OBJET_MAX], corps


def contenu_pdf_relance(relance):
    """La relance sous forme de `Contenu` (le même moteur de PDF que les quittances)."""
    blocs = [("gras", nettoyer(relance.objet)), ("espace", "")]
    for ligne in relance.corps.split("\n"):
        blocs.append(("normal", nettoyer(ligne)) if ligne.strip() else ("espace", ""))
    blocs += [("espace", ""), ("petit", MENTION_BROUILLON)]
    echeance = relance.echeance
    nom = f"relance-{slugify(echeance.bail.designation) or 'bail'}-{echeance.date_echeance:%Y-%m}-n{relance.niveau}.pdf"
    return Contenu(blocs=tuple(blocs), nom_fichier=nom, titre_document=nettoyer(f"Relance de loyer {relance.niveau}"))


def envoyer_par_email(relance):
    """Envoie la relance au locataire principal ; `RelanceEnvoiError` (message sans détail technique) si elle ne part pas."""
    locataire = relance.echeance.bail.locataire
    destinataire = (locataire.email if locataire else "") or ""
    try:
        validate_email(destinataire.strip())
    except ValidationError:
        raise RelanceEnvoiError("Le locataire n'a pas d'adresse e-mail utilisable.") from None
    message = EmailMessage(subject=relance.objet, body=relance.corps, from_email=settings.DEFAULT_FROM_EMAIL,
                           to=[destinataire.strip()])
    try:
        message.send(fail_silently=False)
    except (BadHeaderError, smtplib.SMTPException, OSError) as erreur:
        raise RelanceEnvoiError("La relance n'a pas pu être envoyée : réessayez plus tard ou envoyez-la à la main.") from erreur
