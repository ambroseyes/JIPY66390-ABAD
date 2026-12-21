"""Reprise IAM-3 : rattache chaque fiche existante à l'agence de son auteur. Rejouable (ne touche que les fiches sans agence) ; sert aussi aux migrations."""
from django.db.models import OuterRef, Q, Subquery

APPLICATIONS_EXCLUES = frozenset({"auth", "contenttypes", "sessions", "admin", "core", "accounts"})


def rattacher_les_fiches(registre):
    """Renvoie le nombre de fiches rattachées. `registre` : `django.apps.apps` ou le registre historique d'une migration.

    Aucune erreur n'est interceptée, volontairement : appelée par la migration, une panne de base doit l'interrompre (transaction annulée, rien d'à moitié rattaché)
    et non passer sous silence. Seules les fiches DÉJÀ sans agence sont touchées, donc un rejeu est sans effet.
    """
    membre = registre.get_model("core", "Membre")
    agence_de_l_auteur = Subquery(membre.objects.filter(user_id=OuterRef("user_id")).values("organisation_id")[:1])
    total = 0
    for modele in registre.get_models():
        champs = {f.name for f in modele._meta.get_fields()}
        if modele._meta.app_label in APPLICATIONS_EXCLUES or not {"user", "organisation"} <= champs:
            continue
        # Gestionnaire de base : celui des modèles immuables refuse `update`, or il s'agit ici d'une reprise de structure, pas d'une modification métier.
        total += modele._base_manager.filter(organisation__isnull=True, user__isnull=False).update(organisation_id=agence_de_l_auteur)
    return total


def reprise_de_migration(apps, schema_editor):
    rattacher_les_fiches(apps)


REFERENTIELS_DE_B = (("md_locative", "FICHE_BIEN_LOCATIVE_locat"), ("md_locative", "TYPE_BAIL"))
REFERENTIELS_DES_TRAVAUX = (("md_travaux", "FICHE_TYPE_TRAVAUX"), ("md_locative", "FICHE_LOCATION_locat"))
REFERENTIELS = REFERENTIELS_DE_B + REFERENTIELS_DES_TRAVAUX
# Fiche citante SANS colonne d'agence : son agence est celle de sa fiche parente (plusieurs chemins possibles). Une fiche citante absente d'ici et sans colonne d'agence
# (par exemple un équipement de location) a une agence INCONNUE : elle ne compte pas pour décider, et elle empêche seulement de supprimer l'élément.
CHEMINS_D_AGENCE_PAR_LA_FICHE_PARENTE = {
    ("md_reg", "FICHE_AUTRE_INFOS"): ("projet_mandat__organisation_id",),
    ("md_travaux", "FICHE_INTERVENTION"): ("dossier_travaux__organisation_id", "sinistre__organisation_id", "ordre_service__organisation_id"),
}


def _citations(registre, cible):
    """[(modèle, champ, chemins d'agence)] pour chaque clé étrangère qui cite `cible` ; chemins vide : agence inconnue."""
    trouvees = []
    for modele in registre.get_models():
        champs = modele._meta.get_fields()
        chemins = ("organisation_id",) if "organisation" in {f.name for f in champs} \
            else CHEMINS_D_AGENCE_PAR_LA_FICHE_PARENTE.get((modele._meta.app_label, modele.__name__), ())
        trouvees.extend((modele, champ, chemins) for champ in champs
                        if getattr(champ, "many_to_one", False) and champ.concrete and champ.related_model is cible)
    return trouvees


def _agences_citantes(citations, element_id):
    agences = set()
    for modele, champ, chemins in citations:
        for chemin in chemins:
            agences.update(modele._base_manager.filter(**{champ.attname: element_id}).exclude(**{chemin: None}).values_list(chemin, flat=True))
    return agences


def _repointer(citations, ancien_id, nouveau_id, agence_id):
    """Les fiches DE CETTE AGENCE qui citent l'ancien élément citent désormais le nouveau ; celles des autres agences ne bougent pas."""
    for modele, champ, chemins in citations:
        if not chemins:
            continue
        condition = Q()
        for chemin in chemins:
            condition |= Q(**{chemin: agence_id})
        modele._base_manager.filter(condition, **{champ.attname: ancien_id}).update(**{champ.attname: nouveau_id})


def _est_encore_cite(cible, element_id):
    return any(relation.related_model._base_manager.filter(**{relation.field.name: element_id}).exists() for relation in cible._meta.related_objects)


def rattacher_les_referentiels(registre, referentiels=REFERENTIELS):
    """B puis D-IAM-8 : donne une agence à chaque référentiel qui n'en a pas ET qu'une fiche cite. Renvoie le nombre d'éléments résolus.

    - cité par UNE seule agence, nom libre dans cette agence : l'élément lui est rattaché (même identifiant) ;
    - cité par PLUSIEURS agences, ou nom déjà pris dans l'agence : chaque agence reçoit sa propre copie (ou réutilise l'élément du même nom), ses fiches la suivent,
      puis l'original, devenu inutile, est supprimé s'il n'est plus cité par rien ;
    - cité par personne (ou seulement par des fiches d'agence inconnue) : rien à décider, il reste tel quel et invisible.
    Rejouable : seuls les éléments sans agence sont examinés. Aucune erreur n'est interceptée : une panne interrompt la migration (transaction annulée).
    """
    total = 0
    for application, nom in referentiels:
        cible = registre.get_model(application, nom)
        libelle = "designation" if "designation" in {f.name for f in cible._meta.get_fields()} else "name"
        citations = _citations(registre, cible)
        for element_id, texte in list(cible._base_manager.filter(organisation__isnull=True).order_by("pk").values_list("pk", libelle)):
            agences = _agences_citantes(citations, element_id)
            if not agences:
                continue
            total += 1
            homonymes = {agence: cible._base_manager.filter(organisation_id=agence, **{f"{libelle}__iexact": texte}) for agence in agences}
            if len(agences) == 1 and not next(iter(homonymes.values())).exists():
                cible._base_manager.filter(pk=element_id).update(organisation_id=next(iter(agences)))
                continue
            for agence in sorted(agences):
                destination = homonymes[agence].first() or cible._base_manager.create(organisation_id=agence, **{libelle: texte})
                _repointer(citations, element_id, destination.pk, agence)
            if not _est_encore_cite(cible, element_id):
                cible._base_manager.filter(pk=element_id).delete()
    return total


def reprise_des_referentiels_de_b(apps, schema_editor):
    rattacher_les_referentiels(apps, REFERENTIELS_DE_B)      # migration 0013 : seuls les référentiels de B existent alors


def reprise_des_referentiels_des_travaux(apps, schema_editor):
    rattacher_les_referentiels(apps, REFERENTIELS_DES_TRAVAUX)


def reprise_de_tous_les_referentiels(apps, schema_editor):
    rattacher_les_referentiels(apps, REFERENTIELS)
