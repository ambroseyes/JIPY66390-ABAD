"""Interrogation en français à intentions BORNÉES (INV-14) : quatre questions comprises, calculées par les services métier, rien d'autre.

Aucune interprétation libre : la phrase est normalisée (sans accents ni ponctuation) puis rapprochée de mots-clés précis. Une phrase inconnue reçoit un refus
qui liste ce qui est compris. Le langage libre demanderait un fournisseur de modèle (ADR-0012) qui n'est pas configuré : ce mode guidé en est le repli
honnête, pas une imitation. Lecture seule ; une question n'est jamais un ordre (aucune relance, aucun envoi n'en découle). Périmètre d'agence.
"""
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import F
from django.urls import reverse

from core.graphe import normaliser
from core.scope import perimetre_de
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, RelanceLoyer
from md_locative.quittances import euros

LONGUEUR_MAX = 300
LIGNES_MAX = 20
ZERO = Decimal("0.00")
NUMERO = re.compile(r"\bn?\s*[°o]?\s*(\d{1,3})\b")


@dataclass(frozen=True)
class Intention:
    code: str
    exemple: str


INTENTIONS = (
    Intention("impayes", "Quels sont les loyers impayés ?"),
    Intention("solde_bail", "Quel est le solde du bail <référence> ?"),
    Intention("pourquoi_solde", "Pourquoi le solde du bail <référence> a-t-il changé ?"),
    Intention("relances", "Quelles relances sont à valider ?"),
)


@dataclass(frozen=True)
class LigneReponse:
    libelle: str
    url: str


@dataclass(frozen=True)
class Reponse:
    comprise: bool
    intention: str
    texte: str
    lignes: tuple = ()


def _refus(motif):
    exemples = " · ".join(intention.exemple for intention in INTENTIONS)
    return Reponse(False, "", f"{motif} Questions comprises : {exemples}")


def _bail_nomme(user, phrase):
    """Le bail de l'agence dont la référence figure dans la phrase (le plus long gagne) ; None s'il n'y en a aucun."""
    baux = sorted(FICHE_CONTRAT_BAIL_locat.objects.filter(perimetre_de(user).q), key=lambda bail: -len(bail.designation))
    return next((bail for bail in baux if normaliser(bail.designation) and normaliser(bail.designation) in phrase), None)


def _non_soldees(user, aujourd_hui, bail=None):
    echeances = EcheanceLoyer.objects.filter(perimetre_de(user).q, montant_regle__lt=F("montant")).select_related("bail").order_by("date_echeance", "pk")
    return list(echeances.filter(bail=bail) if bail is not None else echeances.filter(date_echeance__lt=aujourd_hui))


def _ligne(e):
    return LigneReponse(f"Bail {e.bail.designation}, échéance n°{e.numero} du {e.date_echeance:%d/%m/%Y} : reste {euros(e.reste_a_payer)}",
                        reverse("solde_loyer", args=[e.pk]))


def _impayes(user, aujourd_hui):
    echeances = _non_soldees(user, aujourd_hui)
    total = sum((e.reste_a_payer for e in echeances), ZERO)
    if not echeances:
        return Reponse(True, "impayes", "Aucun loyer impayé à ce jour.")
    return Reponse(True, "impayes", f"{len(echeances)} loyer(s) impayé(s) pour un total de {euros(total)} (calculé sur le journal des règlements).",
                   tuple(_ligne(e) for e in echeances[:LIGNES_MAX]))


def _solde_du_bail(user, phrase, aujourd_hui, pourquoi):
    bail = _bail_nomme(user, phrase)
    if bail is None:
        return _refus("Je ne trouve aucun bail de votre agence dont la référence figure dans votre question.")
    ouvertes = _non_soldees(user, aujourd_hui, bail)
    if not ouvertes:
        return Reponse(True, "pourquoi_solde" if pourquoi else "solde_bail", f"Le bail {bail.designation} n'a aucune échéance non soldée.")
    numero = NUMERO.search(phrase.split("echeance", 1)[1]) if "echeance" in phrase else None
    if pourquoi and numero:
        ciblees = [e for e in ouvertes if e.numero == int(numero.group(1))]
        if not ciblees:
            return Reponse(False, "pourquoi_solde", f"Le bail {bail.designation} n'a pas d'échéance non soldée n°{numero.group(1)}.")
        ouvertes = ciblees
    total = sum((e.reste_a_payer for e in ouvertes), ZERO)
    intention = "pourquoi_solde" if pourquoi else "solde_bail"
    texte = f"Le bail {bail.designation} a {len(ouvertes)} échéance(s) non soldée(s) : reste à payer {euros(total)}."
    return Reponse(True, intention, texte + (" Ouvrez l'explication calculée ci-dessous." if pourquoi else ""),
                   tuple(_ligne(e) for e in ouvertes[:LIGNES_MAX]))


def _relances(user):
    brouillons = RelanceLoyer.objects.filter(perimetre_de(user).q, statut=RelanceLoyer.STATUT_BROUILLON, invalidee_le__isnull=True,
                                             validee_le__isnull=True).count()
    texte = f"{brouillons} brouillon(s) de relance à relire. Rien n'est envoyé tant qu'une personne ne les a pas relus et confirmés."
    return Reponse(True, "relances", texte, (LigneReponse("Ouvrir les relances", reverse("liste_relances")),) if brouillons else ())


def repondre(user, question, aujourd_hui: date) -> Reponse:
    """Réponse à `question` pour l'agence de `user` ; `comprise` est faux (et le texte liste les questions possibles) si aucune intention ne correspond."""
    phrase = normaliser(question)
    if not phrase or len(question) > LONGUEUR_MAX:
        return _refus("Posez une question courte (300 caractères au plus).")
    if "relance" in phrase and ("valider" in phrase or "relire" in phrase or "relues" in phrase) and "envoi" not in phrase:
        return _relances(user)
    if "pourquoi" in phrase and "solde" in phrase:
        return _solde_du_bail(user, phrase, aujourd_hui, pourquoi=True)
    if "solde" in phrase and "bail" in phrase:
        return _solde_du_bail(user, phrase, aujourd_hui, pourquoi=False)
    if "impaye" in phrase or "arriere" in phrase or "pas paye" in phrase:
        return _impayes(user, aujourd_hui)
    return _refus("Je ne sais pas répondre à cette question.")
