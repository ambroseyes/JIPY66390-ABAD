"""Qualité des données : anomalies lues dans les fiches de l'agence, jamais supposées (PIG-2).

Chaque anomalie désigne la fiche en cause, sa gravité et la raison. Lecture seule. Bornée à l'agence (`core.scope`). Une requête par contrôle :
le coût ne dépend pas du nombre de fiches. Un doublon est un groupe de fiches proches (même nom normalisé), jamais une fusion : une personne décide.

Non contrôlé, faute de règle : « documents manquants » (aucune liste de pièces attendues n'existe), budgets (aucun budget n'est enregistré).
Non contrôlé car la base l'interdit déjà : un bail qui finit avant son début (`bail_fin_apres_debut`).
"""
import datetime
from dataclasses import dataclass

from django.db.models import F, Q

from core.graphe import _est_connecte, biens_visibles, normaliser
from core.scope import utilisateurs_du_perimetre
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import FICHE_CONTRAT_BAIL_locat, FICHE_PROPRIETAIRE_locat
from md_reg.models import FICHE_PROJET_MANDAT
from md_travaux.models import FICHE_DOSSIER_TRAVAUX

HAUTE, MOYENNE, FAIBLE = "haute", "moyenne", "faible"
_ORDRE_GRAVITE = {HAUTE: 0, MOYENNE: 1, FAIBLE: 2}


@dataclass(frozen=True)
class Anomalie:
    code: str
    gravite: str
    objet_type: str
    objet_id: str
    libelle_objet: str
    detail: str


def _anomalie(code, gravite, fiche, libelle, detail):
    return Anomalie(code, gravite, fiche._meta.label_lower, str(fiche.pk), libelle, detail)


def _groupes_proches(fiches, cle, libelle):
    """Groupes d'au moins deux fiches dont la clé normalisée est identique (clé vide ignorée)."""
    groupes = {}
    for fiche in fiches:
        groupes.setdefault(normaliser(cle(fiche)), []).append(fiche)
    return [sorted(groupe, key=lambda fiche: fiche.pk) for cle_normalisee, groupe in groupes.items() if cle_normalisee and len(groupe) > 1]


def _doublons(code, gravite, fiches, cle, libelle, raison):
    resultats = []
    for groupe in _groupes_proches(fiches, cle, libelle):
        identifiants = ", ".join(str(fiche.pk) for fiche in groupe)
        resultats.append(_anomalie(code, gravite, groupe[0], libelle(groupe[0]), f"{raison} : fiches {identifiants}."))
    return resultats


def _rattachements(perimetre, bien_noms):
    resultats = []
    for bail in FICHE_CONTRAT_BAIL_locat.objects.filter(user__in=perimetre):
        if normaliser(bail.adresse_du_bien) not in bien_noms:
            resultats.append(_anomalie("contrat_sans_bien", HAUTE, bail, bail.designation, "Aucun bien de l'agence ne porte l'adresse de ce bail."))
    sans_rattachement = Q(bien__isnull=True, copropriete__isnull=True, proprietaire__isnull=True, contact__isnull=True, bail__isnull=True,
                          immeuble__isnull=True, echeance_conformite__isnull=True, autre_user__isnull=True)
    for document in FICHE_DOCUMENT.objects.filter(sans_rattachement, user__in=perimetre):
        resultats.append(_anomalie("document_orphelin", MOYENNE, document, document.name, "Document rattaché à aucun bien, contrat ou personne."))
    for dossier in FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=perimetre, bien__isnull=True):
        resultats.append(_anomalie("dossier_sans_bien", MOYENNE, dossier, dossier.designation, "Dossier de travaux sans bien."))
    for pret in FICHE_PRET_IMMOBILIER.objects.filter(user__in=perimetre, bien__isnull=True, immeuble__isnull=True, copropriete__isnull=True):
        resultats.append(_anomalie("pret_sans_rattachement", MOYENNE, pret, pret.designation, "Prêt sans bien, immeuble ni copropriété."))
    return resultats


def _personnes(perimetre):
    proprietaires = list(FICHE_PROPRIETAIRE_locat.objects.filter(user__in=perimetre))
    resultats = [_anomalie("proprietaire_incomplet", MOYENNE, proprietaire, proprietaire.name, "Aucune adresse postale renseignée.")
                 for proprietaire in proprietaires if not (proprietaire.adress or "").strip()]
    resultats += _doublons("doublon_proprietaire", MOYENNE, proprietaires, lambda proprietaire: proprietaire.name, lambda proprietaire: proprietaire.name, "Même nom pour plusieurs propriétaires")
    return resultats


def _coherence(perimetre, aujourd_hui):
    resultats = []
    for dossier in FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=perimetre, date_fin__lt=F("date_deb")):
        resultats.append(_anomalie("dates_incoherentes", HAUTE, dossier, dossier.designation, "Dossier de travaux qui finit avant de commencer."))
    for mandat in FICHE_PROJET_MANDAT.objects.filter(user__in=perimetre, date_fin__lt=F("date_deb")):
        resultats.append(_anomalie("dates_incoherentes", HAUTE, mandat, mandat.numero_projet_mandat, "Mandat qui finit avant de commencer."))
    for dossier in FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=perimetre, statut="terminee", date_fin__gt=aujourd_hui):
        resultats.append(_anomalie("statut_contradictoire", MOYENNE, dossier, dossier.designation, "Dossier terminé dont la date de fin est à venir."))
    return resultats


def _references(perimetre):
    resultats = _doublons("reference_en_double", HAUTE, FICHE_DOSSIER_TRAVAUX.objects.filter(user__in=perimetre),
                          lambda dossier: dossier.reference_travaux, lambda dossier: dossier.reference_travaux, "Référence de travaux utilisée plusieurs fois")
    resultats += _doublons("reference_en_double", HAUTE, FICHE_PROJET_MANDAT.objects.filter(user__in=perimetre),
                           lambda mandat: mandat.numero_projet_mandat, lambda mandat: mandat.numero_projet_mandat, "Numéro de mandat utilisé plusieurs fois")
    resultats += _doublons("reference_en_double", HAUTE, FICHE_CONTRAT_BAIL_locat.objects.filter(user__in=perimetre),
                           lambda bail: bail.designation, lambda bail: bail.designation, "Référence de bail utilisée plusieurs fois")
    return resultats


def analyser_qualite(user, aujourd_hui=None) -> tuple:
    """Anomalies de l'agence, les plus graves d'abord. Vide pour un utilisateur absent ou anonyme."""
    if not _est_connecte(user):
        return ()
    aujourd_hui = aujourd_hui or datetime.date.today()
    perimetre = utilisateurs_du_perimetre(user)
    biens = list(biens_visibles(user))
    bien_noms = {normaliser(bien.designation) for bien in biens}
    anomalies = [*_rattachements(perimetre, bien_noms), *_personnes(perimetre), *_coherence(perimetre, aujourd_hui), *_references(perimetre),
                 *_doublons("doublon_bien", MOYENNE, biens, lambda bien: bien.designation, lambda bien: bien.designation, "Même désignation pour plusieurs biens")]
    return tuple(sorted(anomalies, key=lambda anomalie: (_ORDRE_GRAVITE[anomalie.gravite], anomalie.code, int(anomalie.objet_id))))
