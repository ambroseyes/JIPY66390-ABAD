"""PERF-1 : le nombre de requêtes SQL d'un écran de liste ne dépend pas du nombre de lignes affichées (pas de N+1).

Méthode : mesurer (voir docs/ops/PERFORMANCE.md), corriger le goulot constaté, garder la mesure comme test de non-régression.
Chaque écran est mesuré avec peu puis beaucoup de lignes ; l'égalité exacte des deux compteurs est l'assertion.
"""
import datetime
from decimal import Decimal

from django.db import connection
from django.db.models import F
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from core.models import Role, Tache
from core.scope import perimetre_de
from md_cptable.models import (FICHE_CLASSE_COMPTABLE, FICHE_COMPTE_COMPTABLE, FICHE_JOURNAL_COMPTABLE, OPERATION_DIVERSE, EcritureComptable,
                               LigneEcriture, PeriodeComptable)
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.models import (TYPE_BAIL, EcheanceLoyer, FICHE_BIEN_LOCATIVE_locat, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat,
                                FICHE_LOCATION_locat, FICHE_PROPRIETAIRE_locat, MouvementLoyer, RelanceLoyer)
from tests.factories import make
from tests.support_graphe import BaseGraphe, membre

PEU, BEAUCOUP = 2, 30


class RequetesIndependantesDuVolume(BaseGraphe):
    def requetes(self, nom_de_route):
        self.client.force_login(self.moi)
        with CaptureQueriesContext(connection) as contexte:
            reponse = self.client.get(reverse(nom_de_route))
        self.assertEqual(reponse.status_code, 200)
        return len(contexte)

    def comparer(self, nom_de_route, ajouter):
        ajouter(PEU)
        avant = self.requetes(nom_de_route)
        ajouter(BEAUCOUP)
        apres = self.requetes(nom_de_route)
        self.assertEqual(apres, avant, f"{nom_de_route} : {avant} requêtes pour {PEU} lignes, {apres} pour {PEU + BEAUCOUP}")

    def test_the_accounting_entries_list_does_not_query_per_row(self):
        def ajouter(n):
            for _ in range(n):
                make(OPERATION_DIVERSE, self.moi, debit=Decimal("10.00"), credit=None, date_op=datetime.date(2026, 1, 1),
                     journal=make(FICHE_JOURNAL_COMPTABLE, self.moi), proprio=make(FICHE_PROPRIETAIRE_locat, self.moi))
        self.comparer("list_ODCpt_comptable", ajouter)

    def test_the_accounts_list_does_not_query_per_row(self):
        classe = make(FICHE_CLASSE_COMPTABLE, self.moi)
        self.comparer("list_cpt_comptable", lambda n: [make(FICHE_COMPTE_COMPTABLE, self.moi, classe_comptable=classe) for _ in range(n)])

    def test_the_binders_list_counts_documents_without_a_query_per_binder(self):
        def ajouter(n):
            for _ in range(n):
                make(FICHE_DOCUMENT, self.moi, classeur=make(FICHE_CLASSEUR, self.moi))
        self.comparer("list_classGD", ajouter)

    def test_the_binders_list_still_shows_the_right_document_count_per_binder(self):
        classeur = make(FICHE_CLASSEUR, self.moi, name="Baux")
        vide = make(FICHE_CLASSEUR, self.moi, name="Vide")
        for _ in range(3):
            make(FICHE_DOCUMENT, self.moi, classeur=classeur)
        make(FICHE_DOCUMENT, self.etranger, classeur=make(FICHE_CLASSEUR, self.etranger, name="Autre agence"))
        self.client.force_login(self.moi)
        lignes = {c.name: nombre for c, nombre in self.client.get(reverse("list_classGD")).context["lignes"]}
        self.assertEqual(lignes, {"Baux": 3, vide.name: 0})


class PerimetreSansRequeteSeparee(BaseGraphe):
    """Le périmètre de l'agence est une sous-requête de la requête qui l'utilise : le construire ne coûte aucune requête, et il ne peut pas être périmé."""

    def test_building_the_perimeter_costs_no_query_of_its_own(self):
        from core.scope import utilisateurs_du_perimetre
        with self.assertNumQueries(0):
            utilisateurs_du_perimetre(self.moi)

    def test_the_perimeter_follows_a_membership_change_made_after_it_was_built(self):
        from core.models import Membre
        from core.scope import utilisateurs_du_perimetre
        perimetre = utilisateurs_du_perimetre(self.moi)
        self.assertIn(self.collegue, perimetre)
        Membre.objects.filter(user=self.collegue).update(organisation=self.autre_agence)
        self.assertNotIn(self.collegue, utilisateurs_du_perimetre(self.moi))

    def test_a_user_without_agency_sees_only_himself_and_a_visitor_nobody(self):
        from django.contrib.auth.models import AnonymousUser, User

        from core.models import Membre
        from core.scope import utilisateurs_du_perimetre
        Membre.objects.filter(user=self.collegue).delete()
        self.assertEqual(list(utilisateurs_du_perimetre(self.collegue)), [self.collegue])
        self.assertEqual(list(utilisateurs_du_perimetre(AnonymousUser())), [])
        self.assertEqual(list(utilisateurs_du_perimetre(None)), [])
        self.assertEqual(set(utilisateurs_du_perimetre(self.moi)), set(User.objects.filter(membre__organisation=self.agence)))

    def test_the_home_page_does_not_repeat_the_membership_lookup(self):
        self.dossier()
        self.client.force_login(self.moi)
        with CaptureQueriesContext(connection) as contexte:
            self.client.get(reverse("index_annones"))
        recherches = [q for q in contexte.captured_queries if 'FROM "core_membre"' in q["sql"] and 'WHERE "core_membre"."user_id"' in q["sql"]]
        self.assertLessEqual(len(recherches), 3, f"{len(recherches)} recherches de l'appartenance pour une seule page")


PEU_DE_LIGNES, BEAUCOUP_DE_LIGNES = 5, 40     # sous la taille d'une page (50) : chaque ligne ajoutée est affichée


class JeuDeDonneesLiees:
    """Données liées réalistes, ajoutées par lots : baux (locataire, propriétaire, colocataires), échéances réglées en partie ou en retard,
    mouvements, relances, écritures à deux lignes, opérations diverses, tâches, membres. Tout appartient à l'agence de `self.moi`."""

    def preparer_le_jeu(self):
        moi = self.moi
        self.classe, self.journal = make(FICHE_CLASSE_COMPTABLE, moi), make(FICHE_JOURNAL_COMPTABLE, moi)
        self.periode = make(PeriodeComptable, moi, debut=datetime.date(2026, 1, 1), fin=datetime.date(2026, 12, 31))
        self.bail_charge = make(FICHE_CONTRAT_BAIL_locat, moi, locataire=make(FICHE_LOCATAIRE_locat, moi),
                                proprietaire=make(FICHE_PROPRIETAIRE_locat, moi), date_debut=datetime.date(2020, 1, 1))
        self.compte_charge = make(FICHE_COMPTE_COMPTABLE, moi, classe_comptable=self.classe)
        self.gerant = membre("gerant", self.agence, Role.GERANT)
        self.total = 0

    def _bail_avec_echeances(self, moi, rang):
        bail = make(FICHE_CONTRAT_BAIL_locat, moi, locataire=make(FICHE_LOCATAIRE_locat, moi), proprietaire=make(FICHE_PROPRIETAIRE_locat, moi),
                    date_debut=datetime.date(2020, 1, 1))
        bail.colocataires.add(make(FICHE_LOCATAIRE_locat, moi))
        retard = make(EcheanceLoyer, moi, bail=bail, numero=1, montant=Decimal("500"), loyer=Decimal("450"), charges=Decimal("50"),
                      date_echeance=datetime.date(2026, 1, 5))
        make(RelanceLoyer, moi, echeance=retard, niveau=1, validee_par=None)
        partagee = make(FICHE_CONTRAT_BAIL_locat, moi, locataire=self.bail_charge.locataire, proprietaire=self.bail_charge.proprietaire,
                        date_debut=datetime.date(2020, 1, 1))
        partagee.colocataires.add(make(FICHE_LOCATAIRE_locat, moi), make(FICHE_LOCATAIRE_locat, moi))
        make(EcheanceLoyer, moi, bail=partagee, numero=1, montant=Decimal("500"), date_echeance=datetime.date(2027, 3, 5))
        make(EcheanceLoyer, moi, bail=partagee, numero=2, montant=Decimal("500"), date_echeance=datetime.date(2026, 10, 5), montant_regle=Decimal("50"))
        payee = make(EcheanceLoyer, moi, bail=self.bail_charge, numero=rang, montant=Decimal("500"), loyer=Decimal("450"), charges=Decimal("50"),
                     date_echeance=datetime.date(2020, 1, 1) + datetime.timedelta(days=31 * rang), montant_regle=Decimal("100"))
        make(MouvementLoyer, moi, echeance=payee, sens="reglement", montant=Decimal("100"), date_valeur=datetime.date(2026, 2, 1), saisi_par=moi)

    def _ecriture_avec_lignes(self, moi, rang):
        autre = make(FICHE_COMPTE_COMPTABLE, moi, classe_comptable=self.classe)
        ecriture = make(EcritureComptable, moi, journal=self.journal, periode=self.periode, numero=rang, date_ecriture=datetime.date(2026, 3, 1),
                        saisi_par=moi)
        make(LigneEcriture, moi, ecriture=ecriture, compte=self.compte_charge, debit=Decimal("10"), credit=Decimal("0"))
        make(LigneEcriture, moi, ecriture=ecriture, compte=autre, debit=Decimal("0"), credit=Decimal("10"))
        make(OPERATION_DIVERSE, moi, debit=Decimal("10.00"), credit=None, date_op=datetime.date(2026, 1, 1), journal=self.journal,
             proprio=make(FICHE_PROPRIETAIRE_locat, moi), compte_cptable=autre)

    def ajouter_au_jeu(self, nombre):
        moi = self.moi
        for _ in range(nombre):
            self.total += 1
            self._bail_avec_echeances(moi, self.total)
            self._ecriture_avec_lignes(moi, self.total)
            make(FICHE_BIEN_LOCATIVE_locat, moi)
            make(TYPE_BAIL, moi)
            make(FICHE_LOCATION_locat, moi)
            self.dossier(), self.sinistre(), self.document(), self.mandat(), self.pret()
            membre(f"membre{self.total}", self.agence)
            Tache.objects.create(organisation=self.agence, code_action="x", titre="t", cle=f"cle{self.total}", niveau="assiste",
                                 echeance_validation=timezone.now(), execution_prevue_le=timezone.now())

    def routes_mesurees(self):
        echeance = self.bail_charge.echeances_loyer.first()
        return {
            "accueil": reverse("index_annones"), "liste_biens": reverse("liste_biens"), "liste_types_bail": reverse("liste_types_bail"),
            "liste_lieux": reverse("liste_lieux"), "liste_locataires": reverse("liste_locataires"),
            "detail_locataire": reverse("detail_locataire", args=[self.bail_charge.locataire_id]),
            "liste_baux": reverse("liste_baux"), "detail_bail": reverse("detail_bail", args=[self.bail_charge.pk]),
            "liste_loyers": reverse("liste_loyers", args=[self.bail_charge.pk]), "liste_relances": reverse("liste_relances"),
            "releve_reglements": reverse("releve_reglements"), "releve_csv": reverse("releve_reglements_csv"),
            "releve_xlsx": reverse("releve_reglements_xlsx"), "tresorerie": reverse("tresorerie_previsionnelle"),
            "rentabilite": reverse("variation_rentabilite"), "rapprochement": reverse("rapprochement_reglements"),
            "solde_loyer": reverse("solde_loyer", args=[echeance.pk]), "grand_livre": reverse("grand_livre"),
            "detail_compte": reverse("detail_compte_grand_livre", args=[self.compte_charge.pk]),
            "liste_comptes": reverse("list_cpt_comptable"), "liste_od": reverse("list_ODCpt_comptable"),
            "liste_classes": reverse("list_classe_comptable"), "liste_journaux": reverse("list_journalCpt_comptable"),
            "taches": reverse("taches_liste"), "equipe": reverse("equipe_membres"), "graphe_bien": reverse("graphe_bien", args=[self.bien.pk]),
        }


class PagesLocativesEtComptablesSansN1(JeuDeDonneesLiees, BaseGraphe):
    """Plafond constant : 5 puis 40 lignes liées donnent le même nombre de requêtes, pour chaque rôle de l'agence."""

    def requetes(self, utilisateur, url):
        self.client.force_login(utilisateur)
        with CaptureQueriesContext(connection) as contexte:
            reponse = self.client.get(url)
        return reponse.status_code, len(contexte)

    def mesurer(self, utilisateur):
        return {nom: self.requetes(utilisateur, url) for nom, url in self.routes_mesurees().items()}

    def test_no_page_queries_per_row_for_any_role_of_the_agency(self):
        self.preparer_le_jeu()
        self.ajouter_au_jeu(PEU_DE_LIGNES)
        utilisateurs = {"collaborateur": self.moi, "lecteur": self.lecteur, "gerant": self.gerant}
        avant = {role: self.mesurer(utilisateur) for role, utilisateur in utilisateurs.items()}
        self.ajouter_au_jeu(BEAUCOUP_DE_LIGNES - PEU_DE_LIGNES)
        apres = {role: self.mesurer(utilisateur) for role, utilisateur in utilisateurs.items()}
        croissances = [f"{role} {nom} : {avant[role][nom][1]} → {apres[role][nom][1]}"
                       for role in utilisateurs for nom in avant[role] if apres[role][nom][1] != avant[role][nom][1]]
        self.assertEqual(croissances, [], "pages dont le nombre de requêtes dépend du nombre de lignes (N+1)")
        statuts = {(role, nom): statut for role in apres for nom, (statut, _) in apres[role].items() if statut not in (200, 403)}
        self.assertEqual(statuts, {}, "une page mesurée ne répond pas : la mesure serait vide")

    def test_the_measured_pages_really_display_the_added_rows(self):
        """Garde-fou de la mesure : sans lignes affichées, « constant » ne voudrait rien dire."""
        self.preparer_le_jeu()
        self.ajouter_au_jeu(BEAUCOUP_DE_LIGNES)
        self.client.force_login(self.moi)
        baux = self.client.get(reverse("liste_baux")).context["page"]
        self.assertEqual(len(baux.object_list), 50)      # 81 baux : la première page est pleine
        loyers = self.client.get(reverse("liste_loyers", args=[self.bail_charge.pk])).context["lignes"]
        self.assertEqual(len(loyers), BEAUCOUP_DE_LIGNES)

    def test_a_list_longer_than_a_page_keeps_the_same_number_of_queries_as_a_full_page(self):
        self.preparer_le_jeu()
        self.ajouter_au_jeu(60)
        premiere = self.requetes(self.moi, reverse("liste_baux"))
        self.ajouter_au_jeu(30)
        self.assertEqual(self.requetes(self.moi, reverse("liste_baux")), premiere)
        self.assertEqual(len(self.client.get(reverse("liste_baux")).context["page"].object_list), 50)


class IndexDesLoyersEnRetard(BaseGraphe):
    """PERF-2 : l'index partiel `echeance_loyer_impayes` existe et le plan de la requête « loyers en retard de l'agence » l'utilise (SQLite).

    Limite assumée : le plan SQLite n'est pas celui de PostgreSQL ; la preuve PostgreSQL (EXPLAIN sur la recette) reste à faire (docs/ops/PERFORMANCE.md).
    """
    INDEX = "echeance_loyer_impayes"

    def requete_loyers_en_retard(self):
        return EcheanceLoyer.objects.filter(perimetre_de(self.moi).q, date_echeance__lt=datetime.date(2026, 12, 22), montant_regle__lt=F("montant"))

    def test_the_partial_index_exists_in_the_database(self):
        with connection.cursor() as curseur:
            noms = [index for index, details in connection.introspection.get_constraints(curseur, EcheanceLoyer._meta.db_table).items() if details["index"]]
        self.assertIn(self.INDEX, noms)

    def test_the_late_rents_query_is_served_by_the_index_rather_than_a_table_scan(self):
        if connection.vendor != "sqlite":
            self.skipTest("plan d'exécution vérifié sur SQLite ; sur PostgreSQL : EXPLAIN (ANALYZE, BUFFERS) sur la recette")
        bail = make(FICHE_CONTRAT_BAIL_locat, self.moi, date_debut=datetime.date(2020, 1, 1))
        EcheanceLoyer.objects.bulk_create([
            EcheanceLoyer(user=self.moi, organisation=bail.organisation, bail=bail, numero=n, date_echeance=datetime.date(2020, 1, 1) + datetime.timedelta(days=30 * n),
                          montant=Decimal("500"), montant_regle=Decimal("500") if n < 150 else Decimal("0")) for n in range(1, 201)])
        with connection.cursor() as curseur:
            curseur.execute("ANALYZE")
            sql, parametres = self.requete_loyers_en_retard().query.sql_with_params()
            curseur.execute("EXPLAIN QUERY PLAN " + sql, parametres)
            plan = " ".join(ligne[3] for ligne in curseur.fetchall())
        self.assertIn(self.INDEX, plan)

    def test_the_index_does_not_change_which_rents_are_late(self):
        bail = make(FICHE_CONTRAT_BAIL_locat, self.moi, date_debut=datetime.date(2020, 1, 1))
        make(EcheanceLoyer, self.moi, bail=bail, numero=1, montant=Decimal("500"), date_echeance=datetime.date(2026, 1, 5))
        make(EcheanceLoyer, self.moi, bail=bail, numero=2, montant=Decimal("500"), montant_regle=Decimal("500"), date_echeance=datetime.date(2026, 2, 5))
        make(EcheanceLoyer, self.moi, bail=bail, numero=3, montant=Decimal("500"), date_echeance=datetime.date(2027, 2, 5))
        self.assertEqual([e.numero for e in self.requete_loyers_en_retard()], [1])
