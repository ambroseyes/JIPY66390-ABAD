"""Changement de formule : `evaluer` (lecture seule) puis `appliquer` (atomique, verrouillé, idempotent par clé, journalisé).

Règles : une MONTÉE (rang supérieur) est immédiate, avec des frais calculés au prorata du mois civil en cours (Decimal) ; une DESCENTE n'efface jamais rien : les
dépassements de quotas sont listés, les données restent lisibles, seules les créations au-delà du quota sont bloquées, et s'il y a un dépassement ou une
fonctionnalité perdue la formule actuelle court jusqu'à la fin du préavis (période de transition). AUCUN paiement n'est créé ni simulé : un montant dû est enregistré
« à régler » ; l'encaissement relève d'un fournisseur de paiement et d'une décision de l'exploitant (voir `paiement.py`).
"""
import calendar
import datetime
import logging
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction

from abonnements.compteurs import compteur_de
from abonnements.formule_avis import notifier
from abonnements.models import (
    Abonnement,
    AbonnementRefuseError,
    ChangementFormule,
    EvenementAbonnement,
    Plan,
)
from abonnements.services import souscrire_essai
from core.autorisation import peut
from core.catalogue import EQUIPE_GERER
from core.models import Organisation
from core.pannes import traduire_panne_de_base

journal = logging.getLogger(__name__)
panne_de_base = traduire_panne_de_base(AbonnementRefuseError, journal)

CENTIME = Decimal("0.01")
LONGUEUR_MAX_CLE = 64
STATUTS_MODIFIABLES = (Abonnement.ESSAI, Abonnement.ACTIF)


@dataclass(frozen=True)
class Depassement:
    ressource: str
    consommation: int
    limite: int


@dataclass(frozen=True)
class EvaluationChangement:
    plan_source: Plan | None
    plan_cible: Plan
    sens: str
    eligible: bool
    motifs_refus: tuple[str, ...]
    frais: Decimal
    reglement: str
    nouvelles_limites: dict            # ressource -> limite, None = illimité
    fonctionnalites_activees: tuple[str, ...]
    fonctionnalites_desactivees: tuple[str, ...]
    depassements: tuple[Depassement, ...]
    transition: bool
    effectif_le: datetime.date


@dataclass(frozen=True)
class ResultatChangement:
    changement: ChangementFormule
    cree: bool


def _prorata(difference: Decimal, aujourd_hui: datetime.date) -> Decimal:
    """Différence de prix mensuel × part du mois civil restante (jour courant compris)."""
    jours_du_mois = calendar.monthrange(aujourd_hui.year, aujourd_hui.month)[1]
    restants = jours_du_mois - aujourd_hui.day + 1
    return (difference * restants / jours_du_mois).quantize(CENTIME, rounding=ROUND_HALF_UP)


def _limites(plan: Plan | None) -> dict:
    return {q.ressource: q.limite for q in plan.quotas.all()} if plan is not None else {}


def _depassements(organisation, limites_cible: dict) -> tuple[Depassement, ...]:
    resultat = []
    for ressource, limite in sorted(limites_cible.items()):
        compteur = compteur_de(ressource)
        consommation = compteur(organisation) if compteur is not None else 0
        if consommation > limite:
            resultat.append(Depassement(ressource, consommation, limite))
    return tuple(resultat)


def _refus(abonnement, plan_cible: Plan) -> tuple[str, ...]:
    motifs = []
    if not plan_cible.actif:
        motifs.append("Cette formule n'est plus proposée.")
    if abonnement is not None:
        if abonnement.plan_id == plan_cible.pk:
            motifs.append("Vous êtes déjà sur cette formule.")
        if abonnement.statut not in STATUTS_MODIFIABLES:
            motifs.append("Votre abonnement n'est pas en règle (impayé, suspendu ou résilié) : régularisez-le avant de changer de formule.")
    return tuple(motifs)


def _evaluer(organisation, plan_cible: Plan, aujourd_hui: datetime.date, abonnement) -> EvaluationChangement:
    source = abonnement.plan if abonnement is not None else None
    montee = source is None or (plan_cible.rang, plan_cible.prix_mensuel) > (source.rang, source.prix_mensuel)
    limites_source, limites_cible = _limites(source), _limites(plan_cible)
    codes_source = set(source.fonctionnalites.values_list("code", flat=True)) if source else set()
    codes_cible = set(plan_cible.fonctionnalites.values_list("code", flat=True))
    activees, desactivees = tuple(sorted(codes_cible - codes_source)), tuple(sorted(codes_source - codes_cible))
    depassements = _depassements(organisation, limites_cible)
    en_essai = abonnement is None or abonnement.statut == Abonnement.ESSAI
    frais = Decimal("0.00")
    if montee and not en_essai:
        frais = max(_prorata(plan_cible.prix_mensuel - source.prix_mensuel, aujourd_hui), Decimal("0.00"))
    transition = not montee and bool(depassements or desactivees)
    effectif = aujourd_hui + datetime.timedelta(days=source.preavis_jours) if transition else aujourd_hui
    return EvaluationChangement(
        plan_source=source, plan_cible=plan_cible, sens=ChangementFormule.MONTEE if montee else ChangementFormule.DESCENTE,
        motifs_refus=_refus(abonnement, plan_cible), eligible=not _refus(abonnement, plan_cible), frais=frais,
        reglement=ChangementFormule.A_REGLER if frais > 0 else ChangementFormule.SANS_FRAIS,
        nouvelles_limites={ressource: limites_cible.get(ressource) for ressource in sorted(set(limites_source) | set(limites_cible))},
        fonctionnalites_activees=activees, fonctionnalites_desactivees=desactivees, depassements=depassements, transition=transition, effectif_le=effectif)


@panne_de_base
def evaluer(organisation, plan_cible: Plan, aujourd_hui: datetime.date) -> EvaluationChangement:
    """Simulation en LECTURE SEULE : rien n'est écrit, rien n'est facturé."""
    abonnement = Abonnement.objects.select_related("plan").filter(organisation=organisation).first()
    return _evaluer(organisation, plan_cible, aujourd_hui, abonnement)


def _deja_traite(cle: str, abonnement_pk, plan_cible: Plan) -> ResultatChangement | None:
    existant = ChangementFormule.objects.filter(cle=cle).first()
    if existant is None:
        return None
    if existant.abonnement_id != abonnement_pk or existant.plan_cible_id != plan_cible.pk:
        raise AbonnementRefuseError("Cette clé d'idempotence a déjà servi pour un autre changement.")
    return ResultatChangement(existant, cree=False)


def _enregistrer(abonnement, evaluation: EvaluationChangement, cle: str, auteur) -> ChangementFormule:
    cible = evaluation.plan_cible
    changement = ChangementFormule.objects.create(
        abonnement=abonnement, cle=cle, plan_source=evaluation.plan_source, plan_cible=cible, sens=evaluation.sens, frais=evaluation.frais,
        reglement=evaluation.reglement, effectif_le=evaluation.effectif_le, transition=evaluation.transition, auteur=auteur,
        depassements=[vars(d) for d in evaluation.depassements], fonctionnalites_activees=list(evaluation.fonctionnalites_activees),
        fonctionnalites_desactivees=list(evaluation.fonctionnalites_desactivees))
    source = evaluation.plan_source.code if evaluation.plan_source else "aucune"
    EvenementAbonnement.objects.create(abonnement=abonnement, de_statut=abonnement.statut, vers_statut=abonnement.statut, auteur=auteur,
                                       motif=f"formule {source} → {cible.code} ({evaluation.sens}, effectif le {evaluation.effectif_le})"[:200])
    if evaluation.transition:
        abonnement.plan_suivant, abonnement.plan_suivant_le = cible, evaluation.effectif_le
        abonnement.save(update_fields=["plan_suivant", "plan_suivant_le"])
    else:
        abonnement.plan, abonnement.plan_suivant, abonnement.plan_suivant_le = cible, None, None
        abonnement.save(update_fields=["plan", "plan_suivant", "plan_suivant_le"])
    return changement


@panne_de_base
def appliquer(organisation, plan_cible: Plan, auteur, cle: str, aujourd_hui: datetime.date) -> ResultatChangement:
    """Applique le changement évalué À L'INSTANT sous verrou. Rejouer la même clé renvoie le même résultat sans rien refaire."""
    cle = (cle or "").strip()
    if not cle or len(cle) > LONGUEUR_MAX_CLE:
        raise AbonnementRefuseError("Une clé d'idempotence de 1 à 64 caractères est obligatoire.")
    if auteur is None or not peut(auteur, EQUIPE_GERER, organisation):
        raise AbonnementRefuseError("Seul un gérant de l'agence peut changer de formule.")
    try:
        with transaction.atomic():
            Organisation.objects.select_for_update().get(pk=organisation.pk)            # sérialise aussi la première souscription
            abonnement = Abonnement.objects.select_for_update().select_related("plan").filter(organisation=organisation).first()
            deja = _deja_traite(cle, abonnement.pk if abonnement else None, plan_cible)
            if deja is not None:
                return deja
            evaluation = _evaluer(organisation, plan_cible, aujourd_hui, abonnement)
            if not evaluation.eligible:
                raise AbonnementRefuseError(" ".join(evaluation.motifs_refus))
            if abonnement is None:
                abonnement = souscrire_essai(organisation, plan_cible, aujourd_hui)
            changement = _enregistrer(abonnement, evaluation, cle, auteur)
            transaction.on_commit(lambda: notifier(changement, auteur))
            return ResultatChangement(changement, cree=True)
    except IntegrityError:
        existant = ChangementFormule.objects.filter(cle=cle).first()          # course sur la même clé : l'autre appel a gagné
        if existant is None:
            raise
        return ResultatChangement(existant, cree=False)
