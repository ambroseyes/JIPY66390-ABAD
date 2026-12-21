"""Données de démo des modules de gestion : propriétaires, mandats, documents, travaux, extranet."""
from decimal import Decimal

from django.core.files.base import ContentFile

from core.demo.outils import dans, obtenir
from core.models import Membre
from md_extranet.models import FICHE_EXTRANET
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from md_locative.loyers import generer_echeances
from md_locative.models import (
    TYPE_BAIL,
    FICHE_BIEN_LOCATIVE_locat,
    FICHE_CONTRAT_BAIL_locat,
    FICHE_LOCATAIRE_locat,
    FICHE_LOCATION_locat,
    FICHE_PROPRIETAIRE_locat,
    RelanceLoyer,
)
from md_locative.relances import rediger_relance
from md_reg.models import FICHE_AUTRE_INFOS, FICHE_PROJET_MANDAT
from md_travaux.models import FICHE_DOSSIER_TRAVAUX, FICHE_TYPE_TRAVAUX

ADRESSE_FICTIVE = "12 rue de l'Exemple, 00000 Ville-Test"
PROPRIETAIRES = (
    ("sci-les-tilleuls", "SCI Les Tilleuls (exemple)"), ("alain-exemple", "M. Alain Exemple"),
    ("claire-modele", "Mme Claire Modèle"), ("indivision-test", "Indivision Test-Dupont"),
    ("sarl-horizon", "SARL Horizon Démo"),
)
# (clé, nom, e-mail, téléphone) : domaine réservé demo.example, téléphones de la tranche 01 99 00 réservée à la fiction.
LOCATAIRES = (
    ("lea-exemple", "Mme Léa Exemple", "lea-exemple@demo.example", "01 99 00 12 01"),
    ("karim-modele", "M. Karim Modèle", "karim-modele@demo.example", "01 99 00 12 02"),
    ("famille-test", "Famille Test-Martin", "famille-test@demo.example", ""),
    ("sans-courriel", "M. Paul Sans-Courriel", "", "01 99 00 12 04"),
)
LOCATAIRES_TEMOIN = (("nora-temoin", "Mme Nora Témoin", "nora-temoin@demo.example", "01 99 00 12 05"),)
TYPES_DE_BAIL = ("Bail d'habitation vide (démo)", "Bail meublé (démo)", "Bail commercial (démo)")
LIEUX = ("Appartement T3 – Les Tilleuls (démo)", "Local commercial – rue de l'Exemple (démo)")
BIENS = ("Lot 12 – 2e étage (démo)", "Garage n°4 (démo)", "Boutique en rez-de-chaussée (démo)")
TYPES_DE_TRAVAUX = ("Plomberie (démo)", "Électricité (démo)", "Toiture (démo)")
CONTENU_DOCUMENT = "Document de démonstration.\nToutes les données de cette plateforme sont fictives.\n"


PROPRIETAIRES_TEMOIN = (  # noms différents : l'agence témoin doit se distinguer au premier coup d'œil
    ("beatrice-temoin", "Mme Béatrice Témoin"), ("sci-horizon-temoin", "SCI Horizon Témoin"),
)


def proprietaires(responsable, liste):
    return [obtenir(FICHE_PROPRIETAIRE_locat, {"user": responsable, "email": f"{slug}@demo.example"},
                    name=nom, adress=ADRESSE_FICTIVE) for slug, nom in liste]


def locataires(responsable, liste):
    """Clé naturelle : le nom dans l'agence (l'e-mail est facultatif, donc inutilisable comme clé)."""
    return [obtenir(FICHE_LOCATAIRE_locat, {"user": responsable, "name": nom}, email=email, telephone=telephone,
                    adress=ADRESSE_FICTIVE) for _, nom, email, telephone in liste]


def _regler(bail, mode):
    """Règlements de démonstration des mois échus : tous (sauf le dernier : en retard), un seul partiel, ou aucun."""
    echus = list(bail.echeances_loyer.filter(date_echeance__lt=dans(0)).order_by("numero"))
    if mode == "retard":
        regles = echus[:-1]
        if echus:  # le dernier mois échu reste impayé : un brouillon de première relance l'attend (à relire, jamais envoyé)
            objet, corps = rediger_relance(echus[-1], 1, dans(0))
            RelanceLoyer.objects.get_or_create(echeance=echus[-1], niveau=1, defaults={
                "user": bail.user, "objet": objet, "corps": corps})
    elif mode == "tout":
        regles = echus
    else:
        regles = []
    for echeance in regles:
        echeance.montant_regle, echeance.date_dernier_reglement = echeance.montant, echeance.date_echeance
        echeance.save(update_fields=["montant_regle", "date_dernier_reglement"])
    if mode == "partiel":  # un mois échu réglé en partie (donc en retard) et un acompte sur le prochain (donc partiel)
        prochaine = bail.echeances_loyer.filter(date_echeance__gte=dans(0)).order_by("numero").first()
        for echeance, montant, date in ((echus[0] if echus else None, "200.00", None), (prochaine, "100.00", dans(0))):
            if echeance is not None:
                echeance.montant_regle = Decimal(montant)
                echeance.date_dernier_reglement = date or echeance.date_echeance
                echeance.save(update_fields=["montant_regle", "date_dernier_reglement"])


def baux(responsable, locataires_, proprietaires_, complet):
    """Un bail en cours, un avec colocataire, un terminé, un à venir : de quoi voir chaque statut.

    Les colocataires ne sont posés qu'à la création du bail : un testeur qui en retire un ne le voit pas revenir.
    """
    plan = [  # référence, rang du locataire, colocataires (rangs), début, fin, loyer, règlements
        ("BAIL-DEMO-01", 0, (), -200, 165, "720.00", "retard"),
        ("BAIL-DEMO-02", 1, (2,), -30, 700, "950.00", "partiel"),
        ("BAIL-DEMO-03", 3, (), -500, -20, "540.00", "tout"),
        ("BAIL-DEMO-04", 2, (), 15, None, "610.00", None),
    ]
    if not complet:  # l'agence témoin se distingue au premier coup d'œil : autre référence, un seul bail
        plan = [("BAIL-TEMOIN-01", 0, (), -90, 270, "480.00", "tout")]
    creees = []
    for reference, rang, colocs, debut, fin, loyer, reglements in plan:
        bail, cree = FICHE_CONTRAT_BAIL_locat.objects.get_or_create(
            user=responsable, designation=reference,
            defaults={"locataire": locataires_[rang % len(locataires_)], "proprietaire": proprietaires_[rang % len(proprietaires_)],
                      "adresse_du_bien": ADRESSE_FICTIVE, "date_debut": dans(debut), "date_fin": None if fin is None else dans(fin),
                      "loyer_mensuel": Decimal(loyer), "charges_mensuelles": Decimal("60.00"), "depot_garantie": Decimal(loyer),
                      "nature": "habitation"})
        if cree:  # tout ce qui suit n'est posé qu'à la création : un testeur qui modifie ne voit rien revenir
            bail.colocataires.set([locataires_[c % len(locataires_)] for c in colocs])
            generer_echeances(bail)
            _regler(bail, reglements)
        creees.append(bail)
    return creees


def agence_du_responsable(responsable):
    """Identifiant de l'agence du responsable (sa plus ancienne adhésion) : les référentiels sont PAR AGENCE depuis D-IAM-8."""
    return Membre.objects.filter(user=responsable).order_by("pk").values_list("organisation_id", flat=True).first()


def lieux_et_biens(responsable):
    """Lieux, biens et types de bail de démo DE L'AGENCE du responsable : chaque agence a ses propres exemplaires, jamais partagés."""
    agence = agence_du_responsable(responsable)
    lieux = [obtenir(FICHE_LOCATION_locat, {"name": nom, "organisation_id": agence}) for nom in LIEUX]
    biens = [obtenir(FICHE_BIEN_LOCATIVE_locat, {"designation": nom, "organisation_id": agence}) for nom in BIENS]
    baux = [obtenir(TYPE_BAIL, {"designation": nom, "organisation_id": agence}) for nom in TYPES_DE_BAIL]
    return lieux, biens, baux


def mandats(responsable, collegue, proprietaires_, baux, complet):
    """Un mandat expiré, un qui expire bientôt, un en cours, un projet : de quoi voir les alertes de l'accueil."""
    plan = [
        ("MAN-DEMO-001", 0, -377, -12, True, "Mandat arrivé à échéance : à renouveler.", responsable),
        ("MAN-DEMO-002", 1, -345, 20, True, "Échéance dans vingt jours.", collegue or responsable),
        ("MAN-DEMO-003", 2, -60, 305, True, "Mandat en cours.", responsable),
        ("PRJ-DEMO-004", 3, -5, 360, False, "Projet de mandat : à transformer en mandat.", responsable),
        ("MAN-DEMO-005", 4, -200, 165, True, "Mandat de gestion locative.", responsable),
    ]
    creees = []
    for numero, rang, debut, fin, est_mandat, observation, auteur in (plan if complet else plan[2:3]):
        mandat = obtenir(
            FICHE_PROJET_MANDAT, {"user": auteur, "numero_projet_mandat": numero},
            proprio_mandat=proprietaires_[rang % len(proprietaires_)], adress_mandat=ADRESSE_FICTIVE,
            date_deb=dans(debut), date_fin=dans(fin), observations=observation, is_mandat=est_mandat)
        obtenir(FICHE_AUTRE_INFOS, {"projet_mandat": mandat}, type_bail=baux[rang % len(baux)],
                taux_ht="8", taux_tva="20", base_calcul="loyer")
        creees.append(mandat)
    return creees


def documents(responsable, collegue, proprietaires_, etiquette, complet):
    classeurs = [obtenir(FICHE_CLASSEUR, {"user": responsable, "name": nom}) for nom in
                 (("Mandats (démo)", "Baux (démo)", "Factures travaux (démo)") if complet else ("Documents (démo)",))]
    plan = [("Mandat MAN-DEMO-001 signé", 0, 0, responsable), ("Bail appartement Les Tilleuls", 1, 0, responsable),
            ("Facture plomberie TRV-DEMO-001", 2, 1, responsable), ("État des lieux d'entrée", 1, 2, responsable),
            ("Mandat MAN-DEMO-002 (projet)", 0, 1, collegue or responsable)]
    for nom, rang_classeur, rang_proprietaire, auteur in (plan if complet else plan[:1]):
        # Le nom d'un document est unique dans toute l'application : l'étiquette de l'agence le distingue.
        titre = f"{nom} – {etiquette}"
        obtenir(FICHE_DOCUMENT, {"user": auteur, "name": titre},
                classeur=classeurs[rang_classeur % len(classeurs)],
                proprietaire=proprietaires_[rang_proprietaire % len(proprietaires_)],
                fichier=ContentFile(CONTENU_DOCUMENT.encode("utf-8"), name="document-demo.txt"))


def travaux(responsable, proprietaires_, complet):
    agence = agence_du_responsable(responsable)
    types = [obtenir(FICHE_TYPE_TRAVAUX, {"designation": nom, "organisation_id": agence}) for nom in TYPES_DE_TRAVAUX]
    lieux, biens, _ = lieux_et_biens(responsable)
    plan = [
        ("TRV-DEMO-001", "Remplacement de la chaudière – Les Tilleuls", "en_cours", 0, -40, -5, False),
        ("TRV-DEMO-002", "Réfection du tableau électrique", "terminee", 1, -120, -80, True),
        ("TRV-DEMO-003", "Réparation de la toiture – local commercial", "prevision", 2, 30, 60, False),
    ]
    for reference, designation, statut, rang, debut, fin, termine in (plan if complet else plan[:1]):
        obtenir(FICHE_DOSSIER_TRAVAUX, {"user": responsable, "reference_travaux": reference},
                designation=designation, statut=statut, type_travaux=types[rang], date_deb=dans(debut),
                date_fin=dans(fin), fin_travaux=termine, proprietaire=proprietaires_[rang % len(proprietaires_)],
                location=lieux[rang % len(lieux)], bien=biens[rang % len(biens)],
                description_travaux="Dossier fictif de démonstration.")


def espaces_proprietaires(responsable, complet):
    plan = [("Espace propriétaires – Cabinet Démo", 100000001), ("Espace locataires – Cabinet Démo", 100000002)]
    for rang, (enseigne, telephone) in enumerate(plan if complet else plan[:1], start=1):
        obtenir(FICHE_EXTRANET, {"user": responsable, "nom_enseigne": enseigne},
                adresse=ADRESSE_FICTIVE, code_postal="00000", ville="Ville-Test", pays="France", tel=telephone,
                email=f"contact{rang}@demo.example", presentation="Espace de démonstration (données fictives).")
