"""Diagnostic en LECTURE SEULE des comptes existants avant migration d'identité.

Classe les ambiguïtés (comptes sans agence, plusieurs agences, e-mails vides ou en doublon, agences sans gérant actif ou sans abonnement, rôle d'une autre agence,
fiches sans agence). Ne fusionne, ne répare et n'écrit RIEN : chaque constat désigne des identifiants numériques (jamais d'adresse ni de nom) à traiter
par une décision humaine.
"""
from collections import defaultdict
from dataclasses import dataclass

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db.models import Count, F

from core.models import Membre, Organisation, RattacheAUneAgence, Role

COMPTE_SANS_AGENCE = "compte_sans_agence"
PLUSIEURS_AGENCES = "compte_plusieurs_agences"
EMAIL_VIDE = "email_vide"
EMAIL_DOUBLON = "email_doublon"
IDENTIFIANT_DIFFERENT_EMAIL = "identifiant_different_de_l_email"
AGENCE_SANS_MEMBRE = "agence_sans_membre"
AGENCE_SANS_GERANT_ACTIF = "agence_sans_gerant_actif"
ABONNEMENT_MANQUANT = "abonnement_manquant"
ROLE_D_UNE_AUTRE_AGENCE = "role_d_une_autre_agence"
FICHES_SANS_AGENCE = "fiches_sans_agence"
PROFILS_MULTIPLES = "plusieurs_profils_de_type"

# Gravité : « ambiguite » exige une décision humaine ; « anomalie » est corrigeable par une action ciblée ; « info » est normal mais à connaître.
AMBIGUITE, ANOMALIE, INFO = "ambiguite", "anomalie", "info"


@dataclass(frozen=True)
class Constat:
    code: str
    gravite: str
    sujet: object      # identifiant numérique, ou tuple d'identifiants pour un groupe (doublons)
    detail: str = ""

    def en_dict(self):
        return {"code": self.code, "gravite": self.gravite, "sujet": self.sujet, "detail": self.detail}


def _comptes():
    user_model = get_user_model()
    sans_agence = [Constat(COMPTE_SANS_AGENCE, ANOMALIE, pk, "aucune adhésion : une agence personnelle sera créée par la reprise, jamais une fusion")
                   for pk in user_model.objects.filter(membre__isnull=True).order_by("pk").values_list("pk", flat=True)]
    plusieurs = [Constat(PLUSIEURS_AGENCES, INFO, pk, "compte membre de plusieurs agences : contexte actif à choisir, pas de fusion")
                 for pk in Membre.objects.values("user_id").annotate(n=Count("pk")).filter(n__gt=1).order_by("user_id").values_list("user_id", flat=True)]
    vides = [Constat(EMAIL_VIDE, AMBIGUITE, pk, "pas d'adresse : connexion par e-mail et invitation impossibles")
             for pk in user_model.objects.filter(email="").order_by("pk").values_list("pk", flat=True)]
    differents = [Constat(IDENTIFIANT_DIFFERENT_EMAIL, INFO, pk, "l'identifiant de connexion n'est pas l'adresse")
                  for pk in user_model.objects.exclude(email="").exclude(username__iexact=F("email")).order_by("pk").values_list("pk", flat=True)]
    return sans_agence + plusieurs + vides + differents


def _doublons():
    groupes = defaultdict(list)
    for pk, email in get_user_model().objects.exclude(email="").order_by("pk").values_list("pk", "email"):
        groupes[email.strip().lower()].append(pk)
    return [Constat(EMAIL_DOUBLON, AMBIGUITE, tuple(pks), "même adresse (casse ignorée) : NE PAS fusionner, décision humaine")
            for pks in groupes.values() if len(pks) > 1]


def _agences():
    constats = []
    membres = defaultdict(list)
    for organisation_id, role, actif in Membre.objects.values_list("organisation_id", "role", "user__is_active"):
        membres[organisation_id].append((role, actif))
    abonnees = set(Organisation.objects.filter(abonnement__isnull=False).values_list("pk", flat=True))
    for pk in Organisation.objects.order_by("pk").values_list("pk", flat=True):
        lignes = membres.get(pk, [])
        if not lignes:
            constats.append(Constat(AGENCE_SANS_MEMBRE, ANOMALIE, pk, "agence vide"))
        elif not any(role == Role.GERANT and actif for role, actif in lignes):
            constats.append(Constat(AGENCE_SANS_GERANT_ACTIF, ANOMALIE, pk, "personne ne peut gérer l'équipe"))
        if pk not in abonnees:
            constats.append(Constat(ABONNEMENT_MANQUANT, INFO, pk, "essai implicite de 45 jours (politique d'accès)"))
    return constats


def _roles():
    return [Constat(ROLE_D_UNE_AUTRE_AGENCE, ANOMALIE, pk, "role_agence d'une autre agence : refusé par défaut par `peut`")
            for pk in Membre.objects.filter(role_agence__isnull=False).exclude(role_agence__organisation_id=F("organisation_id"))
            .order_by("pk").values_list("pk", flat=True)]


def _profils():
    return [Constat(PROFILS_MULTIPLES, AMBIGUITE, pk, "plusieurs profils de type (particulier, entreprise, établissement)")
            for pk in get_user_model().objects.filter(entrep__isnull=False, etabl__isnull=False).values_list("pk", flat=True)]


def _fiches():
    constats = []
    for modele in apps.get_models():
        if issubclass(modele, RattacheAUneAgence) and not modele._meta.abstract:
            n = modele.objects.filter(organisation__isnull=True).count()
            if n:
                constats.append(Constat(FICHES_SANS_AGENCE, INFO, modele._meta.label, f"{n} fiche(s) sans agence (rattachement explicite à décider)"))
    return constats


def diagnostiquer():
    """Liste de constats ; lecture seule."""
    return _comptes() + _doublons() + _agences() + _roles() + _profils() + _fiches()
