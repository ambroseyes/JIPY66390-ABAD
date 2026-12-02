"""Compteurs de requêtes HTTP au format texte Prometheus. Par processus (un serveur à plusieurs processus expose chacun les siens : à agréger
côté collecteur). Étiquettes : nom de route et classe de statut uniquement — jamais un chemin brut, un identifiant ni une donnée personnelle."""
import threading

_VERROU = threading.Lock()
_REQUETES: dict[tuple[str, str], int] = {}
_DUREES: dict[str, float] = {}


def enregistrer(route: str, statut: int, duree_secondes: float) -> None:
    classe = f"{statut // 100}xx"
    with _VERROU:
        _REQUETES[(route, classe)] = _REQUETES.get((route, classe), 0) + 1
        _DUREES[route] = _DUREES.get(route, 0.0) + duree_secondes


def reinitialiser() -> None:
    with _VERROU:
        _REQUETES.clear()
        _DUREES.clear()


def rendre_prometheus() -> str:
    with _VERROU:
        requetes, durees = dict(_REQUETES), dict(_DUREES)
    lignes = ["# HELP requetes_http_total Requêtes HTTP par route et classe de statut", "# TYPE requetes_http_total counter"]
    lignes += [f'requetes_http_total{{route="{route}",classe="{classe}"}} {n}' for (route, classe), n in sorted(requetes.items())]
    lignes += ["# HELP duree_http_secondes_somme Durée cumulée de traitement par route", "# TYPE duree_http_secondes_somme counter"]
    lignes += [f'duree_http_secondes_somme{{route="{route}"}} {round(somme, 6)!r}' for route, somme in sorted(durees.items())]
    return "\n".join(lignes) + "\n"
