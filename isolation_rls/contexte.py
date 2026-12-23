"""Contexte transactionnel de l'isolation par agence (PostgreSQL).

Règles de sûreté :
- Le contexte est posé par `set_config(nom, valeur, true)` : valable pour la TRANSACTION COURANTE seulement, il disparaît au COMMIT ou au
  ROLLBACK. Il n'est donc jamais attaché à la session de la connexion, et une connexion réutilisée (CONN_MAX_AGE, pool) ne peut rien hériter
  de la requête précédente. Aucun appel avec `false` (niveau session) n'existe dans ce paquetage (garde : tests/test_rls_contexte.py).
- Poser un contexte hors d'une transaction est REFUSÉ : en auto-commit il s'évanouirait aussitôt et la requête suivante partirait sans contexte.
- Sans contexte, les politiques ne donnent aucune ligne. Un contexte invalide (non numérique) est lu comme absent.
- Sous SQLite (et tout moteur autre que PostgreSQL) ces fonctions ne font rien : le périmètre y reste celui de l'application.
"""
from contextlib import contextmanager

from django.db import DEFAULT_DB_ALIAS, connections, transaction

GUC_ORGANISATION = "app.organisation_id"
GUC_UTILISATEUR = "app.user_id"
GUC_TECHNIQUE = "app.technique"


class ContexteRLSError(RuntimeError):
    """Contexte demandé dans de mauvaises conditions (hors transaction, valeur invalide)."""


def est_postgresql(using=DEFAULT_DB_ALIAS) -> bool:
    return connections[using].vendor == "postgresql"


def _entier(valeur, nom):
    if valeur is None:
        return ""
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 0:
        raise ContexteRLSError(f"{nom} doit être un entier positif ou None")
    return str(valeur)


def lire(using=DEFAULT_DB_ALIAS) -> dict:
    """Contexte actuel de la transaction (chaînes vides si absent). Aide au diagnostic et aux tests."""
    with connections[using].cursor() as curseur:
        curseur.execute("SELECT current_setting(%s, true), current_setting(%s, true), current_setting(%s, true)",
                        [GUC_ORGANISATION, GUC_UTILISATEUR, GUC_TECHNIQUE])
        organisation, utilisateur, technique = curseur.fetchone()
    return {"organisation": organisation or "", "utilisateur": utilisateur or "", "technique": technique or ""}


def poser(organisation_id=None, utilisateur_id=None, technique=False, using=DEFAULT_DB_ALIAS) -> None:
    """Pose le contexte pour la transaction en cours ; refuse de le faire hors d'une transaction."""
    connexion = connections[using]
    if connexion.vendor != "postgresql":
        return
    if not connexion.in_atomic_block:
        raise ContexteRLSError("le contexte d'agence ne se pose que dans une transaction (transaction.atomic)")
    valeurs = {GUC_ORGANISATION: _entier(organisation_id, "organisation_id"), GUC_UTILISATEUR: _entier(utilisateur_id, "utilisateur_id"),
               GUC_TECHNIQUE: "on" if technique is True else ""}
    with connexion.cursor() as curseur:
        for nom, valeur in valeurs.items():
            curseur.execute("SELECT set_config(%s, %s, true)", [nom, valeur])


def _retablir(precedent, using):
    if connections[using].needs_rollback:     # erreur avalée dans le bloc : la transaction sera annulée à la sortie, ce qui rétablit le contexte
        return
    poser(int(precedent["organisation"]) if precedent["organisation"].isdigit() else None,
          int(precedent["utilisateur"]) if precedent["utilisateur"].isdigit() else None, precedent["technique"] == "on", using)


@contextmanager
def contexte_agence(organisation_id, utilisateur_id=None, using=DEFAULT_DB_ALIAS):
    """Exécute le bloc avec cette agence comme contexte, dans une transaction (sous-transaction si on est déjà dans une).

    À la sortie normale, le contexte précédent est rétabli ; sur exception, le retour en arrière de la sous-transaction le rétablit.
    """
    if not est_postgresql(using):
        yield
        return
    with transaction.atomic(using=using):
        precedent = lire(using)
        poser(organisation_id, utilisateur_id, False, using)
        yield
        _retablir(precedent, using)


@contextmanager
def contexte_technique(using=DEFAULT_DB_ALIAS):
    """Accès sur toutes les agences, pour les tâches asynchrones et l'exploitation. À n'appeler que depuis ces points d'entrée, jamais depuis une vue."""
    if not est_postgresql(using):
        yield
        return
    with transaction.atomic(using=using):
        precedent = lire(using)
        poser(int(precedent["organisation"]) if precedent["organisation"].isdigit() else None,
              int(precedent["utilisateur"]) if precedent["utilisateur"].isdigit() else None, True, using)
        yield
        _retablir(precedent, using)
