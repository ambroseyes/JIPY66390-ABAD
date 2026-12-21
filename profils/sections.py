"""Registre des sections des paramètres du compte (« Mon compte »).

Sept emplacements existent d'office, dans l'ordre de la demande. Chaque application branche la sienne depuis `AppConfig.ready()` :

    from profils.sections import Section, enregistrer_section
    enregistrer_section(Section(cle="methodes_connexion", libelle="Méthodes de connexion", icone="cles", url_name="identites_methodes"))

Un emplacement sans route, ou dont la route est introuvable, reste affiché « Bientôt », inerte : la page du compte ne casse jamais.
"""
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace

from django.urls import NoReverseMatch, reverse

logger = logging.getLogger(__name__)
ECART = 10


@dataclass(frozen=True)
class Section:
    cle: str
    libelle: str
    icone: str
    url_name: str | None = None
    description: str = ""
    ordre: int = 0                                          # 0 : l'emplacement garde son rang d'origine (ou la fin pour une clé nouvelle)
    condition: Callable[[object], bool] | None = None       # `condition(user)` faux : la section n'est pas proposée à cet utilisateur


@dataclass(frozen=True)
class SectionAffichee:
    cle: str
    libelle: str
    icone: str
    url: str | None
    disponible: bool
    active: bool
    description: str = ""


_EMPLACEMENTS = (
    Section("informations_personnelles", "Informations personnelles", "utilisateur", "profils_informations", "Nom, coordonnées, adresse et préférences."),
    Section("profil_professionnel", "Profil professionnel", "agence", "profils_professionnel", "Activité, entreprise et numéro d'immatriculation."),
    Section("organisation", "Organisation", "equipe", "comptes_organisation", "Vos agences et votre équipe."),
    Section("methodes_connexion", "Méthodes de connexion", "cles", "identites_methodes", "Fournisseurs d'identité liés à votre compte."),
    Section("securite", "Sécurité", "securite", "sessions_liste", "Sessions ouvertes et protection du compte."),
    Section("offre_abonnement", "Offre et abonnement", "paiement", "offre_abonnement", "Votre formule et ses limites."),
    Section("evolution_compte", "Évolution du compte", "suivant", "comptes_evolution", "Passer à un autre type de compte ou de formule."),
)
_REGISTRE: dict[str, Section] = {section.cle: replace(section, ordre=(rang + 1) * ECART) for rang, section in enumerate(_EMPLACEMENTS)}


def enregistrer_section(section: Section) -> None:
    """Branche (ou remplace, par sa clé) une section. L'emplacement d'origine garde son rang sauf si `ordre` est précisé."""
    existante = _REGISTRE.get(section.cle)
    rang = section.ordre or (existante.ordre if existante else (max(s.ordre for s in _REGISTRE.values()) + ECART))
    _REGISTRE[section.cle] = replace(section, ordre=rang)


def _adresse(section: Section) -> str | None:
    if not section.url_name:
        return None
    try:
        return reverse(section.url_name)
    except NoReverseMatch:
        logger.warning("section du compte %s : route %s introuvable, section inerte", section.cle, section.url_name)
        return None


def sections_du_compte(user=None, active: str = "") -> tuple[SectionAffichee, ...]:
    """Sections à afficher pour `user`, dans l'ordre ; `active` marque la page courante."""
    visibles = [s for s in sorted(_REGISTRE.values(), key=lambda s: s.ordre) if s.condition is None or s.condition(user)]
    resultat = []
    for section in visibles:
        url = _adresse(section)
        resultat.append(SectionAffichee(section.cle, section.libelle, section.icone, url, url is not None, section.cle == active, section.description))
    return tuple(resultat)
