"""Panne de base injectée sur CHAQUE route du module de conformité (P5.1 à P5.4).

Pour chaque route, toute requête SQL qui touche une table du module (échéances, règles, documents joints) échoue avec une base
indisponible. Attendu : si la vue a tenté d'accéder à ces tables, la réponse est la page 500 SANS détail (ni le message de panne, ni le
chemin du serveur), rien n'a changé et aucun événement d'audit n'a été écrit ; si la vue n'y accède pas (par exemple l'affichage d'un
formulaire vide), elle répond normalement. Le test refuse de passer à vide : une partie des routes doit réellement avoir été atteinte.
Toutes les règles sont FICTIVES (jeu de test).
"""
import datetime

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import OperationalError, connection, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from audit.models import AuditEvent
from md_conformite.models import MARQUE_FICTIVE, EcheanceConformite, RegleConformite
from md_GED.models import FICHE_DOCUMENT

D = datetime.date
TABLES_DU_MODULE = ("md_conformite_", "md_GED_fiche_document")
PANNE = "base indisponible /var/interne/secret-disque"
# Matrice attendue, route par route : 16 routes touchent les tables du module et DOIVENT donner la page 500 propre ; le formulaire d'ajout
# vide n'y touche pas. Si une route change de catégorie, ce test le dit (un accès de plus, ou un accès perdu).
SANS_ACCES = {"ajout (formulaire)"}


@override_settings(CONFORMITE_ACCEPTE_REGLES_FICTIVES=True)
class EveryRouteDatabaseFailureTests(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")
        self.today = timezone.localdate()
        self.regle = RegleConformite.objects.create(
            code="regle-fictive-panne", version=1, profil="profil-fictif", intitule=f"{MARQUE_FICTIVE} Règle de panne", fictive=True,
            periodicite_mois=12, source="SOURCE FICTIVE", date_consultation=D(2020, 1, 10),
            reference_validation="VALIDATION FICTIVE", date_validation=D(2020, 2, 1), valide_du=D(2020, 1, 1),
            statut=RegleConformite.VALIDEE)
        self.echeance = EcheanceConformite.objects.create(user=self.alice, intitule="Contrôle", date_echeance=self.today)
        self.piece = FICHE_DOCUMENT.objects.create(user=self.alice, name="Pièce existante", echeance_conformite=self.echeance,
                                                   fichier=SimpleUploadedFile("p.pdf", b"%PDF-1.4 x"))
        self.client.force_login(self.alice)

    def routes(self):
        pk = self.echeance.pk
        date = (self.today + datetime.timedelta(days=30)).isoformat()
        champs = {"intitule": "Nouvel intitulé", "date_echeance": date, "notes": ""}
        lien = {"regle": self.regle.pk, "point_de_depart": (self.today - datetime.timedelta(days=90)).isoformat()}
        return [
            ("liste", "get", reverse("liste_echeances_conformite"), None),
            ("ajout (formulaire)", "get", reverse("add_echeance_conformite"), None),
            ("ajout (enregistrement)", "post", reverse("add_echeance_conformite"), champs),
            ("modification (formulaire)", "get", reverse("modifier_echeance_conformite", args=[pk]), None),
            ("modification (enregistrement)", "post", reverse("modifier_echeance_conformite", args=[pk]), champs),
            ("détail", "get", reverse("detail_echeance_conformite", args=[pk]), None),
            ("dépôt d'une pièce", "post", reverse("detail_echeance_conformite", args=[pk]),
             lambda: {"name": "Nouvelle pièce", "fichier": SimpleUploadedFile("n.pdf", b"%PDF-1.4 y")}),
            ("marquer faite", "post", reverse("marquer_echeance_faite", args=[pk]), {}),
            ("rouvrir", "post", reverse("rouvrir_echeance_conformite", args=[pk]), {}),
            ("suppression (confirmation)", "get", reverse("supprimer_echeance_conformite", args=[pk]), None),
            ("suppression (enregistrement)", "post", reverse("supprimer_echeance_conformite", args=[pk]), {}),
            ("relier à une règle", "post", reverse("relier_echeance_regle", args=[pk]), lien),
            ("détacher la règle", "post", reverse("detacher_echeance_regle", args=[pk]), {}),
            ("téléchargement d'une pièce", "get", reverse("telecharger_docGD", args=[self.piece.pk]), None),
            ("suppression d'une pièce (confirmation)", "get", reverse("supprimer_docGD", args=[self.piece.pk]), None),
            ("liste des documents", "get", reverse("list_docGD"), None),
            ("page d'accueil (alertes)", "get", reverse("index_annones"), None),
        ]

    def etat(self):
        return (EcheanceConformite.objects.count(), FICHE_DOCUMENT.objects.count(), AuditEvent.objects.count(),
                list(EcheanceConformite.objects.values_list("intitule", "statut", "date_echeance", "regle_id")))

    def test_every_route_survives_a_database_failure_cleanly(self):
        resultats = []
        for nom, methode, url, donnees in self.routes():
            with self.subTest(route=nom):
                injections = []

                def panne(execute, sql, params, many, context):
                    if any(table in sql for table in TABLES_DU_MODULE):
                        injections.append(sql)
                        raise OperationalError(PANNE)
                    return execute(sql, params, many, context)

                avant = self.etat()
                corps = donnees() if callable(donnees) else donnees
                with connection.execute_wrapper(panne):
                    reponse = getattr(self.client, methode)(url, corps) if methode == "post" else self.client.get(url)
                # La panne est simulée : la base est saine. L'exception a traversé un bloc de transaction et marqué celle du test
                # « à annuler » ; on la remet en état pour pouvoir relire ce qui a (ou n'a pas) changé.
                transaction.set_rollback(False)
                if injections:
                    page = reponse.content.decode()
                    self.assertEqual(reponse.status_code, 500, f"{nom} : une panne de base doit donner la page 500")
                    for fuite in ("secret-disque", "base indisponible", "OperationalError", "Traceback"):
                        self.assertNotIn(fuite, page, f"{nom} : la page divulgue « {fuite} »")
                    self.assertEqual(self.etat(), avant, f"{nom} : la panne a laissé une trace")
                else:
                    self.assertLess(reponse.status_code, 500, f"{nom} : aucune requête du module et pourtant une erreur serveur")
                resultats.append((nom, "500 propre" if injections else f"sans accès au module ({reponse.status_code})"))
        attendu = [(nom, "sans accès au module (200)" if nom in SANS_ACCES else "500 propre") for nom, *_ in self.routes()]
        self.assertEqual(resultats, attendu)
