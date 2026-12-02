"""Socle commun des tests du graphe immobilier : deux agences, un bien partagé (table globale), fabriques de fiches."""
import datetime

from django.contrib.auth.models import User
from django.test import TestCase

from core.models import Membre, Organisation, Role
from md_finance.models import FICHE_PRET_IMMOBILIER
from md_GED.models import FICHE_DOCUMENT
from md_locative.models import (EcheanceLoyer, FICHE_BIEN_LOCATIVE_locat, FICHE_CONTRAT_BAIL_locat, FICHE_FOURNISSEUR,
                                FICHE_LOCATAIRE_locat, FICHE_PROPRIETAIRE_locat)
from md_reg.models import FICHE_PROJET_MANDAT
from md_travaux.models import (FICHE_AUTRE_INFOS, FICHE_DEMANDE_AVIS_TRAVAUX, FICHE_DOSSIER_TRAVAUX, FICHE_INTERVENTION,
                               FICHE_ORDRE_SERVICE, FICHE_PROPOSITION_TRAVAUX, FICHE_SINISTRE, FICHE_TYPE_INCIDENT)
from tests.factories import make

AUJOURDHUI = datetime.date(2026, 12, 1)


def jour(mois, quantieme, annee=2026):
    return datetime.date(annee, mois, quantieme)


def membre(nom, agence, role=Role.COLLABORATEUR):
    user = User.objects.create_user(nom, f"{nom}@x.fr")
    Membre.objects.filter(user=user).update(organisation=agence, role=role)
    return user


class BaseGraphe(TestCase):
    def setUp(self):
        self.agence = Organisation.objects.create(nom="Agence A")
        self.autre_agence = Organisation.objects.create(nom="Agence B")
        self.moi = membre("moi", self.agence)
        self.collegue = membre("collegue", self.agence)
        self.lecteur = membre("lecteur", self.agence, Role.LECTURE_SEULE)
        self.etranger = membre("etranger", self.autre_agence, Role.GERANT)
        self.bien = make(FICHE_BIEN_LOCATIVE_locat, self.moi, designation="12 rue des Lilas")

    # --- fabriques
    def dossier(self, owner=None, bien=None, **champs):
        return make(FICHE_DOSSIER_TRAVAUX, owner or self.moi, bien=bien or self.bien, **champs)

    def sinistre(self, owner=None, bien=None, **champs):
        return make(FICHE_SINISTRE, owner or self.moi, bien=bien or self.bien, **champs)

    def pret(self, owner=None, bien=None, **champs):
        return make(FICHE_PRET_IMMOBILIER, owner or self.moi, bien=bien or self.bien, **champs)

    def document(self, owner=None, **champs):
        return make(FICHE_DOCUMENT, owner or self.moi, **champs)

    def bail(self, owner=None, adresse="12 rue des Lilas", **champs):
        return make(FICHE_CONTRAT_BAIL_locat, owner or self.moi, adresse_du_bien=adresse, **champs)

    def mandat(self, owner=None, adresse="12 rue des Lilas", **champs):
        return make(FICHE_PROJET_MANDAT, owner or self.moi, adress_mandat=adresse, **champs)

    def proprietaire(self, owner=None, **champs):
        return make(FICHE_PROPRIETAIRE_locat, owner or self.moi, **champs)

    def locataire(self, owner=None, **champs):
        return make(FICHE_LOCATAIRE_locat, owner or self.moi, **champs)

    def fournisseur(self, nom="Plomberie Martin"):
        return make(FICHE_FOURNISSEUR, self.moi, name=nom)

    def devis(self, dossier, fournisseur, **champs):
        return make(FICHE_PROPOSITION_TRAVAUX, self.moi, dossier_travaux=dossier, fournisseur=fournisseur, **champs)

    def demande_avis(self, dossier, fournisseur, **champs):
        return make(FICHE_DEMANDE_AVIS_TRAVAUX, self.moi, dossier_travaux=dossier, fournisseur=fournisseur, **champs)

    def artisan(self, dossier, sinistre, fournisseur, **champs):
        return make(FICHE_AUTRE_INFOS, self.moi, dossier_travaux=dossier, sinistre=sinistre, artisan=fournisseur, **champs)

    def intervention(self, dossier, sinistre, **champs):
        return make(FICHE_INTERVENTION, self.moi, dossier_travaux=dossier, sinistre=sinistre, **champs)

    def ordre(self, dossier, sinistre, **champs):
        return make(FICHE_ORDRE_SERVICE, self.moi, dossier_travaux=dossier, sinistre=sinistre, **champs)

    def echeance_loyer(self, bail, **champs):
        return make(EcheanceLoyer, self.moi, bail=bail, **champs)

    def type_incident(self, designation="Plomberie"):
        return make(FICHE_TYPE_INCIDENT, self.moi, designation=designation, sinistre=None)

    def types_des(self, relations):
        return {r.type: r for r in relations}
