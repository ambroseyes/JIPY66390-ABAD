"""Aides des tests RLS : connexion du rôle d'EXÉCUTION (non propriétaire) et fabrique de deux agences distinctes."""
import os
import uuid

import psycopg
from django.contrib.auth import get_user_model
from django.db import connection
from django.utils import timezone

from comptes.models import ProprieteOrganisation
from tests.support_comptes import agence_de, creer_compte

ROLE_EXECUTION = os.environ.get("RLS_TEST_RUNTIME_ROLE", "")


def donner_les_droits_au_role_d_execution():
    """Comme scripts/postgresql_roles.sql : le rôle d'exécution reçoit DML sur les tables, rien de plus. Exécuté par le propriétaire."""
    base = connection.settings_dict["NAME"]
    with connection.cursor() as curseur:
        curseur.execute(f'GRANT CONNECT ON DATABASE "{base}" TO {ROLE_EXECUTION}')
        curseur.execute(f"GRANT USAGE ON SCHEMA public TO {ROLE_EXECUTION}")
        curseur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {ROLE_EXECUTION}")
        curseur.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {ROLE_EXECUTION}")


def connexion_execution():
    """Connexion BRUTE (sans Django, sans couche applicative) sous le rôle d'exécution, transaction explicite (autocommit coupé)."""
    reglages = connection.settings_dict
    return psycopg.connect(host=reglages["HOST"] or "127.0.0.1", port=reglages["PORT"] or 5432, dbname=reglages["NAME"], user=ROLE_EXECUTION, autocommit=False)


def poser_contexte_brut(curseur, organisation_id=None, utilisateur_id=None, technique=False):
    for nom, valeur in (("app.organisation_id", organisation_id), ("app.user_id", utilisateur_id), ("app.technique", "on" if technique else None)):
        curseur.execute("SELECT set_config(%s, %s, true)", [nom, "" if valeur is None else str(valeur)])


class DeuxAgences:
    """Trois agences : A et B portent chacune un propriétaire explicite (une ligne), C n'en a pas (cible des insertions refusées)."""

    def __init__(self):
        suffixe = uuid.uuid4().hex[:8]
        self.gerant_a, self.gerant_b, self.gerant_c = (creer_compte(f"rls_{n}_{suffixe}") for n in ("a", "b", "c"))
        self.a, self.b, self.c = agence_de(self.gerant_a), agence_de(self.gerant_b), agence_de(self.gerant_c)
        ProprieteOrganisation.objects.create(organisation=self.a, proprietaire=self.gerant_a, depuis=timezone.now())
        ProprieteOrganisation.objects.create(organisation=self.b, proprietaire=self.gerant_b, depuis=timezone.now())

    @staticmethod
    def utilisateur(pk):
        return get_user_model().objects.get(pk=pk)
