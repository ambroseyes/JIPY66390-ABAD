"""TEST-08 : balayage des routes d'ÉCRITURE que `test_balayage_inter_comptes` ne joue pas.

Lacunes comblées ici :
- les POST sur les routes SANS paramètre (créations, imports, recherche…) par un compte d'une autre agence, un visiteur, un membre « lecture seule » ;
- une passe « lecture seule » sur les routes À identifiant : un lecteur DE LA MÊME agence qu'Alice ne change rien ;
- les routes à expression régulière que l'énumération ignore : leur liste est fermée et motivée (`ROUTES_REGEX_ACCEPTEES`), une de plus fait échouer.

Règle du contrôle central (`core.middleware.RolesMiddleware`) : sur les modules métier, un POST d'un membre en lecture seule est refusé (403)
avant la vue. Les routes HORS modules métier (`accounts`, `identites`, `abonnements`…) ne sont pas couvertes par ce contrôle : pour elles on
n'exige que l'absence de modification des données d'Alice, et on liste leur nombre (information).

Données entièrement fictives.
"""
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core import mail
from django.db import transaction
from django.test import TestCase, override_settings
from django.urls import Resolver404, resolve

from core.middleware import BUSINESS_MODULE_PREFIXES
from core.models import Membre, Role
from tests.support_matrice_acces import connecter
from tests.test_balayage_inter_comptes import INSCRIPTIONS_FERMEES, adresses_a_essayer, contenu_des_tables, preparer_donnees_d_alice, routes_a_parametres

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="xxl-balayage-ecriture-")
# 403 : refus par le contrôle central. 405 : routes de supervision en lecture seule (healthz, readyz), qui refusent déjà toute méthode d'écriture.
REFUS_ADMIS = frozenset({403, 405})
# Routes qui n'ont pas de sens à rejouer (la déconnexion ferme la session du client de test ; l'administration a ses propres contrôles).
FRAGMENTS_EXCLUS = ("admin", "logout", "deconnexion")
# Routes à expression régulière (ignorées par l'énumération par `path()`), liste FERMÉE : (préfixe, motif, module de la vue, raison).
ROUTES_REGEX_ACCEPTEES = frozenset({
    ("admin/", r"^(?P<app_label>accounts|auth|core|audit|md_reg|md_cptable|md_extranet|md_GED|md_finance|md_travaux|md_locative|md_conformite)/$",
     "django.contrib.admin.sites"),   # liste des modèles d'une application de l'administration : /admin/ exige un compte « staff » (hors périmètre, voir QA_STRATEGY)
    ("admin/", r"(?P<url>.*)$", "django.contrib.admin.sites"),   # redirection de l'administration vers l'adresse avec « / » final : même exigence « staff »
    ("", r"^media/(?P<path>.*)$", "django.views.static"),         # fichiers publics servis par Django SEULEMENT en mode débogage ; en production : le serveur web
})


def routes_a_expression_reguliere():
    """Les routes que l'énumération par `path()` ignore, sous la forme (préfixe, motif, module de la vue)."""
    from django.urls import URLPattern, URLResolver, get_resolver
    from django.urls.resolvers import RoutePattern
    trouvees = set()

    def parcourir(motifs, prefixe=""):
        for motif in motifs:
            if isinstance(motif, URLResolver) and isinstance(motif.pattern, RoutePattern):
                parcourir(motif.url_patterns, prefixe + str(motif.pattern))
            elif isinstance(motif, URLResolver):
                trouvees.add((prefixe, str(motif.pattern), "resolver"))
            elif isinstance(motif, URLPattern) and not isinstance(motif.pattern, RoutePattern):
                trouvees.add((prefixe, str(motif.pattern), motif.callback.__module__))

    parcourir(get_resolver().url_patterns)
    return frozenset(trouvees)


def est_route_metier(adresse: str) -> bool:
    """Vrai si la vue de l'adresse relève des modules métier couverts par le contrôle central des rôles."""
    try:
        return resolve("/" + adresse).func.__module__.startswith(BUSINESS_MODULE_PREFIXES)
    except Resolver404:
        return False


def est_rejouable(adresse: str) -> bool:
    return not any(fragment in adresse for fragment in FRAGMENTS_EXCLUS)


# Libre-service d'un compte sur SES PROPRES lignes (profil, journal de ses authentifications) : une route d'écriture légitime même en lecture seule, car elle ne touche
# aucune donnée d'agence. Table -> colonne qui désigne le compte propriétaire de la ligne. Les lignes des AUTRES comptes restent comparées.
LIBRE_SERVICE_PERSONNEL = {"profils.ProfilUtilisateur": "user_id", "identites.EvenementIdentite": "utilisateur_id"}


def _hors_compte(modele, lignes, champ, utilisateur):
    colonne = [f.attname for f in modele._meta.concrete_fields].index(champ)
    return [ligne for ligne in lignes if utilisateur is None or ligne[colonne] != utilisateur.pk]


def modifications(modeles, avant, utilisateur=None):
    """Libellés des tables dont le contenu diffère de l'instantané `avant` (vide : rien n'a bougé).

    Dans les tables de libre-service personnel, les lignes du compte qui agit sont écartées (il a le droit de s'écrire lui-même)."""
    changees = []
    for modele in modeles:
        libelle, champ = modele._meta.label, LIBRE_SERVICE_PERSONNEL.get(modele._meta.label)
        maintenant, auparavant = list(modele.objects.order_by("pk").values_list()), avant[libelle]
        if champ:
            maintenant, auparavant = (_hors_compte(modele, lignes, champ, utilisateur) for lignes in (maintenant, auparavant))
        if maintenant != auparavant:
            changees.append(libelle)
    return changees


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, PRIVATE_MEDIA_ROOT=TEST_MEDIA_ROOT)
class BalayageEcritureTests(TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(shutil.rmtree, TEST_MEDIA_ROOT, True)

    @classmethod
    def setUpTestData(cls):
        preparer_donnees_d_alice(cls)
        cls.lecteur = User.objects.create_user("lecteur", "lecteur@agence-a.fr")
        Membre.objects.filter(user=cls.lecteur).update(organisation=cls.alice.membre.organisation, role=Role.LECTURE_SEULE)
        cls.lecteur_autre_agence = User.objects.create_user("lecteur-b", "lecteur-b@agence-b.fr")
        Membre.objects.filter(user=cls.lecteur_autre_agence).update(role=Role.LECTURE_SEULE)
        cls.sans_parametre, _ = routes_a_parametres(sans_parametre=True)
        cls.avant = contenu_des_tables(cls.modeles)

    @staticmethod
    def reconnecter(client, utilisateur):
        """Rouvre la session avant CHAQUE route : certaines routes ferment ou renouvellent la session, et sans cela les routes suivantes seraient jouées
        en visiteur (le balayage paraîtrait propre sans rien prouver). La session est créée dans le point de sauvegarde, annulé avec lui."""
        connecter(client, utilisateur)            # SEC-04 : ouvre ET vérifie le profil (visiteur compris)

    def post_sans_parametre(self, client, utilisateur=None):
        """POST à vide sur chaque route sans paramètre rejouable. Renvoie (violations, statuts par adresse, erreurs d'exécution)."""
        violations, statuts, plantages = [], {}, []
        for adresse, _ in self.sans_parametre:
            if not est_rejouable(adresse):
                continue
            with transaction.atomic():
                self.reconnecter(client, utilisateur)
                try:
                    rep = client.post("/" + adresse, {}, follow=False)
                    statuts[adresse] = rep.status_code
                except Exception as erreur:  # noqa: BLE001 - une vue qui plante sur un POST vide est recensée, pas tue
                    plantages.append(f"POST /{adresse} : {type(erreur).__name__} {str(erreur)[:80]}")
                changees = modifications(self.modeles, self.avant, utilisateur)
                if changees:
                    violations.append(f"POST /{adresse} ({statuts.get(adresse)}) : modification de {changees}")
                transaction.set_rollback(True)
        return violations, statuts, plantages

    # --- POST sur les routes sans paramètre ---------------------------------------------------------------------------------

    def test_the_sweep_of_routes_without_identifier_is_not_empty(self):
        rejouables = [a for a, _ in self.sans_parametre if est_rejouable(a)]
        self.assertGreater(len(rejouables), 100)   # mesuré : 115

    def test_another_agency_creates_nothing_by_posting_to_routes_without_identifier(self):
        violations, _, plantages = self.post_sans_parametre(self.client, self.bob)
        self.assertEqual(violations, [])
        self.assertEqual(plantages, [], "une vue qui plante sur un POST vide : à rendre robuste")
        self.assertEqual(mail.outbox, [])

    def test_a_visitor_creates_nothing_by_posting_to_routes_without_identifier(self):
        violations, _, plantages = self.post_sans_parametre(self.client)
        self.assertEqual(violations, [])
        self.assertEqual(plantages, [])
        self.assertEqual(mail.outbox, [])

    def test_a_read_only_member_is_refused_on_every_business_write_route_without_identifier(self):
        for utilisateur in (self.lecteur, self.lecteur_autre_agence):
            with self.subTest(utilisateur=utilisateur.username):
                violations, statuts, plantages = self.post_sans_parametre(self.client, utilisateur)
                self.assertEqual(violations, [])
                self.assertEqual(plantages, [])
                metier = {a: s for a, s in statuts.items() if est_route_metier(a)}
                self.assertGreater(len(metier), 70, "le contrôle central doit couvrir l'essentiel des routes d'écriture")
                self.assertEqual({a: s for a, s in metier.items() if s not in REFUS_ADMIS}, {}, "route métier non refusée à un membre en lecture seule")
                self.assertEqual(mail.outbox, [])

    # --- lecture seule sur les routes à identifiant : un lecteur de la MÊME agence ne change rien ----------------------------------

    def test_a_read_only_member_of_the_same_agency_changes_nothing_by_identifier(self):
        violations, non_refusees = [], []
        for modele_d_adresse, parametres in self.routes:
            with transaction.atomic():
                for adresse in adresses_a_essayer(modele_d_adresse, parametres, self.identifiants, self.speciaux):
                    connecter(self.client, self.lecteur)
                    reponse = self.client.post(adresse, {}, follow=False)
                    if est_route_metier(adresse.lstrip("/")) and reponse.status_code not in REFUS_ADMIS:
                        non_refusees.append(f"POST {adresse} : {reponse.status_code}")
                changees = modifications(self.modeles, self.avant, self.lecteur)
                if changees:
                    violations.append(f"POST {modele_d_adresse} : modification de {changees}")
                transaction.set_rollback(True)
        self.assertEqual(violations, [])
        self.assertEqual(non_refusees, [], "route métier à identifiant non refusée à un membre en lecture seule")
        self.assertEqual(mail.outbox, [])

    # --- routes à expression régulière : liste fermée et motivée ---------------------------------------------------------------

    def test_ignored_regex_routes_are_exactly_the_justified_list(self):
        trouvees = routes_a_expression_reguliere()
        # La route des médias n'existe qu'en mode débogage (absente pendant `manage.py test`, où DEBUG est forcé à faux) : elle est acceptée mais facultative.
        self.assertLessEqual(trouvees, ROUTES_REGEX_ACCEPTEES, "une route à expression régulière nouvelle : la motiver dans ROUTES_REGEX_ACCEPTEES")
        self.assertGreaterEqual(len(trouvees), 2, "les deux routes de l'administration doivent toujours être vues")
        self.assertEqual(self.routes_ignorees, len(trouvees), "le compteur du balayage ne doit pas dépasser la liste motivée")

    def test_the_admin_is_closed_to_a_member_who_is_not_staff(self):
        self.client.force_login(self.bob)
        for adresse in ("/admin/", "/admin/core/", "/admin/core/organisation/"):
            with self.subTest(adresse=adresse):
                self.assertIn(self.client.get(adresse).status_code, (302, 403, 404))
                self.assertIn(self.client.post(adresse, {}).status_code, (302, 403, 404))
        self.assertEqual(modifications(self.modeles, self.avant), [])

    def test_closed_registrations_are_not_a_hidden_error(self):
        """Les inscriptions fermées (503) ne sont pas une panne : liste héritée du balayage, vérifiée ici pour qu'elle ne grossisse pas."""
        self.assertLessEqual(len(INSCRIPTIONS_FERMEES), 4)
