"""SEC-04 / SEC-15 : refus par défaut. Une route ajoutée sans être classée, ou ouverte à un visiteur sans l'être explicitement, fait échouer ce test.

Trois garde-fous :
1. chaque module de vues qui porte une route est CLASSÉ ci-dessous (authentification, contrôle d'accès, périmètre) : un module nouveau échoue tant qu'on ne l'a pas décidé ;
2. un visiteur (aucune session) reçoit un refus (4xx ou redirection vers la connexion) sur TOUTE route, sauf la liste fermée et motivée `PUBLIQUES` ;
3. chaque route d'administration refuse un compte non « staff ».
La matrice `XXL-Lockimmo_Security/matrices/permissions_matrix_app.csv` est régénérée par `GENERER_MATRICE=1` et vérifiée ici : une route absente du fichier échoue.
"""
import csv
import os
from pathlib import Path

from django.test import TestCase, override_settings
from django.urls import resolve

from core.middleware import BUSINESS_MODULE_PREFIXES, is_financial_route
from tests.support_matrice_acces import inventaire

MATRICE = Path(__file__).resolve().parent.parent / "XXL-Lockimmo_Security" / "matrices" / "permissions_matrix_app.csv"
LOGIN_PREFIXE = "/XXL-IMMO?next="
REFUS = frozenset({400, 401, 403, 404, 405})

# module de vue -> (authentification, contrôle d'accès, périmètre). Aucune valeur par défaut : un module absent échoue.
AGENCE_CENTRAL = ("session", "RolesMiddleware : écriture refusée en lecture seule, suppression réservée au gérant, finance exige finance.consulter", "agence de l'utilisateur (fiches_de_l_agence / perimetre_de)")
MODULES = {
    "abonnements.views": ("aucune (webhook)", "signature HMAC du fournisseur, secret vide = refus, corps borné, CSRF exempté volontairement", "aucun accès aux données ; confirme un paiement"),
    "abonnements.views_offre": ("session", "peut(EQUIPE_GERER) pour changer/résilier/renouveler", "agence de l'utilisateur"),
    "accounts.views": ("mixte (pages d'accès publiques, reste en session)", "connexion/inscription limitées en débit ; mon compte : session", "compte de l'utilisateur"),
    "accounts.views_reacceptation": ("session", "aucun droit particulier (accepter les CGU)", "compte de l'utilisateur"),
    "annonces.views": AGENCE_CENTRAL,
    "comptes.views": ("session", "gérant (peut_dans / est_gerant) évalué dans l'agence visée", "agence de l'utilisateur"),
    "core.health": ("aucune (supervision)", "healthz/readyz sans détail ; metrics exige un jeton en temps constant", "aucune donnée d'agence"),
    "core.views": ("mixte (pages juridiques et invitation publiques)", "équipe : gerant_requis ; invitation : jeton signé", "agence de l'utilisateur"),
    "core.views_agences": ("session", "choix d'agence limité aux adhésions de l'utilisateur", "adhésions de l'utilisateur"),
    "core.views_graphe": AGENCE_CENTRAL,
    "core.views_maintenance": AGENCE_CENTRAL,
    "core.views_sessions": ("session", "sessions du compte seulement (404 sinon)", "compte de l'utilisateur"),
    "core.views_taches": ("session", "DONNEES_LIRE ; décisions : permission portée par la transition du moteur", "agence de l'utilisateur"),
    "django.contrib.auth.views": ("aucune (réinitialisation)", "jeton signé Django à usage unique", "compte désigné par le jeton"),
    "django.views.static": ("aucune (DEBUG seulement)", "absente hors DEBUG ; en production le serveur web", "n/a"),
    "identites.views": ("mixte (fédération)", "state/nonce/PKCE ; liaison : ré-authentification récente", "compte de l'utilisateur"),
    "md_GED.views": AGENCE_CENTRAL,
    "md_conformite.views": AGENCE_CENTRAL,
    "md_conformite.views_preuve": AGENCE_CENTRAL,
    "md_cptable.views": AGENCE_CENTRAL,
    "md_cptable.views_grand_livre": AGENCE_CENTRAL,
    "md_etat_lieu.views": AGENCE_CENTRAL,
    "md_extranet.views": AGENCE_CENTRAL,
    "md_finance.views": AGENCE_CENTRAL,
    "md_finance.views_portefeuille": AGENCE_CENTRAL,
    "md_locative.views": AGENCE_CENTRAL,
    "md_locative.views_cycle": AGENCE_CENTRAL,
    "md_locative.views_entree": AGENCE_CENTRAL,
    "md_locative.views_finance": AGENCE_CENTRAL,
    "md_locative.views_ocr": AGENCE_CENTRAL,
    "md_locative.views_pilotage": AGENCE_CENTRAL,
    "md_locative.views_portail": ("jeton (portail externe) ou session (gestion des accès)", "portail : jeton haché, révocable, expirant, limité en débit ; gestion : RolesMiddleware", "droits du jeton (bail, période, pièces)"),
    "md_locative.views_referentiels": AGENCE_CENTRAL,
    "md_locative.views_solde": AGENCE_CENTRAL,
    "md_reg.views": AGENCE_CENTRAL,
    "md_travaux.views": AGENCE_CENTRAL,
    "profils.views": ("session", "aucun droit particulier (profil personnel)", "compte de l'utilisateur"),
}

# Routes ouvertes à un visiteur : liste FERMÉE et motivée (modèle d'adresse -> raison). Toute autre route doit le refuser.
PUBLIQUES = {
    "": "page de connexion", "XXL-IMMO": "page de connexion",
    "creation-comptes/": "inscription (fermée tant qu'aucune CGU n'est publiée)", "creer-comptes/particulier": "inscription", "creer-comptes/pro": "inscription",
    "creer-comptes/entreprise": "inscription",
    "reinitialiser-mot-de-passe/": "réinitialisation (Django)", "reinitialiser-mot-de-passe/fait/": "réinitialisation (Django)",
    "reinitialiser-mot-de-passe/<uidb64>/<token>/": "réinitialisation : jeton signé", "reinitialisation/reuissi/": "réinitialisation (Django)",
    "conditions-generales/": "texte juridique", "conditions-generales-de-vente/": "texte juridique", "mentions-legales/": "texte juridique",
    "politique-de-confidentialite/": "texte juridique", "dpa/": "texte juridique", "politique-cookies/": "texte juridique",
    "healthz/": "supervision sans détail", "readyz/": "supervision sans détail",
    "identites/inscription/": "fédération : redirige vers la connexion",
}


def sans_admin():
    return [r for r in inventaire() if not r.est_admin and not r.regex]


def methodes_de(route):
    """Méthodes déclarées par la vue (GET par défaut) : `require_*` n'expose pas de liste ; on sonde GET et POST pour toutes."""
    return ("GET", "POST")


def refuse(reponse) -> bool:
    if reponse.status_code in REFUS:
        return True
    return reponse.status_code in (301, 302) and reponse.headers.get("Location", "").startswith(LOGIN_PREFIXE)


@override_settings(DEBUG=False)
class RefusParDefautTests(TestCase):
    def test_every_view_module_carrying_a_route_is_classified(self):
        modules = {r.module for r in sans_admin()}
        self.assertEqual(sorted(modules - set(MODULES)), [], "module de vues nouveau : décider son authentification, son contrôle d'accès et son périmètre dans MODULES")
        self.assertEqual(sorted(set(MODULES) - modules - {"django.views.static"}), [], "module classé mais sans route : retirer la ligne")

    def test_a_visitor_is_refused_on_every_route_except_the_closed_public_list(self):
        ouvertes = []
        for route in sans_admin():
            for methode in methodes_de(route):
                reponse = getattr(self.client, methode.lower())(route.adresse())
                if not refuse(reponse):
                    ouvertes.append((methode, route.modele, reponse.status_code))
        autorisees = {modele for _, modele, _ in ouvertes} - set(PUBLIQUES)
        self.assertEqual(sorted(autorisees), [], "route ouverte à un visiteur sans être déclarée publique : la fermer, ou la motiver dans PUBLIQUES")
        trouvees = {modele for _, modele, _ in ouvertes}
        self.assertEqual(sorted(set(PUBLIQUES) - trouvees), [], "route déclarée publique mais déjà fermée : retirer la ligne (la liste doit rester exacte)")

    def test_the_webhook_is_closed_without_a_valid_signature(self):
        for adresse in ("/paiements/x/notification/", "/paiements/stripe/notification/"):
            reponse = self.client.post(adresse, data=b"{}", content_type="application/json")
            self.assertIn(reponse.status_code, (400, 404, 503), adresse)
        self.assertEqual(self.client.get("/paiements/x/notification/").status_code, 405)

    def test_every_admin_route_refuses_a_visitor_and_a_non_staff_member(self):
        from django.contrib.auth.models import User
        utilisateur = User.objects.create_user("membre", "membre@x.fr")
        admin = [r for r in inventaire() if r.est_admin and not r.regex]
        self.assertGreater(len(admin), 200)
        ouvertes = []
        for profil in (None, utilisateur):
            for route in admin:
                self.client.logout()
                if profil is not None:
                    self.client.force_login(profil)
                reponse = self.client.get(route.adresse())
                # la page de connexion de l'administration est publique par construction (elle sert à se connecter)
                if reponse.status_code == 200 and not route.modele.endswith(("login/", "logout/")):
                    ouvertes.append((getattr(profil, "username", "visiteur"), route.modele))
        self.assertEqual(ouvertes, [])

    def test_every_financial_route_name_is_really_a_route_and_the_set_is_exhaustive_for_loyers_and_reminders(self):
        from core.middleware import FINANCIAL_ROUTE_NAMES
        noms = {r.nom for r in inventaire()}
        self.assertEqual(sorted(FINANCIAL_ROUTE_NAMES - noms), [], "nom de route financière inexistant")
        # toute route de loyers, de règlements, de quittances ou de relances est financière : un oubli ouvrirait des chiffres au rôle sans droit financier
        mots = ("loyer", "reglement", "quittance", "relance", "echeancier")
        oubliees = sorted(r.nom for r in sans_admin() if r.module.startswith("md_locative") and any(m in r.modele for m in mots)
                          and not is_financial_route(resolve("/" + r.adresse().lstrip("/"))) and not r.modele.startswith("XXL-IMMO/md_locative/portail"))
        self.assertEqual(oubliees, [], "route de loyers/règlements/relances non classée financière")

    def test_the_matrix_lists_exactly_the_routes_of_the_application(self):
        if os.environ.get("GENERER_MATRICE"):
            self.skipTest("régénération demandée : voir test_generate_the_matrix")
        with MATRICE.open(encoding="utf-8", newline="") as fichier:
            decrites = {(ligne["route"], ligne["vue"]) for ligne in csv.DictReader(fichier, delimiter=";")}
        attendues = {("/" + r.modele, f"{r.module}.{r.vue}") for r in inventaire() if not r.est_admin}
        self.assertEqual(sorted(attendues - decrites), [], "route absente de la matrice : relancer GENERER_MATRICE=1")
        self.assertEqual(sorted(decrites - attendues), [], "ligne de la matrice sans route : relancer GENERER_MATRICE=1")


# --- génération de la matrice (GENERER_MATRICE=1) ----------------------------------------------------------------------------------------

def _classe(reponse) -> str:
    if refuse(reponse):
        return "refus" if reponse.status_code != 404 else "absent"
    if reponse.status_code >= 500:
        return "erreur"
    return "ok"


def _test_de(route, modules) -> str:
    tests = ["tests/test_acces_refus_par_defaut.py (visiteur, classement)", "tests/test_balayage_inter_comptes.py (autre agence, lecture)",
             "tests/test_balayage_ecriture.py (écriture, lecture seule)"]
    if route.module.startswith(BUSINESS_MODULE_PREFIXES):
        tests.append("tests/test_isolation_scenario.py (deux agences, profils, finance)")
    return " ; ".join(tests)


@override_settings(DEBUG=False)
class GenerationMatriceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from core import roles_agence
        from core.catalogue import DONNEES_ECRIRE, DONNEES_LIRE
        from core.models import Role
        from tests.test_balayage_inter_comptes import preparer_donnees_d_alice
        from tests.test_isolation_scenario import membre_de
        preparer_donnees_d_alice(cls)
        agence_a, agence_b = cls.alice.membre.organisation, cls.bob.membre.organisation
        role = roles_agence.creer(cls.alice, "Sans finance", (DONNEES_LIRE, DONNEES_ECRIRE))
        cls.profils = {
            "visiteur": None, "agence_B_gerant": cls.bob, "agence_A_lecture_seule": membre_de("m-lecteur", agence_a, Role.LECTURE_SEULE),
            "agence_A_sans_finance": membre_de("m-sans-finance", agence_a, Role.LECTURE_SEULE, role),
            "agence_A_collaborateur": membre_de("m-collab", agence_a, Role.COLLABORATEUR), "agence_A_gerant": cls.alice}
        assert agence_b

    def test_generate_the_matrix(self):
        if not os.environ.get("GENERER_MATRICE"):
            self.skipTest("GENERER_MATRICE=1 pour régénérer la matrice")
        from django.db import transaction
        from tests.support_matrice_acces import connecter
        from tests.test_balayage_inter_comptes import PARAMETRE, adresses_a_essayer
        lignes = []
        for route in sorted(sans_admin(), key=lambda r: (r.modele, r.vue)):
            parametres = [(m.group("convertisseur") or "str", m.group("nom")) for m in PARAMETRE.finditer(route.modele)]
            adresse = next(adresses_a_essayer(route.modele, parametres, [1, 2], self.speciaux))
            resultats = {}
            for nom, utilisateur in self.profils.items():
                for methode in ("get", "post"):
                    with transaction.atomic():
                        connecter(self.client, utilisateur)
                        try:
                            reponse = self.client.get(adresse) if methode == "get" else self.client.post(adresse, {})
                            resultats[(nom, methode)] = (_classe(reponse), reponse.status_code)
                        except Exception:  # noqa: BLE001 - une vue qui plante est consignée dans la matrice (500), jamais tue
                            resultats[(nom, methode)] = ("erreur", 500)
                        transaction.set_rollback(True)
            authentification, controle, perimetre = MODULES[route.module]
            for methode in ("get", "post"):
                if all(code == 405 for (_, m), (_, code) in resultats.items() if m == methode):
                    continue
                autorises = [nom for nom in self.profils if resultats[(nom, methode)][0] == "ok"]
                statuts = ";".join(f"{nom}={resultats[(nom, methode)][1]}" for nom in self.profils)
                lignes.append({"route": "/" + route.modele, "methode": methode.upper(), "vue": f"{route.module}.{route.vue}", "nom": route.nom,
                               "authentification": authentification, "controle_acces": controle, "perimetre": perimetre,
                               "profils_autorises_mesures": ",".join(autorises) or "aucun", "statuts_par_profil": statuts,
                               "public_declare": "oui" if route.modele in PUBLIQUES else "non",
                               "financier": "oui" if is_financial_route(resolve(adresse)) else "non", "test": _test_de(route, MODULES)})
        MATRICE.parent.mkdir(parents=True, exist_ok=True)
        with MATRICE.open("w", encoding="utf-8", newline="") as fichier:
            ecrivain = csv.DictWriter(fichier, fieldnames=list(lignes[0]), delimiter=";")
            ecrivain.writeheader()
            ecrivain.writerows(lignes)
        self.assertGreater(len(lignes), 400)
        self.assertEqual([ligne["route"] for ligne in lignes if "=500" in ligne["statuts_par_profil"]], [], "une route répond 500 à un profil : à corriger")
