"""Pages publiques des documents juridiques : quel document pour quelle adresse, et qui peut lire un brouillon.

Un brouillon porte ses marques de projet (« [À COMPLÉTER] »…) : il ne s'affiche pas au public. Seuls le voient le personnel, et toute personne
quand la plateforme est en démonstration ou en développement (là, un bandeau dit que ce n'est pas un texte définitif). Une version publiée dont la
date d'entrée en vigueur est atteinte s'affiche toujours.
"""
from dataclasses import dataclass

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from core.models import DocumentJuridique


@dataclass(frozen=True)
class PageJuridique:
    type: str
    adresse: str
    nom_de_route: str
    libelle: str


PAGES = (
    PageJuridique("cgu", "conditions-generales/", "conditions_generales", "Conditions générales d'utilisation"),
    PageJuridique("cgv", "conditions-generales-de-vente/", "conditions_generales_de_vente", "Conditions générales de vente"),
    PageJuridique("mentions_legales", "mentions-legales/", "mentions_legales", "Mentions légales"),
    PageJuridique("confidentialite", "politique-de-confidentialite/", "politique_de_confidentialite", "Politique de confidentialité"),
    PageJuridique("dpa", "dpa/", "accord_de_traitement_des_donnees", "Accord de traitement des données (DPA)"),
    PageJuridique("cookies", "politique-cookies/", "politique_cookies", "Politique relative aux cookies"),
)
PAGE_PAR_TYPE = {page.type: page for page in PAGES}


def peut_lire_les_brouillons(request) -> bool:
    user = getattr(request, "user", None)
    return bool(settings.DEMO_MODE or settings.DEBUG or (user is not None and user.is_authenticated and user.is_active and user.is_staff))


def document_a_afficher(type_: str, request, langue: str = "fr"):
    """La version en vigueur ; à défaut, et seulement pour qui peut les lire, le dernier brouillon ; sinon None."""
    document = DocumentJuridique.en_vigueur(type_, langue)
    if document is None and peut_lire_les_brouillons(request):
        document = DocumentJuridique.dernier_brouillon(type_, langue)
    return document


def pages_disponibles(request):
    """((libellé, nom de route), …) des documents que le demandeur peut lire : sert au pied de page (aucun lien vers une page vide).

    UNE requête pour tous les types (le pied de page est sur chaque écran) : une version en vigueur, ou, pour qui peut les lire, un brouillon.
    Même règle que `document_a_afficher`, sans lire les textes."""
    lisible = Q(statut=DocumentJuridique.PUBLIE, en_vigueur_le__lte=timezone.now())
    if peut_lire_les_brouillons(request):
        lisible |= Q(statut=DocumentJuridique.BROUILLON)
    types = set(DocumentJuridique.objects.filter(lisible, langue="fr").values_list("type", flat=True))
    return tuple((page.libelle, page.nom_de_route) for page in PAGES if page.type in types)
