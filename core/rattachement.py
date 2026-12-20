"""Reprise IAM-3 : rattache chaque fiche existante à l'agence de son auteur. Rejouable (ne touche que les fiches sans agence) ; sert aussi aux migrations."""
from django.db.models import OuterRef, Subquery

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
# Fiche citante SANS colonne d'agence : l'agence est celle de sa fiche parente.
AGENCE_PAR_LA_FICHE_PARENTE = {("md_reg", "FICHE_AUTRE_INFOS"): "projet_mandat__organisation_id"}


def rattacher_les_referentiels(registre, referentiels=REFERENTIELS):
    """B : rattache un bien ou un type de bail à l'agence qui le cite, SEULEMENT si une seule agence le cite. Renvoie le nombre rattaché.

    Un référentiel cité par plusieurs agences, ou par aucune, reste sans agence : on ne choisit pas à la place de l'administrateur, et il reste invisible (jamais
    exposé à une agence qui n'en est pas propriétaire). Rejouable : seuls les référentiels sans agence sont examinés. Pas d'interception d'erreur : une panne interrompt la migration.
    """
    total = 0
    for application, nom in referentiels:
        cible = registre.get_model(application, nom)
        agences = {}
        for modele in registre.get_models():
            chemin = "organisation_id" if "organisation" in {f.name for f in modele._meta.get_fields()} \
                else AGENCE_PAR_LA_FICHE_PARENTE.get((modele._meta.app_label, modele.__name__))
            if chemin is None:
                continue
            for champ in modele._meta.get_fields():
                if getattr(champ, "many_to_one", False) and champ.concrete and champ.related_model is cible:
                    for cible_id, organisation_id in modele._base_manager.filter(**{f"{champ.name}__isnull": False, f"{chemin.removesuffix('_id')}__isnull": False}) \
                            .values_list(champ.attname, chemin).distinct():
                        agences.setdefault(cible_id, set()).add(organisation_id)
        libelle = "designation" if "designation" in {f.name for f in cible._meta.get_fields()} else "name"
        sans_agence = dict(cible._base_manager.filter(organisation__isnull=True).values_list("pk", libelle))
        # Désignations déjà prises par agence (insensible à la casse) : la contrainte d'unicité refuserait un second « Villa »/« villa » ; avant B, rien ne l'empêchait.
        prises = {(o, d.lower()) for o, d in cible._base_manager.filter(organisation__isnull=False).values_list("organisation_id", libelle)}
        for cible_id, organisations in sorted(agences.items()):
            if cible_id not in sans_agence or len(organisations) != 1:
                continue
            organisation_id = next(iter(organisations))
            cle = (organisation_id, sans_agence[cible_id].lower())
            if cle in prises:
                continue                # reste sans agence (invisible) plutôt que d'interrompre toute la migration
            prises.add(cle)
            total += cible._base_manager.filter(pk=cible_id).update(organisation_id=organisation_id)
    return total


def reprise_des_referentiels(apps, schema_editor):
    rattacher_les_referentiels(apps, REFERENTIELS_DE_B)      # migration 0013 : seuls les référentiels de B existent alors


def reprise_des_referentiels_des_travaux(apps, schema_editor):
    rattacher_les_referentiels(apps, REFERENTIELS_DES_TRAVAUX)
