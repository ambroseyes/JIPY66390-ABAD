"""Balises des composants d'interface de la phase C : fil d'Ariane, navigation locale, tri et recherche des listes, badge d'état.

    {% fil_ariane etape1="Prêts" url1="list_prets" etape2="Échéances" url2="list_echeances" arg2=pret.pk %}Ajouter{% endfil_ariane %}
    {% navigation_locale "comptabilite" ecran="classes" %}
    {% recherche_liste "Rechercher un compte" %}  {% en_tete_triable "code" "Code" %}  {% lien_page 2 %}
    {% badge_etat statut %}  {% badge_etat "3 en retard" niveau="danger" %}
    {% section_formulaire titre="Identification" aide="Informations générales." facultatif=True scindee=True id="identification" %}…champs…{% endsection_formulaire %}

Le fil commence toujours par « Accueil » ; au plus deux étapes intermédiaires ; le corps de la balise est la page courante (n'importe quel contenu).
`urlN` est un nom d'URL (littéral ou variable), `argN` son argument unique facultatif. Un appel mal formé est refusé à la compilation du gabarit.
"""
from django import template
from django.template.base import token_kwargs
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.html import format_html
from django.utils.text import slugify
from django.utils.safestring import mark_safe

from core.etats import NIVEAUX, niveau_de
from core.navigation import NAVIGATIONS_LOCALES

register = template.Library()

URL_ACCUEIL = "index_annones"
ETAPES_MAXIMUM = 2
PARAMETRES_PAR_ETAPE = ("etape", "url", "arg")


def _verifier_les_parametres(noms: set[str]) -> None:
    valides = {f"{parametre}{rang}" for rang in range(1, ETAPES_MAXIMUM + 1) for parametre in PARAMETRES_PAR_ETAPE}
    inconnus = noms - valides
    if inconnus:
        raise template.TemplateSyntaxError(f"fil_ariane : paramètre(s) inconnu(s) {sorted(inconnus)} ; attendus : {sorted(valides)}")
    for rang in range(1, ETAPES_MAXIMUM + 1):
        if (f"etape{rang}" in noms) != (f"url{rang}" in noms):
            raise template.TemplateSyntaxError(f"fil_ariane : etape{rang} et url{rang} vont ensemble")
        if f"arg{rang}" in noms and f"url{rang}" not in noms:
            raise template.TemplateSyntaxError(f"fil_ariane : arg{rang} demande url{rang}")
        if rang > 1 and f"etape{rang}" in noms and f"etape{rang - 1}" not in noms:
            raise template.TemplateSyntaxError(f"fil_ariane : etape{rang} sans etape{rang - 1}")


class FilArianeNode(template.Node):
    def __init__(self, nodelist, parametres):
        self.nodelist = nodelist
        self.parametres = parametres

    def _etapes(self, valeurs: dict) -> list[tuple]:
        etapes = []
        for rang in range(1, ETAPES_MAXIMUM + 1):
            if f"etape{rang}" not in valeurs:
                continue
            arguments = [valeurs[f"arg{rang}"]] if f"arg{rang}" in valeurs else None
            etapes.append((valeurs[f"etape{rang}"], reverse(valeurs[f"url{rang}"], args=arguments)))
        return etapes

    def render(self, context):
        valeurs = {nom: expression.resolve(context) for nom, expression in self.parametres.items()}
        rendu = render_to_string("composants/fil_ariane.html", {
            "accueil_url": reverse(URL_ACCUEIL), "etapes": self._etapes(valeurs), "courant": self.nodelist.render(context)})
        return mark_safe(rendu.strip())  # noqa: S308 - sortie d'un gabarit Django : déjà échappée


@register.tag
def fil_ariane(parser, token):
    reste = token.split_contents()[1:]
    parametres = token_kwargs(reste, parser)
    if reste:
        raise template.TemplateSyntaxError("fil_ariane n'accepte que des arguments nommés (etape1=…, url1=…, arg1=…)")
    _verifier_les_parametres(set(parametres))
    nodelist = parser.parse(("endfil_ariane",))
    parser.delete_first_token()
    return FilArianeNode(nodelist, parametres)


@register.inclusion_tag("composants/navigation_locale.html")
def navigation_locale(cle: str, ecran: str | None = None) -> dict:
    navigation = NAVIGATIONS_LOCALES[cle]
    return {"libelle": navigation.libelle,
            "entrees": [{"libelle": entree.libelle, "url": reverse(entree.url_name), "actif": entree.cle == ecran} for entree in navigation.entrees]}


# --- tri et recherche des listes (core/listes.py) -------------------------------------------------------------------------------------------------
def _adresse(requete, **modifications) -> str:
    """L'adresse de la page courante avec ses paramètres, modifiés (valeur) ou retirés (None) ; toujours sans `page` sauf indication."""
    parametres = requete.GET.copy()
    for nom, valeur in modifications.items():
        if valeur is None:
            parametres.pop(nom, None)
        else:
            parametres[nom] = valeur
    texte = parametres.urlencode()
    return f"?{texte}" if texte else "?"


@register.inclusion_tag("composants/en_tete_triable.html", takes_context=True)
def en_tete_triable(context, cle: str, libelle: str) -> dict:
    etat = context["etat_liste"]
    actif = etat.tri == cle
    sens_suivant = "desc" if actif and etat.sens == "asc" else "asc"
    return {"libelle": libelle, "url": _adresse(context["request"], tri=cle, sens=sens_suivant, page=None),
            "aria_sort": ("ascending" if etat.sens == "asc" else "descending") if actif else None,
            "consigne": "tri décroissant" if sens_suivant == "desc" else "tri croissant"}


@register.inclusion_tag("composants/recherche_liste.html", takes_context=True)
def recherche_liste(context, libelle: str) -> dict:
    etat = context["etat_liste"]
    return {"libelle": libelle, "terme": etat.terme, "tri": etat.tri, "sens": etat.sens if etat.tri else None,
            "effacer_url": _adresse(context["request"], q=None, page=None)}


@register.simple_tag(takes_context=True)
def lien_page(context, numero: int) -> str:
    return _adresse(context["request"], page=str(numero))


# --- badge d'état (core/etats.py) ----------------------------------------------------------------------------------------------------------------
@register.simple_tag
def badge_etat(libelle, niveau: str | None = None):
    """L'état en badge : le texte reste affiché, le niveau (déclaré dans core/etats.py, ou imposé par `niveau`) choisit le style. Vide : un tiret."""
    if not libelle:
        return "—"
    if niveau is not None and niveau not in NIVEAUX:
        raise ValueError(f"badge_etat : niveau inconnu {niveau!r} (attendus : {', '.join(NIVEAUX)})")
    return format_html('<span class="badge badge--{}">{}</span>', niveau or niveau_de(str(libelle)), libelle)


PARAMETRES_SECTION = {"titre", "aide", "facultatif", "scindee", "id"}


class SectionFormulaireNode(template.Node):
    def __init__(self, nodelist, parametres):
        self.nodelist = nodelist
        self.parametres = parametres

    def render(self, context):
        valeurs = {nom: expression.resolve(context) for nom, expression in self.parametres.items()}
        titre = str(valeurs["titre"])
        rendu = render_to_string("composants/section_formulaire.html", {
            "titre": titre, "aide": valeurs.get("aide", ""), "facultatif": bool(valeurs.get("facultatif")), "scindee": bool(valeurs.get("scindee")),
            "identifiant": valeurs.get("id") or slugify(titre), "corps": self.nodelist.render(context)})
        return mark_safe(rendu.strip())  # noqa: S308 - sortie d'un gabarit Django : déjà échappée


@register.tag
def section_formulaire(parser, token):
    """`{% section_formulaire titre="…" [aide="…"] [facultatif=True] [scindee=True] [id="…"] %}…champs…{% endsection_formulaire %}` : un groupe nommé de champs
    (titre = tâche ou thème, aide discrète, mention « (facultatif) » en toutes lettres). `scindee` place le titre à côté des champs sur grand écran.
    `id` rend le titre unique quand deux sections portent le même titre. Un appel mal formé est refusé à la compilation du gabarit."""
    morceaux = token.split_contents()[1:]
    parametres = token_kwargs(morceaux, parser)
    if morceaux:
        raise template.TemplateSyntaxError(f"section_formulaire : paramètre mal formé {morceaux!r} (attendu nom=valeur)")
    inconnus = set(parametres) - PARAMETRES_SECTION
    if inconnus:
        raise template.TemplateSyntaxError(f"section_formulaire : paramètre(s) inconnu(s) {sorted(inconnus)} ; attendus : {sorted(PARAMETRES_SECTION)}")
    if "titre" not in parametres:
        raise template.TemplateSyntaxError("section_formulaire : le paramètre titre est obligatoire")
    nodelist = parser.parse(("endsection_formulaire",))
    parser.delete_first_token()
    return SectionFormulaireNode(nodelist, parametres)

