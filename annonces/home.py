"""Calcul de ce que l'accueil affiche, à partir des seules données du compte connecté.

Rien n'est inventé : chaque ligne vient d'une donnée réelle, et la phrase rassurante
n'apparaît que si aucune échéance n'est en retard ni proche.
"""
import logging
from dataclasses import dataclass
from datetime import date, timedelta

from django.db import DatabaseError
from django.db.models import F, Min
from django.urls import reverse

from annonces.encaissements import encaissements_par_mois
from annonces.indicateurs import construire_indicateurs
from annonces.premiers_pas import PremiersPas, premiers_pas
from core.autorisation import peut, role_et_permissions
from core.catalogue import DONNEES_ECRIRE, DONNEES_LIRE, EQUIPE_GERER, FINANCE_CONSULTER
from core.models import Role
from core.scope import perimetre_de
from md_conformite.models import EcheanceConformite
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat, RelanceLoyer
from md_reg.models import FICHE_PROJET_MANDAT
from profils.completude import progression
from profils.valeurs import lire_valeurs
from md_travaux.models import FICHE_DOSSIER_TRAVAUX

logger = logging.getLogger(__name__)

HORIZON_JOURS = 30
DOCUMENTS_RECENTS_MAX = 5

ETAT_VIDE = "vide"
ETAT_ATTENTION = "attention"
ETAT_CALME = "calme"
ETAT_NEUTRE = "neutre"


@dataclass(frozen=True)
class Ligne:
    texte: str
    detail: str
    url: str
    action: str


@dataclass(frozen=True)
class Profil:
    """Ce que le rôle du compte connecté lui permet réellement (calculé par `peut`, jamais déduit du nom du rôle)."""
    role_libelle: str
    peut_lire: bool
    peut_ecrire: bool
    peut_gerer_equipe: bool

    @property
    def lecture_seule(self):
        return self.peut_lire and not self.peut_ecrire


PROFIL_SANS_DROIT = Profil("", False, False, False)


@dataclass(frozen=True)
class Accueil:
    prenom: str
    urgentes: tuple
    a_preparer: tuple
    suivis: int
    documents_recents: tuple
    a_des_donnees: bool
    indicateurs: tuple = ()
    indicateurs_disponibles: bool = True
    encaissements: tuple = ()
    profil: Profil = PROFIL_SANS_DROIT
    premiers_pas: PremiersPas | None = None     # seulement quand le compte n'a encore rien enregistré

    @property
    def etat(self):
        if not self.a_des_donnees:
            return ETAT_VIDE
        if self.urgentes or self.a_preparer:
            return ETAT_ATTENTION
        return ETAT_CALME if self.suivis > 0 else ETAT_NEUTRE


def _pluriel(n, singulier, pluriel):
    return f"{n} {singulier if n == 1 else pluriel}"


def _jours(n):
    return f"{n} jour" if n == 1 else f"{n} jours"


def _mandats(user, today, horizon):
    mandats = FICHE_PROJET_MANDAT.objects.filter(perimetre_de(user).q, is_mandat=True)
    url = reverse("liste_mandat")
    urgentes, a_preparer = [], []

    expires = mandats.filter(date_fin__lt=today)
    n = expires.count()
    if n:
        plus_ancien = expires.aggregate(d=Min("date_fin"))["d"]
        urgentes.append(Ligne(
            _pluriel(n, "mandat expiré", "mandats expirés"),
            f"Le plus ancien a expiré il y a {_jours((today - plus_ancien).days)}.",
            url, "Voir les mandats"))

    proches = mandats.filter(date_fin__gte=today, date_fin__lte=horizon)
    n = proches.count()
    if n:
        prochain = proches.aggregate(d=Min("date_fin"))["d"]
        a_preparer.append(Ligne(
            _pluriel(n, "mandat arrive à échéance", "mandats arrivent à échéance") + f" d'ici {HORIZON_JOURS} jours",
            f"Le prochain se termine le {prochain:%d/%m/%Y}.", url, "Voir les mandats"))
    return urgentes, a_preparer, mandats.count()


def _echeances_de_pret(user, today, horizon):
    if not peut(user, FINANCE_CONSULTER):      # SEC-04 : pas de droit financier, pas d'alerte financière (on garde seulement le décompte des prêts suivis)
        return [], [], FICHE_PRET_IMMOBILIER.objects.filter(perimetre_de(user).q).count()
    echeances = FICHE_ECHEANCE.objects.filter(perimetre_de(user).via("pret_immo"), is_regle=False)
    url = reverse("list_prets")
    urgentes, a_preparer = [], []

    en_retard = echeances.filter(date_echeance__lt=today)
    n = en_retard.count()
    if n:
        plus_ancienne = en_retard.aggregate(d=Min("date_echeance"))["d"]
        urgentes.append(Ligne(
            _pluriel(n, "échéance de prêt non réglée", "échéances de prêt non réglées"),
            f"La plus ancienne date de {_jours((today - plus_ancienne).days)}.", url, "Voir les prêts"))

    proches = echeances.filter(date_echeance__gte=today, date_echeance__lte=horizon)
    n = proches.count()
    if n:
        prochaine = proches.aggregate(d=Min("date_echeance"))["d"]
        a_preparer.append(Ligne(
            _pluriel(n, "échéance de prêt à régler", "échéances de prêt à régler") + f" d'ici {HORIZON_JOURS} jours",
            f"La prochaine est le {prochaine:%d/%m/%Y}.", url, "Voir les prêts"))
    return urgentes, a_preparer, FICHE_PRET_IMMOBILIER.objects.filter(perimetre_de(user).q).count()


def _loyers(user, today, horizon):
    """Loyers impayés (échéance passée, règlement nul ou partiel) et loyers à encaisser d'ici l'horizon."""
    perimetre = perimetre_de(user)
    if not peut(user, FINANCE_CONSULTER):      # SEC-04 : idem pour les loyers (impayés, relances à valider, loyers à encaisser)
        return [], [], FICHE_CONTRAT_BAIL_locat.objects.filter(perimetre.q).count()
    non_regles = EcheanceLoyer.objects.filter(perimetre.q, montant_regle__lt=F("montant"))
    url = reverse("liste_baux")
    urgentes, a_preparer = [], []

    en_retard = non_regles.filter(date_echeance__lt=today)
    n = en_retard.count()
    if n:
        plus_ancien = en_retard.aggregate(d=Min("date_echeance"))["d"]
        urgentes.append(Ligne(
            _pluriel(n, "loyer impayé", "loyers impayés"),
            f"Le plus ancien date de {_jours((today - plus_ancien).days)}.", reverse("liste_relances"), "Préparer les relances"))

    # Phase 7 : propositions automatiques de relance qu'aucune personne n'a encore relues (et dont le loyer est toujours en retard).
    n = RelanceLoyer.objects.filter(perimetre.q, 
        statut=RelanceLoyer.STATUT_BROUILLON, proposee_automatiquement=True, validee_le__isnull=True, invalidee_le__isnull=True,
        echeance__date_echeance__lt=today, echeance__montant_regle__lt=F("echeance__montant")).count()
    if n:
        a_preparer.append(Ligne(
            _pluriel(n, "relance proposée automatiquement à valider", "relances proposées automatiquement à valider"),
            "Rien n'est envoyé tant qu'une personne ne les a pas relues et validées." if n > 1
            else "Rien n'est envoyé tant qu'une personne ne l'a pas relue et validée.",
            reverse("liste_relances"), "Relire et valider"))

    proches = non_regles.filter(date_echeance__gte=today, date_echeance__lte=horizon)
    n = proches.count()
    if n:
        prochain = proches.aggregate(d=Min("date_echeance"))["d"]
        a_preparer.append(Ligne(
            _pluriel(n, "loyer à encaisser", "loyers à encaisser") + f" d'ici {HORIZON_JOURS} jours",
            f"Le prochain est dû le {prochain:%d/%m/%Y}.", url, "Voir les baux"))
    return urgentes, a_preparer, FICHE_CONTRAT_BAIL_locat.objects.filter(perimetre.q).count()


def _travaux(user, today, horizon):
    en_cours = FICHE_DOSSIER_TRAVAUX.objects.filter(perimetre_de(user).q, fin_travaux=False).exclude(statut="terminee")
    url = reverse("liste_dossier_travaux")
    urgentes, a_preparer = [], []

    en_retard = en_cours.filter(date_fin__lt=today)
    n = en_retard.count()
    if n:
        plus_ancien = en_retard.aggregate(d=Min("date_fin"))["d"]
        urgentes.append(Ligne(
            _pluriel(n, "dossier de travaux en retard", "dossiers de travaux en retard"),
            f"Le plus ancien devait se terminer il y a {_jours((today - plus_ancien).days)}.", url, "Voir les travaux"))

    proches = en_cours.filter(date_fin__gte=today, date_fin__lte=horizon)
    n = proches.count()
    if n:
        prochain = proches.aggregate(d=Min("date_fin"))["d"]
        a_preparer.append(Ligne(
            _pluriel(n, "dossier de travaux à terminer", "dossiers de travaux à terminer") + f" d'ici {HORIZON_JOURS} jours",
            f"Le prochain est prévu le {prochain:%d/%m/%Y}.", url, "Voir les travaux"))
    return urgentes, a_preparer, en_cours.count()


def _conformite(user, today, horizon):
    """Échéances de conformité SAISIES et encore à faire : en retard (échéance passée) ou à faire d'ici l'horizon.

    Fail-closed : aucun texte ne dit qu'une obligation est remplie ; seules les échéances saisies à la main sont comptées.
    """
    a_faire = EcheanceConformite.objects.filter(perimetre_de(user).q, statut=EcheanceConformite.A_FAIRE)
    url = reverse("liste_echeances_conformite")
    urgentes, a_preparer = [], []

    en_retard = a_faire.filter(date_echeance__lt=today)
    n = en_retard.count()
    if n:
        plus_ancienne = en_retard.aggregate(d=Min("date_echeance"))["d"]
        urgentes.append(Ligne(
            _pluriel(n, "échéance de conformité en retard", "échéances de conformité en retard"),
            f"La plus ancienne date de {_jours((today - plus_ancienne).days)}.", url, "Voir les échéances"))

    proches = a_faire.filter(date_echeance__gte=today, date_echeance__lte=horizon)
    n = proches.count()
    if n:
        prochaine = proches.aggregate(d=Min("date_echeance"))["d"]
        a_preparer.append(Ligne(
            _pluriel(n, "échéance de conformité à faire", "échéances de conformité à faire") + f" d'ici {HORIZON_JOURS} jours",
            f"La prochaine est le {prochaine:%d/%m/%Y}.", url, "Voir les échéances"))
    return urgentes, a_preparer, a_faire.count()


def _indicateurs_ou_rien(user, today):
    """(indicateurs, encaissements par mois, disponibles). L'aperçu chiffré est secondaire : une panne de LECTURE en base ne doit pas priver l'accueil de ses actions urgentes.

    Seule une erreur de base est absorbée, et jamais en silence (journal + message visible) ; toute autre exception est un défaut de programmation et remonte.
    """
    try:
        indicateurs = construire_indicateurs(user, today)   # vide sans droit de lecture : le droit est donc déjà contrôlé
        voit_les_encaissements = bool(indicateurs) and peut(user, FINANCE_CONSULTER)
        return indicateurs, (encaissements_par_mois(user, today, droit_de_lecture_verifie=True) if voit_les_encaissements else ()), True
    except DatabaseError:
        logger.exception("accueil : indicateurs indisponibles (erreur de base de données)")
        return (), (), False


def _profil(user):
    role, permissions = role_et_permissions(user)
    return Profil(role_libelle=Role(role).label if role in Role.values else "", peut_lire=DONNEES_LIRE in permissions,
                  peut_ecrire=DONNEES_ECRIRE in permissions, peut_gerer_equipe=EQUIPE_GERER in permissions)


def _premiers_pas(user, profil):
    """Étapes de démarrage selon le type de compte (profil progressif existant : `profils.valeurs` et `profils.completude`)."""
    return premiers_pas(lire_valeurs(user).get("type_utilisateur", ""), profil_complet=progression(user).complet,
                        peut_ecrire=profil.peut_ecrire, peut_gerer_equipe=profil.peut_gerer_equipe)


def construire_accueil(user, today=None):
    """Assemble l'accueil du compte `user` ; `today` permet de tester à une date donnée."""
    today = today or date.today()
    horizon = today + timedelta(days=HORIZON_JOURS)

    urgentes, a_preparer, suivis = [], [], 0
    for calcul in (_mandats, _echeances_de_pret, _loyers, _travaux, _conformite):
        u, p, n = calcul(user, today, horizon)
        urgentes += u
        a_preparer += p
        suivis += n

    documents = tuple(
        FICHE_DOCUMENT.objects.filter(perimetre_de(user).q).order_by("-id").values_list("name", flat=True)[:DOCUMENTS_RECENTS_MAX])
    perimetre = perimetre_de(user)
    a_des_donnees = bool(
        suivis or documents or FICHE_PROJET_MANDAT.objects.filter(perimetre.q).exists()
        or EcheanceConformite.objects.filter(perimetre.q).exists())

    indicateurs, encaissements, indicateurs_disponibles = _indicateurs_ou_rien(user, today)
    profil = _profil(user)

    return Accueil(
        prenom=(user.first_name or "").strip(),
        urgentes=tuple(urgentes),
        a_preparer=tuple(a_preparer),
        suivis=suivis,
        documents_recents=documents,
        a_des_donnees=a_des_donnees,
        indicateurs=indicateurs,
        indicateurs_disponibles=indicateurs_disponibles,
        encaissements=encaissements,
        profil=profil,
        premiers_pas=None if a_des_donnees else _premiers_pas(user, profil),
    )
