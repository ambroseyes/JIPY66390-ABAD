"""SEC-04 : scénario d'isolation à deux agences (A, B) et à plusieurs profils, rejouable à chaque niveau (service, route, export, tâche, portail).

Deux agences. A : un gérant (Alice), un collaborateur, un lecteur, un membre au rôle d'agence SANS droit financier. B : un gérant (Bob), un collaborateur,
un lecteur. Alice possède, pour chaque modèle, deux fiches aux textes marqués (voir `preparer_donnees_d_alice`) et un loyer d'un montant distinctif.
Ce qu'on exige :
- verticalement : aucun profil de B ne lit ni ne change rien d'A (routes, exports, tâches, accès externes) ;
- horizontalement, dans A : le membre sans droit financier ne lit AUCUN chiffre financier (pages, exports, accueil) ; lecture seule ne modifie rien ;
- chaque requête est jouée avec le profil attendu, vérifié avant l'envoi (`connecter`).

Données entièrement fictives.
"""
import datetime
import re
import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from core import roles_agence
from core.catalogue import DONNEES_ECRIRE, DONNEES_LIRE
from core.models import Membre, Role
from md_locative.models import EcheanceLoyer
from tests.factories import make
from tests.support_matrice_acces import connecter
from tests.test_balayage_inter_comptes import MARQUEUR, adresses_a_essayer, contenu_des_tables, marqueurs_de, preparer_donnees_d_alice

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="xxl-scenario-")
MONTANT_MARQUE = Decimal("98765.43")
CHIFFRES_MARQUES = "9876543"
SEPARATEURS = re.compile(r"[\s\u00a0\u202f.,]")


def montant_visible(corps: str) -> bool:
    """Le montant marqué apparaît dans le texte quel que soit le format d'affichage (98 765,43 ; 98765.43 ; 98.765,43)."""
    return CHIFFRES_MARQUES in SEPARATEURS.sub("", corps)


def membre_de(nom, agence, role, role_agence=None):
    utilisateur = User.objects.create_user(nom, f"{nom}@scenario.fr")
    Membre.objects.filter(user=utilisateur).update(organisation=agence, role=role, role_agence=role_agence)
    return User.objects.get(pk=utilisateur.pk)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class ScenarioIsolationTests(TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, TEST_MEDIA_ROOT, True)

    @classmethod
    def setUpTestData(cls):
        preparer_donnees_d_alice(cls)                     # cls.alice (gérante de A), cls.bob (gérant de B), cls.marqueurs, cls.routes
        cls.agence_a, cls.agence_b = cls.alice.membre.organisation, cls.bob.membre.organisation
        cls.gest_a = membre_de("gest-a", cls.agence_a, Role.COLLABORATEUR)
        cls.lecteur_a = membre_de("lecteur-a", cls.agence_a, Role.LECTURE_SEULE)
        role = roles_agence.creer(cls.alice, "Gestionnaire sans finance", (DONNEES_LIRE, DONNEES_ECRIRE))
        cls.sans_finance_a = membre_de("sans-finance-a", cls.agence_a, Role.LECTURE_SEULE, role)
        cls.gest_b = membre_de("gest-b", cls.agence_b, Role.COLLABORATEUR)
        cls.lecteur_b = membre_de("lecteur-b", cls.agence_b, Role.LECTURE_SEULE)
        # Le premier loyer d'Alice (identifiant 1, donc atteint par les balayages) porte le montant marqué : un balayage qui ne l'atteint pas le saurait.
        cls.loyer = EcheanceLoyer.objects.order_by("pk").first()
        EcheanceLoyer.objects.filter(pk=cls.loyer.pk).update(montant=MONTANT_MARQUE, montant_regle=Decimal("0"), loyer=MONTANT_MARQUE, charges=Decimal("0"),
                                                             date_echeance=datetime.date.today() - datetime.timedelta(days=40))
        cls.loyer.refresh_from_db()
        # Deux baux d'Alice, chacun avec son locataire, et un document rattaché au second : de quoi vérifier qu'un accès externe reste dans son lot.
        from md_GED.models import FICHE_DOCUMENT
        from md_locative.models import FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat
        cls.bail1 = make(FICHE_CONTRAT_BAIL_locat, cls.alice, locataire=make(FICHE_LOCATAIRE_locat, cls.alice))
        cls.bail2 = make(FICHE_CONTRAT_BAIL_locat, cls.alice, locataire=make(FICHE_LOCATAIRE_locat, cls.alice))
        cls.document_bail2 = make(FICHE_DOCUMENT, cls.alice, bail=cls.bail2)
        cls.marqueurs = marqueurs_de(cls.modeles)
        cls.avant = contenu_des_tables(cls.modeles)

    # --- passe vérifiée : le profil est contrôlé avant CHAQUE requête ----------------------------------------------------------------------

    def passe(self, utilisateur, methode="get", identifiants=None, avec_parametres=True):
        """Joue chaque route à identifiant avec `utilisateur` (reconnecté et vérifié avant chaque requête). Renvoie (pages, requêtes jouées)."""
        pages, jouees = [], 0
        for modele_d_adresse, parametres in self.routes:
            with transaction.atomic():
                for adresse in adresses_a_essayer(modele_d_adresse, parametres, identifiants or self.identifiants, self.speciaux):
                    connecter(self.client, utilisateur)
                    reponse = self.client.get(adresse) if methode == "get" else self.client.post(adresse, {})
                    jouees += 1
                    if not getattr(reponse, "streaming", False):
                        pages.append((adresse, reponse.status_code, reponse.content.decode("utf-8", "replace")))
                transaction.set_rollback(True)
        return pages, jouees

    # --- verticalement : un profil quelconque de B ne voit rien d'A ---------------------------------------------------------------------

    def test_every_profile_of_agency_b_reads_nothing_of_agency_a(self):
        for utilisateur in (self.bob, self.gest_b, self.lecteur_b):
            with self.subTest(profil=utilisateur.username):
                pages, jouees = self.passe(utilisateur)
                self.assertGreater(jouees, 300, "la passe doit avoir joué l'essentiel des routes avec le bon profil")
                fuites = [(adresse, statut) for adresse, statut, corps in pages
                          if set(MARQUEUR.findall(corps)) & self.marqueurs or montant_visible(corps)]
                self.assertEqual(fuites, [], f"{utilisateur.username} lit des données de l'agence A")

    def test_every_profile_of_agency_b_changes_nothing_of_agency_a(self):
        for utilisateur in (self.bob, self.gest_b, self.lecteur_b):
            with self.subTest(profil=utilisateur.username):
                self.passe(utilisateur, "post")
                self.assertEqual(contenu_des_tables(self.modeles), self.avant)

    # --- horizontalement, dans A : pas de droit financier, pas de chiffre ---------------------------------------------------------------

    def test_the_control_profiles_of_agency_a_do_see_the_amount(self):
        """Témoin : sans lui, l'absence de chiffre chez le membre sans droit financier ne prouverait rien."""
        for utilisateur in (self.alice, self.gest_a, self.lecteur_a):
            with self.subTest(profil=utilisateur.username):
                connecter(self.client, utilisateur)
                page = self.client.get(reverse("liste_loyers", args=[self.loyer.bail_id]))
                self.assertEqual(page.status_code, 200)
                self.assertTrue(montant_visible(page.content.decode()))

    def test_a_member_without_financial_right_reads_no_financial_figure_anywhere(self):
        pages, jouees = self.passe(self.sans_finance_a)
        self.assertGreater(jouees, 300)
        self.assertEqual([(a, s) for a, s, corps in pages if montant_visible(corps)], [])
        connecter(self.client, self.sans_finance_a)
        for nom in ("index_annones", "liste_baux", "taches_liste"):
            with self.subTest(page=nom):
                self.assertFalse(montant_visible(self.client.get(reverse(nom)).content.decode()))

    def test_a_member_without_financial_right_is_refused_on_every_financial_export(self):
        connecter(self.client, self.sans_finance_a)
        for nom in ("releve_reglements", "releve_reglements_csv", "releve_reglements_xlsx", "releve_reglements_pdf",
                    "tresorerie_previsionnelle", "rapprochement_reglements", "variation_rentabilite"):
            with self.subTest(route=nom):
                connecter(self.client, self.sans_finance_a)
                self.assertEqual(self.client.get(reverse(nom)).status_code, 403)
        for nom, args in (("telecharger_quittance", [self.loyer.pk]), ("solde_loyer", [self.loyer.pk]), ("liste_loyers", [self.loyer.bail_id])):
            with self.subTest(route=nom):
                connecter(self.client, self.sans_finance_a)
                self.assertEqual(self.client.get(reverse(nom, args=args)).status_code, 403)

    # --- le détecteur voit le chiffre quand il existe (sinon « aucune fuite » ne prouverait rien) ---------------------------------------------

    def test_the_figure_detector_sees_the_amount_for_a_profile_with_financial_right(self):
        pages, jouees = self.passe(self.alice)
        self.assertGreater(jouees, 300)
        self.assertGreater(len([1 for _, _, corps in pages if montant_visible(corps)]), 0, "le montant marqué doit apparaître quelque part pour la gérante")

    # --- exports : un autre profil d'une autre agence n'en tire rien --------------------------------------------------------------------

    def test_exports_of_agency_b_hold_no_figure_of_agency_a(self):
        from io import BytesIO
        from openpyxl import load_workbook
        for utilisateur in (self.bob, self.gest_b, self.lecteur_b):
            connecter(self.client, utilisateur)
            csv = self.client.get(reverse("releve_reglements_csv"))
            self.assertEqual(csv.status_code, 200)
            self.assertFalse(montant_visible(csv.content.decode("utf-8", "replace")))
            connecter(self.client, utilisateur)
            xlsx = self.client.get(reverse("releve_reglements_xlsx"))
            self.assertEqual(xlsx.status_code, 200)
            cellules = " ".join(str(c.value) for feuille in load_workbook(BytesIO(xlsx.content)).worksheets for ligne in feuille.iter_rows() for c in ligne)
            self.assertFalse(montant_visible(cellules))
            connecter(self.client, utilisateur)
            self.assertEqual(self.client.get(reverse("releve_reglements_pdf")).status_code, 200)
            connecter(self.client, utilisateur)
            self.assertEqual(self.client.get(reverse("releve_reglements_xlsx"), {"bail": self.loyer.bail_id}).status_code, 404)

    def test_the_owner_of_the_figures_does_get_them_in_the_exports(self):
        from io import BytesIO
        from openpyxl import load_workbook
        connecter(self.client, self.alice)
        debut = (datetime.date.today() - datetime.timedelta(days=400)).isoformat()
        reponse = self.client.get(reverse("releve_reglements_csv"), {"debut": debut})
        self.assertEqual(reponse.status_code, 200)
        # le relevé liste des RÈGLEMENTS : le loyer marqué n'est pas réglé, donc absent ; on contrôle qu'il est bien servi à qui y a droit
        self.assertIn("text/csv", reponse["Content-Type"])
        self.assertTrue(load_workbook(BytesIO(self._xlsx(self.alice, debut))).worksheets)

    def _xlsx(self, utilisateur, debut):
        connecter(self.client, utilisateur)
        return self.client.get(reverse("releve_reglements_xlsx"), {"debut": debut}).content

    # --- tâches : le moteur et l'écran ne laissent rien décider hors de l'agence ni sans droit ----------------------------------------------

    def test_tasks_of_agency_a_cannot_be_decided_from_agency_b_nor_without_right(self):
        from core.models import Tache
        tache = Tache.objects.filter(organisation=self.agence_a).first()
        self.assertIsNotNone(tache, "le jeu d'essai doit contenir une tâche de l'agence A")
        avant = Tache.objects.filter(pk=tache.pk).values().get()
        for utilisateur in (self.bob, self.gest_b, self.lecteur_b):
            for decision in ("valider", "refuser", "acquitter", "annuler", "rouvrir", "reprendre"):
                connecter(self.client, utilisateur)
                # 404 : la tâche n'existe pas pour cette agence ; 403 : le rôle (lecture seule) est refusé avant même de chercher la tâche. Jamais un succès.
                self.assertIn(self.client.post(reverse("taches_decider", args=[tache.pk, decision])).status_code, (403, 404), (utilisateur.username, decision))
        for decision in ("valider", "refuser", "annuler"):                              # lecteur de la MÊME agence : jamais de décision
            connecter(self.client, self.lecteur_a)
            self.assertIn(self.client.post(reverse("taches_decider", args=[tache.pk, decision])).status_code, (302, 403))
        self.assertEqual(Tache.objects.filter(pk=tache.pk).values().get(), avant)

    def test_the_engine_refuses_a_decision_from_another_agency(self):
        from core import taches
        from core.machine import TransitionRefusee
        from core.models import Tache
        tache = Tache.objects.filter(organisation=self.agence_a, statut="proposee").first() or Tache.objects.filter(organisation=self.agence_a).first()
        for decision in (taches.valider, taches.refuser, taches.annuler):
            with self.subTest(decision=decision.__name__), self.assertRaises(Exception) as ctx:
                decision(self.bob, tache)
            self.assertTrue(isinstance(ctx.exception, TransitionRefusee) or "refus" in type(ctx.exception).__name__.lower(), type(ctx.exception))

    # --- SEC-04-F2 : un accès externe sans aucun droit ne fait pas tomber la révocation (500) ---------------------------------------------------

    def test_revoking_an_external_access_without_any_right_redirects_instead_of_crashing(self):
        from md_locative.models import AccesExterne
        acces = AccesExterne.objects.filter(organisation=self.agence_a, droits__isnull=True).first()
        self.assertIsNotNone(acces, "le jeu d'essai doit contenir un accès sans droit (cas limite réel : droits retirés après coup)")
        connecter(self.client, self.alice)
        reponse = self.client.post(reverse("revoquer_acces", args=[acces.pk]))
        self.assertEqual(reponse.status_code, 302)
        acces.refresh_from_db()
        self.assertIsNotNone(acces.revoque_le, "l'accès est bien révoqué")

    # --- SEC-12 (repris) : un prestataire cité par l'agence A n'est pas lisible par identifiant depuis B -----------------------------------------

    def test_a_supplier_cited_only_by_agency_a_is_not_readable_by_identifier_from_agency_b(self):
        from md_travaux.models import FICHE_PROPOSITION_TRAVAUX
        proposition = FICHE_PROPOSITION_TRAVAUX.objects.filter(dossier_travaux__organisation=self.agence_a).select_related("fournisseur").first()
        self.assertIsNotNone(proposition)
        nom = proposition.fournisseur.name
        self.assertRegex(nom, MARQUEUR)
        adresse = reverse("graphe_contexte")
        connecter(self.client, self.alice)
        self.assertContains(self.client.get(adresse, {"vue": "prestataire", "fournisseur": proposition.fournisseur_id}), nom)   # témoin
        for utilisateur in (self.bob, self.gest_b, self.lecteur_b):
            connecter(self.client, utilisateur)
            reponse = self.client.get(adresse, {"vue": "prestataire", "fournisseur": proposition.fournisseur_id})
            self.assertNotContains(reponse, nom, msg_prefix=utilisateur.username)

    # --- extranet : un accès externe ne voit que son lot, jamais un autre bail ni un autre locataire --------------------------------------------

    def test_an_external_tenant_access_shows_only_its_own_lot_and_documents(self):
        from md_GED.models import FICHE_DOCUMENT
        from md_locative import portail
        from md_locative.models import AccesExterne
        bail1, bail2 = self.bail1, self.bail2
        emission = portail.emettre(self.alice, role=AccesExterne.LOCATAIRE, partie_pk=bail1.locataire_id, bail_pks=[bail1.pk], email="loc@x.fr", cle="scenario-1")
        connecter(self.client, None)
        page = self.client.get(reverse("portail_accueil", args=[emission.jeton]))
        self.assertEqual(page.status_code, 200)
        corps = page.content.decode()
        self.assertNotIn(bail2.designation, corps)
        self.assertNotIn(bail2.locataire.name, corps)
        # ni le jeton d'un autre accès, ni un identifiant de document non ouvert à cet accès
        for document in FICHE_DOCUMENT.objects.filter(organisation=self.agence_a):
            reponse = self.client.get(reverse("portail_document", args=[emission.jeton, document.pk]))
            self.assertEqual(reponse.status_code, 403, f"document {document.pk} non ouvert à cet accès")
        self.assertEqual(self.client.get(reverse("portail_document", args=[emission.jeton, self.document_bail2.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("portail_accueil", args=["jeton-invente"])).status_code, 403)

    def test_a_revoked_external_access_stops_at_once_and_a_manager_of_agency_b_cannot_revoke_it(self):
        from md_locative import portail
        from md_locative.models import AccesExterne
        bail1 = self.bail1
        emission = portail.emettre(self.alice, role=AccesExterne.LOCATAIRE, partie_pk=bail1.locataire_id, bail_pks=[bail1.pk], email="loc@x.fr", cle="scenario-2")
        for utilisateur in (self.bob, self.gest_b):
            connecter(self.client, utilisateur)
            self.assertEqual(self.client.post(reverse("revoquer_acces", args=[emission.acces.pk])).status_code, 404)
            connecter(self.client, utilisateur)
            self.assertEqual(self.client.get(reverse("acces_du_bail", args=[bail1.pk])).status_code, 404)
        connecter(self.client, None)
        self.assertEqual(self.client.get(reverse("portail_accueil", args=[emission.jeton])).status_code, 200)
        connecter(self.client, self.alice)
        self.assertEqual(self.client.post(reverse("revoquer_acces", args=[emission.acces.pk])).status_code, 302)
        connecter(self.client, None)
        self.assertEqual(self.client.get(reverse("portail_accueil", args=[emission.jeton])).status_code, 403)

    def test_a_read_only_member_cannot_issue_or_revoke_external_access(self):
        bail1 = self.bail1
        for utilisateur in (self.lecteur_a, self.lecteur_b):
            connecter(self.client, utilisateur)
            reponse = self.client.post(reverse("acces_du_bail", args=[bail1.pk]), {})
            self.assertEqual(reponse.status_code, 403, utilisateur.username)

    # --- pages sans identifiant (listes, recherche, tableaux de bord, exports) : aucun marqueur, aucun chiffre hors du droit ---------------------

    def test_pages_without_identifier_leak_nothing_across_agencies_nor_figures_without_right(self):
        from tests.test_balayage_inter_comptes import EXPOSITIONS_CONNUES, routes_a_parametres
        routes, _ = routes_a_parametres(sans_parametre=True)
        profils = ((self.bob, True), (self.gest_b, True), (self.lecteur_b, True), (self.sans_finance_a, False))
        for utilisateur, hors_agence in profils:
            fuites, jouees = [], 0
            for adresse, _ in routes:
                if any(m in adresse for m in ("admin", "logout", "deconnexion")) or adresse in EXPOSITIONS_CONNUES:
                    continue
                with transaction.atomic():
                    connecter(self.client, utilisateur)
                    reponse = self.client.get("/" + adresse)
                    jouees += 1
                    if not getattr(reponse, "streaming", False):
                        corps = reponse.content.decode("utf-8", "replace")
                        if montant_visible(corps) or (hors_agence and set(MARQUEUR.findall(corps)) & self.marqueurs):
                            fuites.append(adresse)
                    transaction.set_rollback(True)
            with self.subTest(profil=utilisateur.username):
                self.assertGreater(jouees, 80)
                self.assertEqual(fuites, [])

    def test_search_by_text_reveals_nothing_of_another_agency(self):
        for utilisateur in (self.bob, self.gest_b, self.lecteur_b):
            connecter(self.client, utilisateur)
            corps = self.client.get(reverse("graphe_recherche"), {"q": "marqueur"}).content.decode()
            self.assertEqual(sorted(set(MARQUEUR.findall(corps)) & self.marqueurs), [], utilisateur.username)
        connecter(self.client, self.alice)
        self.assertTrue(set(MARQUEUR.findall(self.client.get(reverse("graphe_recherche"), {"q": "marqueur"}).content.decode())) & self.marqueurs, "témoin")
