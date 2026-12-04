"""Preuve de non-régression visuelle d'un refactoring de gabarits : rend un jeu de pages en HTML normalisé.

Usage (depuis la racine du dépôt) :
    PYTHONPATH=. DJANGO_DEBUG=true python docs/ux/verification/rendu_pages.py <dossier_de_sortie>
Lancer une fois AVANT le changement (par exemple dans un `git worktree` du commit de base), une fois APRÈS, puis `diff -r avant apres` :
une sortie vide prouve que le HTML rendu est identique (espaces, retours à la ligne et jeton CSRF mis à part).
Base de test en mémoire : aucune donnée réelle n'est lue ni écrite. Voir docs/UX_DESIGN_SYSTEM.md, section 6.
"""
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "src.settings")
os.environ["DJANGO_DEBUG"] = "true"
sys.path.insert(0, os.getcwd())

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from django.urls import reverse  # noqa: E402

from core.models import Membre, Role  # noqa: E402
from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE,  # noqa: E402
                               FICHE_PAIEMENT_CARTE_BANCAIRE, FICHE_TYPE_COMPTABILITE, OPERATION_DIVERSE)
from md_extranet.models import FICHE_EXTRANET  # noqa: E402
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER  # noqa: E402
from md_travaux.models import FICHE_DOSSIER_TRAVAUX  # noqa: E402
from tests.factories import make  # noqa: E402

LISTES_VIDES = ("liste_echeances_conformite", "list_classGD", "list_docGD", "list_APIs", "list_classe_comptable", "list_cpt_comptable",
                "list_journalCpt_comptable", "list_ODCpt_comptable", "list_typCpt_comptable", "list_extranet", "list_prets",
                "liste_baux", "liste_locataires", "liste_dossier_travaux", "liste_relances")

# Pages sans donnée à préparer : accueils de module, navigation locale, fil d'Ariane et confirmations (ajouts en tête de liste).
PAGES_SIMPLES = ("index_EXTRANET", "inscription_extranet", "index_md_comptable", "index_TRAVAUX", "index_md_finance", "index_GED", "index_reg",
                 "liste_mandat", "liste_proprietaires", "add_proprietaire", "add_mandat_reg", "aide", "accounts_mon_compte", "graphe_recherche", "graphe_qualite", "graphe_contexte",
                 "equipe_membres", "list_prets", "add_locataire", "add_echeance_conformite")


def normaliser(html: str) -> str:
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    html = re.sub(r'(name="csrfmiddlewaretoken" value=")[^"]*', r"\1X", html)
    html = re.sub(r"\s+", " ", html)
    html = re.sub(r">\s+<", "><", html)
    return html.replace(">", ">\n")


def main(sortie: Path) -> int:
    try:
        sortie.mkdir(parents=True, exist_ok=True)
    except OSError as erreur:
        raise SystemExit(f"Dossier de sortie inutilisable ({sortie}) : {erreur}") from erreur
    setup_test_environment()
    settings.ALLOWED_HOSTS = ["*"]
    connection.creation.create_test_db(verbosity=0)
    try:
        user = User.objects.create_user("rendu", "rendu@example.com", "x")
        Membre.objects.filter(user=user).update(role=Role.GERANT)
        client = Client(raise_request_exception=False)
        client.force_login(user)
        ecrites = []

        def ecrire(nom: str, reponse) -> None:
            try:
                (sortie / f"{nom}.html").write_text(f"{reponse.status_code}\n" + normaliser(reponse.content.decode()), encoding="utf-8")
            except OSError as erreur:
                raise SystemExit(f"Écriture impossible dans {sortie} ({nom}) : {erreur}") from erreur
            ecrites.append(nom)

        for nom in LISTES_VIDES:
            ecrire(f"vide-{nom}", client.get(reverse(nom)))
        for nom in PAGES_SIMPLES:
            ecrire(f"page-{nom}", client.get(reverse(nom)))
        pret = make(FICHE_PRET_IMMOBILIER, user)
        ecrire("vide-list_echeances", client.get(reverse("list_echeances", args=[pret.pk])))
        echeance = make(FICHE_ECHEANCE, user, pret_immo=pret)

        formulaires = {
            "travaux": (reverse("add_dossier_travaux"), reverse("update_dossier_travaux", args=[make(FICHE_DOSSIER_TRAVAUX, user).pk])),
            "extranet": (reverse("add_extranet"), reverse("update_extranet", args=[make(FICHE_EXTRANET, user).pk])),
            "pret": (reverse("ajouter_pret_md_finance"), reverse("update_pret_immo", args=[pret.pk])),
            "echeance": (reverse("ajouter_echeance", args=[pret.pk]), reverse("update_echeance_immo", args=[pret.pk, echeance.pk])),
        }
        for cle, (modele, ajout, modif) in {
            "classe": (FICHE_CLASSE_COMPTABLE, "add_classe_comptable", "update_classe_comptable"),
            "compte": (FICHE_COMPTE_COMPTABLE, "add_cpt_comptable", "update_cpt_comptable"),
            "journal": (FICHE_JOURNAL_COMPTABLE, "add_journalCpt_comptable", "update_journalCpt_comptable"),
            "type": (FICHE_TYPE_COMPTABILITE, "add_typCpt_comptable", "update_typCpt_comptable"),
            "od": (OPERATION_DIVERSE, "add_ODCpt_comptable", "update_ODCpt_comptable"),
            "api": (FICHE_PAIEMENT_CARTE_BANCAIRE, "add_APIs", "update_APIs"),
        }.items():
            formulaires[cle] = (reverse(ajout), reverse(modif, args=[make(modele, user).pk]))
        for cle in ("travaux", "extranet", "classe"):
            ecrire(f"confirmation-{cle}", client.get(formulaires[cle][1].replace("modifier", "supprimer")))
        for nom in LISTES_VIDES:                      # les mêmes listes, maintenant qu'elles contiennent des lignes
            ecrire(f"pleine-{nom}", client.get(reverse(nom)))
        for cle, (ajout, modif) in formulaires.items():
            ecrire(f"formulaire-{cle}-ajout", client.get(ajout))
            ecrire(f"formulaire-{cle}-modification", client.get(modif))
            ecrire(f"formulaire-{cle}-ajout-refuse", client.post(ajout, {}))
            ecrire(f"formulaire-{cle}-modification-refuse", client.post(modif, {}))
    finally:
        connection.creation.destroy_test_db(":memory:", verbosity=0)
    print(f"{len(ecrites)} pages écrites dans {sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
