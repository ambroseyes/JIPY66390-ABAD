"""Balayage de TOUTES les routes à identifiant : un autre compte, ou un visiteur anonyme, ne doit rien lire ni rien changer.

Pourquoi un balayage et pas des tests écrits à la main : un contrôle d'accès oublié sur UNE vue suffit à ouvrir une faille (accès par
identifiant, IDOR/BOLA). Les tests existants prouvent des vues choisies ; celui-ci parcourt chaque route de l'application qui reçoit un
identifiant, donc une route ajoutée demain sans filtre de compte est détectée sans que personne n'ait à y penser.

Méthode :
- Alice possède, pour CHAQUE modèle de l'application, deux objets dont les textes portent des marqueurs uniques.
- Bob (autre compte) puis un visiteur anonyme demandent chaque route avec les identifiants d'Alice, en GET puis en POST.
- Violations recherchées : un marqueur d'Alice dans la réponse (fuite), un fichier servi (téléchargement interdit), une modification
  de la moindre ligne métier (écriture ou suppression interdite), un e-mail envoyé.
- Chaque route est jouée dans un point de sauvegarde annulé ensuite : une faille sur une route ne fausse pas les suivantes.
- Un témoin vérifie que le détecteur fonctionne : le propriétaire, lui, voit bien ses marqueurs (sinon le test serait vide).

Données entièrement fictives.
"""
import itertools
import re
import shutil
import tempfile
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.core.management.color import no_style
from django.db import connection, transaction
from django.test import TestCase, override_settings
from django.urls import URLPattern, URLResolver, get_resolver
from django.urls.resolvers import RoutePattern

from tests.factories import make
from tests.support_matrice_acces import connecter

EXEMPLAIRES_PAR_MODELE = 2
IDENTIFIANTS_ABSENTS = [0, 999999]
VALEURS_IMPOSEES = {                       # contraintes de la base que la fabrique ne devine pas
    "md_locative.RelanceLoyer": {"niveau": 1, "validee_par": None},
    "md_travaux.FICHE_NUMEROTATION_ORDRE_SERVICE": {"racine_numero": "OS", "dernier_numro": "1"},   # colonnes de 4 caractères
    "abonnements.EvenementAbonnement": {"de_statut": "essai", "vers_statut": "actif"},                # colonnes de 10 caractères (PostgreSQL les applique)
    "abonnements.PaiementRecu": {"devise": "EUR"},                                                    # colonne de 3 caractères
}
CONVERTISSEURS_ENTIERS = {"int"}
APPLICATIONS_EXCLUES = {"audit", "sessions", "admin", "contenttypes", "auth", "staticfiles", "messages"}
# Modèles écartés du balayage : une connexion (`force_login` compris) y écrit par construction, sans rapport avec un identifiant d'adresse.
# L'isolation des sessions a ses propres tests (tests/test_sessions_utilisateur.py : une session d'autrui est un 404).
# Catalogue d'offres : commun à toutes les agences par conception (même liste pour tous), ce n'est pas une donnée d'agence.
MODELES_EXCLUS = {"core.SessionUtilisateur", "abonnements.Plan"}
# IAM-8 : le formulaire d'opération comptable liste les MODULES (accounts.Module) : le catalogue payant de la PLATEFORME (nom, prix, activation), commun à toutes les agences
# par construction, donc pas une donnée d'agence. Seul le nom s'affiche. Décision D-IAM-8 (2026-12-21) : exposition ACCEPTÉE et bornée par cette liste. Les biens, types de bail,
# types de travaux et lieux, eux, sont par agence (B puis D-IAM-8) : leurs pages ont été retirées d'ici. Seul le nom s'affiche ; les fiches restent isolées. Liste ACCEPTÉE et fermée :
# une page de plus fait échouer le test (nouvelle exposition à examiner) ; une page corrigée aussi (la retirer d'ici). Voir docs/DETTES_TECHNIQUES.md D-IAM-8.
EXPOSITIONS_CONNUES = frozenset({
    "XXL-IMMO/md_cptable/od-comptable/ajouter"})
# Inscriptions fermées volontairement (503) tant qu'aucune version des conditions n'est publiée (LEG-10) : ce n'est pas une panne.
INSCRIPTIONS_FERMEES = frozenset({"creation-comptes/", "creer-comptes/particulier", "creer-comptes/pro", "creer-comptes/entreprise"})
MARQUEUR = re.compile(r"marqueur\d+|u\d+@x\.fr")
PARAMETRE = re.compile(r"<(?:(?P<convertisseur>\w+):)?(?P<nom>\w+)>")
TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="xxl-balayage-media-")


def routes_a_parametres(*, sans_parametre=False):
    """(modèle d'adresse, [(convertisseur, nom)]) pour chaque route, et le nombre de routes à expression régulière ignorées.

    `sans_parametre=True` : les routes SANS paramètre à la place (pages de liste, tableaux de bord, recherche…), pour la matrice complète (IAM-8)."""
    trouvees, ignorees = [], 0

    def parcourir(motifs, prefixe=""):
        nonlocal ignorees
        for motif in motifs:
            if isinstance(motif, URLResolver):
                if isinstance(motif.pattern, RoutePattern):
                    parcourir(motif.url_patterns, prefixe + str(motif.pattern))
                else:
                    ignorees += 1
            elif isinstance(motif, URLPattern):
                if not isinstance(motif.pattern, RoutePattern):
                    ignorees += 1
                    continue
                adresse = prefixe + str(motif.pattern)
                parametres = [(m.group("convertisseur") or "str", m.group("nom")) for m in PARAMETRE.finditer(adresse)]
                if bool(parametres) != sans_parametre:
                    trouvees.append((adresse, parametres))

    parcourir(get_resolver().url_patterns)
    return trouvees, ignorees


def modeles_de_l_application():
    racine = str(settings.BASE_DIR)
    return [m for m in apps.get_models()
            if m._meta.app_label not in APPLICATIONS_EXCLUES and m._meta.label not in MODELES_EXCLUS and str(Path(apps.get_app_config(m._meta.app_label).path)).startswith(racine)]


def contenu_des_tables(modeles):
    """Contenu complet de toutes les tables métier : toute modification, même d'un seul champ, le change."""
    return {m._meta.label: list(m.objects.order_by("pk").values_list()) for m in modeles}


def marqueurs_de(modeles):
    trouves = set()
    for modele in modeles:
        for ligne in modele.objects.values_list():
            for valeur in ligne:
                if isinstance(valeur, str) and MARQUEUR.fullmatch(valeur):
                    trouves.add(valeur)
    return trouves


def remettre_les_compteurs_a_un(modeles):
    """Sur PostgreSQL, un compteur d'identifiants survit à l'annulation d'un test : on le ramène à 1 pour que les identifiants
    d'Alice soient 1 et 2 quel que soit l'ordre des tests. Sans effet sur SQLite."""
    with connection.cursor() as curseur:
        for requete in connection.ops.sequence_reset_sql(no_style(), modeles):
            curseur.execute(requete)


def valeurs_speciales(modeles):
    """Valeurs RÉELLES pour les paramètres que « x » ne fait pas aboutir (SEC-04, balayage vacuous sinon) : sans elles, une route à UUID ou à opération nommée
    répond 404 à tout le monde et le balayage la déclare sûre sans l'avoir exercée.

    `__uuid__` : les UUID de toutes les fiches d'Alice dont la clé est un UUID ; `decision` et `operation` : les valeurs que les vues connaissent."""
    from django.db.models import UUIDField
    from md_locative.forms_cycle import FORMULAIRES
    from core.views_taches import DECISIONS
    uuids = [str(pk) for m in modeles if isinstance(m._meta.pk, UUIDField) for pk in m.objects.values_list("pk", flat=True)]
    return {"__uuid__": uuids, "decision": list(DECISIONS), "operation": list(FORMULAIRES)}


def adresses_a_essayer(modele_d_adresse, parametres, identifiants, speciaux=None):
    """Toutes les adresses possibles : chaque paramètre entier prend un des identifiants d'Alice ; un UUID, un des siens ; un paramètre nommé
    dans `speciaux`, ses valeurs connues ; un autre type prend un texte neutre."""
    speciaux = speciaux or {}

    def valeurs(convertisseur, nom):
        if nom in speciaux:
            return speciaux[nom]
        if convertisseur == "uuid" and speciaux.get("__uuid__"):
            return speciaux["__uuid__"]
        return identifiants if convertisseur in CONVERTISSEURS_ENTIERS else ["x"]

    choix = [valeurs(convertisseur, nom) for convertisseur, nom in parametres]
    for combinaison in itertools.product(*choix):
        adresse = modele_d_adresse
        for (_, nom), valeur in zip(parametres, combinaison):
            adresse = PARAMETRE.sub(str(valeur), adresse, count=1)
        yield "/" + adresse


def rattacher_a_l_agence_d_alice(cls):
    """SEC-04 : la fabrique crée une AUTRE organisation pour tout modèle qui porte directement une clé vers l'organisation (tâches, rôles, accès, abonnement…) : ces
    lignes n'étaient donc pas dans l'agence d'Alice, et les balayages ne les exerçaient jamais (un identifiant ou un UUID d'Alice y répondait 404 pour tout le monde).
    On les rattache ici à l'agence d'Alice. Renvoie les modèles qu'une contrainte d'unicité empêche de rattacher (à regarder, jamais tus)."""
    from django.db import IntegrityError
    from core.models import Membre, Organisation
    agence = cls.alice.membre.organisation
    refus = []
    for modele in cls.modeles:
        if modele is Membre or modele is Organisation or modele._meta.label in JOURNAUX_IMMUABLES:
            continue
        for champ in modele._meta.concrete_fields:
            if champ.is_relation and champ.related_model is Organisation and champ.name == "organisation":
                try:
                    with transaction.atomic():
                        modele.objects.exclude(**{champ.name: agence}).update(**{champ.name: agence})
                except IntegrityError:        # un seul exemplaire par agence (ou code unique) : on rattache ligne à ligne ce qui passe, le reste est dit
                    reste = 0
                    for ligne in modele.objects.exclude(**{champ.name: agence}):
                        try:
                            with transaction.atomic():
                                modele.objects.filter(pk=ligne.pk).update(**{champ.name: agence})
                        except IntegrityError:
                            reste += 1
                    if not modele.objects.filter(**{champ.name: agence}).exists():
                        refus.append(f"{modele._meta.label} : aucune ligne rattachable")
                except Exception as erreur:  # noqa: BLE001 - recensé, pas tu
                    refus.append(f"{modele._meta.label} : {type(erreur).__name__}")
    return refus


# Journaux en ajout seul, par conception non modifiables (comptabilité, loyers, historique de bail, événements de compte) : on ne les déplace pas d'agence.
JOURNAUX_IMMUABLES = frozenset({"md_cptable.EcritureComptable", "md_locative.MouvementLoyer", "md_locative.HistoriqueBail", "comptes.EvenementCompte"})


def preparer_donnees_d_alice(cls):
    """Pose sur `cls` les deux comptes (Alice, Bob), deux objets par modèle pour Alice, leurs marqueurs et les routes à identifiant.

    Partagé avec les balayages d'écriture (tests/test_balayage_ecriture.py) : une seule définition de « ce qu'Alice possède »."""
    cls.modeles = modeles_de_l_application()
    remettre_les_compteurs_a_un(cls.modeles)
    cls.alice = User.objects.create_user("alice", "alice@agence-a.fr")
    cls.bob = User.objects.create_user("bob", "bob@agence-b.fr")
    cls.non_crees = []
    for modele in cls.modeles:
        derniere_erreur = None
        for _ in range(EXEMPLAIRES_PAR_MODELE):
            try:
                with transaction.atomic():
                    make(modele, cls.alice, **VALEURS_IMPOSEES.get(modele._meta.label, {}))
            except Exception as erreur:  # noqa: BLE001 - on recense ce que la fabrique ne sait pas construire, sans le taire
                derniere_erreur = erreur
                break
        if not modele.objects.exists():   # un modèle « un seul par compte » garde son unique exemplaire : ce n'est pas un trou
            cls.non_crees.append(f"{modele._meta.label} : {type(derniere_erreur).__name__} {str(derniere_erreur)[:90]}")
    cls.non_rattachees = rattacher_a_l_agence_d_alice(cls)
    cls.marqueurs = marqueurs_de(cls.modeles)
    cls.routes, cls.routes_ignorees = routes_a_parametres()
    cls.identifiants = [1, 2]
    cls.speciaux = valeurs_speciales(cls.modeles)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class BalayageInterComptesTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, TEST_MEDIA_ROOT, True)

    @classmethod
    def setUpTestData(cls):
        preparer_donnees_d_alice(cls)
        cls.avant = contenu_des_tables(cls.modeles)

    def balayer(self, client, methode, identifiants=None, utilisateur=None):
        """Joue chaque route avec les identifiants d'Alice (ou ceux donnés), en tant que `utilisateur` (None : visiteur). Renvoie les violations (texte lisible).

        SEC-04 : le profil est rouvert ET VÉRIFIÉ avant CHAQUE requête (`connecter`) : une route qui ferme la session du client ne fait plus tourner la
        suite du balayage en visiteur sans le dire. Les valeurs réelles de paramètres (UUID, opérations) sont jouées (`speciaux`)."""
        violations = []
        identifiants = self.identifiants if identifiants is None else identifiants
        for modele_d_adresse, parametres in self.routes:
            with transaction.atomic():
                for adresse in adresses_a_essayer(modele_d_adresse, parametres, identifiants, self.speciaux):
                    connecter(client, utilisateur)
                    reponse = client.post(adresse, {}, follow=False) if methode == "post" else client.get(adresse, follow=False)
                    if reponse.status_code == 200 and getattr(reponse, "streaming", False):
                        violations.append(f"{methode.upper()} {adresse} : un fichier est servi")
                    elif not getattr(reponse, "streaming", False):
                        corps = reponse.content.decode("utf-8", "replace")
                        fuite = sorted(set(MARQUEUR.findall(corps)) & self.marqueurs)
                        if fuite:
                            violations.append(f"{methode.upper()} {adresse} ({reponse.status_code}) : données d'Alice visibles {fuite[:2]}")
                if contenu_des_tables(self.modeles) != self.avant:
                    changees = [lib for lib, lignes in contenu_des_tables(self.modeles).items() if lignes != self.avant[lib]]
                    violations.append(f"{methode.upper()} {modele_d_adresse} : modification de {changees}")
                transaction.set_rollback(True)
        return violations

    # --- le détecteur lui-même doit fonctionner -------------------------------------------------------------------------

    def test_the_sweep_actually_covers_routes_and_data(self):
        self.assertGreater(len(self.routes), 150, "le balayage doit couvrir l'essentiel des routes à identifiant")
        self.assertGreater(len(self.marqueurs), 100, "les marqueurs d'Alice doivent exister, sinon le détecteur ne voit rien")
        self.assertEqual(self.non_crees, [], "modèles que la fabrique ne sait pas construire : à traiter, pas à taire")
        self.assertEqual(self.non_rattachees, [], "modèles qu'on n'a pas pu rattacher à l'agence d'Alice : leurs routes ne seraient pas exercées")

    def test_the_detector_sees_the_data_when_the_owner_asks(self):
        self.client.force_login(self.alice)
        vues = 0
        for modele_d_adresse, parametres in self.routes:
            for adresse in adresses_a_essayer(modele_d_adresse, parametres, self.identifiants, self.speciaux):
                reponse = self.client.get(adresse)
                if not getattr(reponse, "streaming", False) and set(MARQUEUR.findall(reponse.content.decode("utf-8", "replace"))) & self.marqueurs:
                    vues += 1
        self.assertGreater(vues, 10, "le propriétaire doit voir ses marqueurs : sinon une réponse vide passerait pour sûre")

    # --- ce que Bob et un anonyme ne doivent jamais pouvoir ---------------------------------------------------------------

    def test_another_account_reads_nothing_by_identifier(self):
        self.assertEqual(self.balayer(self.client, "get", utilisateur=self.bob), [])

    def test_another_account_changes_nothing_by_identifier(self):
        self.assertEqual(self.balayer(self.client, "post", utilisateur=self.bob), [])
        self.assertEqual(mail.outbox, [])

    def test_a_visitor_reads_nothing_by_identifier(self):
        self.assertEqual(self.balayer(self.client, "get"), [])

    def test_a_visitor_changes_nothing_by_identifier(self):
        self.assertEqual(self.balayer(self.client, "post"), [])
        self.assertEqual(mail.outbox, [])

    # --- IAM-8 : les routes SANS identifiant (listes, recherche, tableaux de bord) ne montrent rien d'une autre agence -------------------

    def test_pages_without_identifier_show_nothing_of_another_agency(self):
        routes, _ = routes_a_parametres(sans_parametre=True)
        self.assertGreater(len(routes), 80, "la matrice doit couvrir l'essentiel des pages sans identifiant")
        fuites, erreurs = [], []
        for adresse, _ in routes:
            if "admin" in adresse or "logout" in adresse or "deconnexion" in adresse:
                continue
            with transaction.atomic():
                connecter(self.client, self.bob)       # SEC-04 : profil rouvert et vérifié avant chaque page
                reponse = self.client.get("/" + adresse, follow=False)
                if reponse.status_code >= 500 and adresse not in INSCRIPTIONS_FERMEES:
                    erreurs.append(f"GET /{adresse} : {reponse.status_code}")
                if not getattr(reponse, "streaming", False):
                    trouves = sorted(set(MARQUEUR.findall(reponse.content.decode("utf-8", "replace"))) & self.marqueurs)
                    if trouves:
                        fuites.append(adresse)
                transaction.set_rollback(True)
        self.assertEqual(erreurs, [])
        self.assertEqual(frozenset(fuites), EXPOSITIONS_CONNUES, "une exposition nouvelle (ou corrigée) : mettre à jour EXPOSITIONS_CONNUES et la dette D-IAM-8")

    def test_the_detector_sees_alice_data_on_pages_without_identifier_when_she_asks(self):
        routes, _ = routes_a_parametres(sans_parametre=True)
        self.client.force_login(self.alice)
        vues = sum(1 for adresse, _ in routes if "admin" not in adresse and "logout" not in adresse and "deconnexion" not in adresse
                   and set(MARQUEUR.findall(self.client.get("/" + adresse).content.decode("utf-8", "replace"))) & self.marqueurs)
        self.assertGreater(vues, 5, "sans cela, une page vide passerait pour sûre")

    # --- cas limites : identifiants qui n'existent pas (zéro, très grand) ------------------------------------------------

    def test_absent_identifiers_never_crash_nor_leak_for_another_account(self):
        """Le client de test fait remonter toute exception : une erreur 500 sur un identifiant absent fait échouer ce test."""
        for methode in ("get", "post"):
            with self.subTest(methode=methode):
                self.assertEqual(self.balayer(self.client, methode, IDENTIFIANTS_ABSENTS, utilisateur=self.bob), [])

    def test_absent_identifiers_never_crash_nor_leak_for_a_visitor(self):
        for methode in ("get", "post"):
            with self.subTest(methode=methode):
                self.assertEqual(self.balayer(self.client, methode, IDENTIFIANTS_ABSENTS), [])
