"""Inventaire des routes de l'application et sondage d'accès (SEC-04 / SEC-15) : base de la matrice des permissions et du test « refus par défaut ».

`inventaire()` énumère TOUTES les routes (y compris API JSON, téléchargements, portail, extranet, webhooks, administration) avec leur vue.
`exemple_d_adresse()` fabrique une adresse jouable (identifiant 1, texte « x », UUID nul). Aucune donnée réelle.
"""
import uuid
from dataclasses import dataclass

from django.urls import URLPattern, URLResolver, get_resolver
from django.urls.resolvers import RoutePattern

EXEMPLES = {"int": "1", "str": "x", "slug": "x", "uuid": str(uuid.UUID(int=0)), "path": "x"}


@dataclass(frozen=True)
class Route:
    modele: str          # adresse sans « / » initial, avec <conv:nom>
    nom: str
    module: str
    vue: str
    regex: bool = False

    @property
    def est_admin(self) -> bool:
        return self.modele.startswith("admin/") or self.module.startswith("django.contrib.admin") or self.module.startswith("django.contrib.auth.admin")

    def adresse(self) -> str:
        resultat, reste = "/", self.modele
        import re
        return resultat + re.sub(r"<(?:(\w+):)?\w+>", lambda m: EXEMPLES.get(m.group(1) or "str", "x"), reste)


def _nom_de_vue(callback) -> str:
    classe = getattr(callback, "view_class", None)
    return (classe.__qualname__ if classe else getattr(callback, "__qualname__", repr(callback)))


def inventaire() -> list[Route]:
    trouvees: list[Route] = []

    def parcourir(motifs, prefixe=""):
        for motif in motifs:
            if isinstance(motif, URLResolver):
                parcourir(motif.url_patterns, prefixe + str(motif.pattern))
            elif isinstance(motif, URLPattern):
                module = getattr(motif.callback, "view_class", motif.callback).__module__
                trouvees.append(Route(prefixe + str(motif.pattern), motif.name or "", module, _nom_de_vue(motif.callback),
                                      regex=not isinstance(motif.pattern, RoutePattern)))

    parcourir(get_resolver().url_patterns)
    return trouvees


# --- sessions vérifiées -----------------------------------------------------------------------------------------------------------------

class ProfilNonConnecte(AssertionError):
    """Le client n'est pas connecté avec le profil attendu : le balayage tournerait avec un autre profil (visiteur compris) sans le dire."""


def connecter(client, utilisateur):
    """Ouvre la session de `utilisateur` (ou la ferme : None, visiteur) et VÉRIFIE que le client porte bien ce profil avant la requête.

    Certaines routes ferment ou renouvellent la session du client de test : sans cette reconnexion vérifiée avant CHAQUE requête, la suite d'un
    balayage tournerait en visiteur et paraîtrait propre sans rien prouver. Un écart lève `ProfilNonConnecte`."""
    if utilisateur is None:
        client.logout()
        if "_auth_user_id" in client.session:
            raise ProfilNonConnecte("visiteur attendu, une session est ouverte")
        return
    client.force_login(utilisateur)
    if client.session.get("_auth_user_id") != str(utilisateur.pk):
        raise ProfilNonConnecte(f"profil attendu {utilisateur.pk}, session : {client.session.get('_auth_user_id')}")
