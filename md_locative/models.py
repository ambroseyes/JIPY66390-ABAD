from decimal import Decimal

from django.db import models
from django.db.models.functions import Lower
from django.contrib.auth.models import User

from core.immuable import ImmuabiliteError, ModeleImmuable
from md_extranet.models import FICHE_EXTRANET
from core.models import FichierControle, RattacheAUneAgence
from md_GED.storage import chemin_document, stockage_prive


        

class FICHE_PROPRIETAIRE_locat(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="proprietaires",
        verbose_name="Compte auquel appartient la fiche",
        null=True,
        blank=True,
        editable=False,
    )
    name = models.CharField("Nom de propriétaire", max_length=200)
    adress = models.TextField("Adresse", null=True, blank=True)
    email = models.EmailField("Adresse e-mail", max_length=254)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "email"], name="proprietaire_email_unique_par_compte"),
        ]

    def __str__(self):
        return self.name



class FICHE_LOCATAIRE_locat(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="locataires",
        verbose_name="Compte auquel appartient la fiche",
        null=True,
        blank=True,
        editable=False,
    )
    name = models.CharField("Nom du locataire", max_length=200)
    # Facultatifs : hypothèses de départ, à confirmer avec de vrais utilisateurs.
    email = models.EmailField("Adresse e-mail", max_length=254, blank=True, default="")
    telephone = models.CharField("Téléphone", max_length=30, blank=True, default="")
    adress = models.TextField("Adresse", null=True, blank=True)

    class Meta:
        constraints = [
            # Unique par compte, mais plusieurs locataires sans e-mail restent possibles.
            models.UniqueConstraint(fields=["user", "email"], condition=~models.Q(email=""),
                                    name="locataire_email_unique_par_compte"),
        ]

    def __str__(self):
        return self.name

class FICHE_LOCATION_locat(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    """Lieu (location) : référentiel PROPRE À UNE AGENCE (D-IAM-8), comme le bien."""
    name = models.CharField("Nom de la location", max_length=200)

    class Meta:
        constraints = [models.UniqueConstraint(Lower("name"), "organisation", name="location_nom_unique_par_agence")]

    def __str__(self):
        return self.name


class FICHE_FOURNISSEUR(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    name = models.CharField("Nom de l'artisan", max_length=200)

    def __str__(self):
        return self.name



class FICHE_CONTACT_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    name = models.CharField("Nom du contact", max_length=200)

    def __str__(self):
        return self.name


class FICHE_BIEN_LOCATIVE_locat(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    """Bien : référentiel PROPRE À UNE AGENCE (B). Sans auteur : l'agence est posée par la vue ; vide = reprise ambiguë, invisible."""
    designation = models.CharField("Désignation du bien", max_length=200)

    class Meta:
        constraints = [models.UniqueConstraint(Lower("designation"), "organisation", name="bien_designation_unique_par_agence")]

    def __str__(self):
        return self.designation


class TYPE_BAIL(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    """Type de bail : référentiel PROPRE À UNE AGENCE (B), comme le bien."""
    designation = models.CharField("Désignation", max_length=50)

    class Meta:
        constraints = [models.UniqueConstraint(Lower("designation"), "organisation", name="type_bail_designation_unique_par_agence")]

    def __str__(self):
        return self.designation


class FICHE_IMMEUBLE_locat(models.Model):  # noqa: N801 - nom historique : table et migrations en dépendent
    designation = models.CharField("Désignation", 
        max_length=50)    

    def __str__(self):
        return self.designation



class FICHE_CONTRAT_BAIL_locat(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    """Un bail : un locataire principal, des colocataires facultatifs, une période et un loyer.

    Hypothèses de départ (aucun entretien client) : le bien est décrit en texte libre, la nature est une liste fixe,
    le propriétaire et la date de fin sont facultatifs. Les colonnes qui n'existaient pas sont nulles en base pour
    les anciennes lignes ; le formulaire exige les champs utiles.
    """
    STATUT_A_VENIR, STATUT_EN_COURS, STATUT_TERMINE, STATUT_INCOMPLET = "À venir", "En cours", "Terminé", "À compléter"
    NATURES = [("habitation", "Habitation (vide)"), ("meuble", "Habitation meublée"),
               ("commercial", "Commercial"), ("autre", "Autre")]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="baux", verbose_name="Compte auquel appartient la fiche",
        null=True, blank=True, editable=False,
    )
    designation = models.CharField("Référence du bail", max_length=200)
    nature = models.CharField("Nature du bail", max_length=20, choices=NATURES, default="habitation")
    # PROTECT : un locataire lié à un bail (même terminé) ne disparaît pas en silence avec son historique.
    locataire = models.ForeignKey(
        FICHE_LOCATAIRE_locat, on_delete=models.PROTECT, related_name="baux", verbose_name="Locataire principal",
        null=True, blank=True,
    )
    colocataires = models.ManyToManyField(
        FICHE_LOCATAIRE_locat, related_name="baux_en_colocation", verbose_name="Colocataires", blank=True,
    )
    proprietaire = models.ForeignKey(
        FICHE_PROPRIETAIRE_locat, on_delete=models.PROTECT, related_name="baux", verbose_name="Propriétaire",
        null=True, blank=True,
    )
    adresse_du_bien = models.CharField("Adresse du bien loué", max_length=255, blank=True, default="")
    date_debut = models.DateField("Date de début", null=True, blank=True)
    date_fin = models.DateField("Date de fin (vide : durée indéterminée)", null=True, blank=True)
    loyer_mensuel = models.DecimalField("Loyer mensuel (€)", max_digits=10, decimal_places=2, default=0)
    charges_mensuelles = models.DecimalField("Charges mensuelles (€)", max_digits=10, decimal_places=2, default=0)
    depot_garantie = models.DecimalField("Dépôt de garantie (€)", max_digits=10, decimal_places=2, default=0)
    # INV-06 : cycle de vie explicite (machine `md_locative.cycle_bail`), en plus du statut calculé par les dates. Jamais modifiés à la main.
    ETAT_EN_VIGUEUR, ETAT_SORTI, ETAT_DEPOT_RESTITUE, ETAT_ARCHIVE = "en_vigueur", "sorti", "depot_restitue", "archive"
    ETATS_CYCLE = [(ETAT_EN_VIGUEUR, "En vigueur"), (ETAT_SORTI, "Locataire sorti"), (ETAT_DEPOT_RESTITUE, "Dépôt de garantie restitué"),
                   (ETAT_ARCHIVE, "Archivé")]
    etat_cycle = models.CharField("Étape du cycle de vie", max_length=20, choices=ETATS_CYCLE, default=ETAT_EN_VIGUEUR, editable=False)
    date_sortie = models.DateField("Date de sortie du locataire", null=True, blank=True, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "designation"], name="bail_reference_unique_par_compte"),
            models.CheckConstraint(
                condition=models.Q(date_fin__isnull=True) | models.Q(date_debut__isnull=True)
                | models.Q(date_fin__gte=models.F("date_debut")),
                name="bail_fin_apres_debut"),
            models.CheckConstraint(condition=models.Q(loyer_mensuel__gte=0), name="bail_loyer_positif"),
            models.CheckConstraint(condition=models.Q(charges_mensuelles__gte=0), name="bail_charges_positives"),
            models.CheckConstraint(condition=models.Q(depot_garantie__gte=0), name="bail_depot_garantie_positif"),
        ]

    def statut(self, aujourd_hui):
        """À venir, en cours (le jour de fin compris) ou terminé ; « à compléter » si la date de début manque."""
        if self.date_debut is None:
            return self.STATUT_INCOMPLET
        if aujourd_hui < self.date_debut:
            return self.STATUT_A_VENIR
        if self.date_fin is not None and aujourd_hui > self.date_fin:
            return self.STATUT_TERMINE
        return self.STATUT_EN_COURS

    def __str__(self):
        return self.designation




class EcheanceLoyer(RattacheAUneAgence):
    """Un mois de loyer d'un bail : ce qui est dû (loyer + charges à la génération) et ce qui a été réglé.

    Hypothèses de départ (aucun entretien client) : règlement partiel autorisé, trop-perçu refusé ; seul le cumul
    réglé et la date du dernier règlement sont conservés (pas de journal de versements : une quittance par
    règlement partiel demandera de le revoir). Un bail dont une échéance a un règlement ne se supprime pas.
    """
    STATUT_REGLE, STATUT_PARTIEL, STATUT_EN_RETARD, STATUT_A_VENIR = "Réglé", "Partiel", "En retard", "À venir"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="echeances_loyer",
                             verbose_name="Compte auquel appartient la fiche", null=True, blank=True, editable=False)
    bail = models.ForeignKey(FICHE_CONTRAT_BAIL_locat, on_delete=models.PROTECT, related_name="echeances_loyer",
                             verbose_name="Bail")
    numero = models.PositiveIntegerField("Numéro de l'échéance")
    date_echeance = models.DateField("Date d'échéance")
    montant = models.DecimalField("Montant dû (€)", max_digits=10, decimal_places=2)
    # Détail du moment de la génération (une quittance doit distinguer loyer et charges) ; nul pour les lignes
    # créées avant que le détail soit conservé : la quittance n'en invente alors aucun.
    loyer = models.DecimalField("Dont loyer (€)", max_digits=10, decimal_places=2, null=True, blank=True)
    charges = models.DecimalField("Dont charges (€)", max_digits=10, decimal_places=2, null=True, blank=True)
    montant_regle = models.DecimalField("Montant réglé (€)", max_digits=10, decimal_places=2, default=0)
    date_dernier_reglement = models.DateField("Date du dernier règlement", null=True, blank=True)

    class Meta:
        ordering = ["bail", "numero"]
        # PERF-2 : les loyers EN RETARD d'une agence (accueil, relances, indicateurs, propositions) filtrent « non soldé » ET « date passée ». Sans cet
        # index, le plan SQLite parcourait toute la table ; avec lui, seule la part non soldée de l'agence est lue (preuve : tests/test_performance_requetes.py).
        indexes = [models.Index(fields=["organisation", "date_echeance"], condition=models.Q(montant_regle__lt=models.F("montant")),
                                name="echeance_loyer_impayes")]
        constraints = [
            models.UniqueConstraint(fields=["bail", "numero"], name="echeance_loyer_numero_unique_par_bail"),
            models.UniqueConstraint(fields=["bail", "date_echeance"], name="echeance_loyer_date_unique_par_bail"),
            models.CheckConstraint(condition=models.Q(montant__gte=0), name="echeance_loyer_montant_positif"),
            models.CheckConstraint(condition=models.Q(montant_regle__gte=0), name="echeance_loyer_regle_positif"),
            models.CheckConstraint(condition=models.Q(montant_regle__lte=models.F("montant")),
                                   name="echeance_loyer_pas_de_trop_percu"),
            # Tolérance d'un demi-centime : SQLite additionne en virgule flottante (0,10 + 0,20 n'y vaut pas 0,30).
            models.CheckConstraint(
                condition=models.Q(loyer__isnull=True) | models.Q(charges__isnull=True) | (
                    models.Q(montant__gte=models.F("loyer") + models.F("charges") - models.Value(Decimal("0.005")))
                    & models.Q(montant__lte=models.F("loyer") + models.F("charges") + models.Value(Decimal("0.005")))),
                name="echeance_loyer_total_egal_detail"),
        ]

    @property
    def reste_a_payer(self):
        return self.montant - self.montant_regle

    def statut(self, aujourd_hui):
        """Réglé ; sinon en retard si la date est passée (règlement partiel compris) ; sinon partiel ou à venir."""
        if self.montant_regle >= self.montant:
            return self.STATUT_REGLE
        if self.date_echeance < aujourd_hui:
            return self.STATUT_EN_RETARD
        return self.STATUT_PARTIEL if self.montant_regle > 0 else self.STATUT_A_VENIR

    def __str__(self):
        return f"Échéance n°{self.numero} du bail {self.bail.designation}"


class ReglementRefuseError(ImmuabiliteError):
    """Un règlement ou une annulation refusé, avec son motif lisible (jamais une valeur de donnée personnelle)."""


class MouvementLoyer(RattacheAUneAgence, ModeleImmuable):
    """Une ligne immuable du journal des règlements d'une échéance : un règlement (+) ou une annulation (−).

    Le cumul `EcheanceLoyer.montant_regle` reste la lecture rapide ; ce journal en est la preuve. Un règlement ne se modifie ni ne se
    supprime : une erreur se corrige par une annulation, liée au règlement qu'elle annule (une seule fois). Une annulation sans lien
    (`annule` vide) efface le solde réglé AVANT l'existence du journal. `cle_idempotence` rend l'enregistrement rejouable sans doublon.
    """
    REGLEMENT, ANNULATION = "reglement", "annulation"
    SENS = [(REGLEMENT, "Règlement"), (ANNULATION, "Annulation")]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="mouvements_loyer", null=True, blank=True, editable=False,
                             verbose_name="Compte auquel appartient la fiche")
    echeance = models.ForeignKey(EcheanceLoyer, on_delete=models.PROTECT, related_name="mouvements", verbose_name="Échéance")
    sens = models.CharField("Sens", max_length=12, choices=SENS)
    montant = models.DecimalField("Montant (€)", max_digits=10, decimal_places=2)
    date_valeur = models.DateField("Date de valeur")
    cle_idempotence = models.CharField("Clé d'idempotence", max_length=100, blank=True)
    annule = models.OneToOneField("self", on_delete=models.PROTECT, null=True, blank=True, related_name="annulation",
                                  verbose_name="Règlement annulé")
    motif = models.CharField("Motif", max_length=200, blank=True)
    saisi_par = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+", verbose_name="Saisi par")
    cree_le = models.DateTimeField("Enregistré le", auto_now_add=True)

    erreur_immuabilite = ReglementRefuseError

    class Meta:
        ordering = ["date_valeur", "pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(montant__gt=0), name="mouvement_loyer_montant_positif"),
            models.CheckConstraint(condition=models.Q(sens__in=["reglement", "annulation"]), name="mouvement_loyer_sens_connu"),
            models.CheckConstraint(condition=models.Q(sens="annulation") | models.Q(annule__isnull=True),
                                   name="mouvement_loyer_seule_une_annulation_annule"),
            models.UniqueConstraint(fields=["echeance", "cle_idempotence"], condition=~models.Q(cle_idempotence=""),
                                    name="mouvement_loyer_cle_unique_par_echeance"),
        ]

    def __str__(self):
        return f"{self.get_sens_display()} de {self.montant} € le {self.date_valeur}"


class RelanceLoyer(RattacheAUneAgence):
    """Une relance (brouillon puis envoyée) pour un mois de loyer en retard : deux niveaux au plus, un par mois.

    Hypothèses de départ (aucun entretien client, aucune validation juridique) : rappel amiable puis second rappel, sans
    aucun langage juridique ; le texte est un brouillon que la personne relit et modifie. Une relance envoyée fait partie
    de l'historique : elle n'est ni modifiable ni supprimable.
    """
    STATUT_BROUILLON, STATUT_ENVOYEE = "brouillon", "envoyee"
    STATUTS = [(STATUT_BROUILLON, "Brouillon"), (STATUT_ENVOYEE, "Envoyée")]
    MODES = [("", "—"), ("manuel", "Marquée envoyée à la main"), ("email", "Envoyée par e-mail")]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="relances_loyer",
                             verbose_name="Compte auquel appartient la fiche", null=True, blank=True, editable=False)
    echeance = models.ForeignKey(EcheanceLoyer, on_delete=models.PROTECT, related_name="relances", verbose_name="Loyer relancé")
    niveau = models.PositiveSmallIntegerField("Niveau de la relance")
    objet = models.CharField("Objet", max_length=200)
    corps = models.TextField("Texte")
    statut = models.CharField("Statut", max_length=10, choices=STATUTS, default=STATUT_BROUILLON)
    mode_envoi = models.CharField("Mode d'envoi", max_length=10, choices=MODES, blank=True, default="")
    date_envoi = models.DateField("Date d'envoi", null=True, blank=True)
    cree_le = models.DateTimeField("Créée le", auto_now_add=True)
    # Phase 7 (P7.1) : un brouillon peut être PROPOSÉ automatiquement ; il ne peut alors être envoyé qu'après validation par une personne.
    proposee_automatiquement = models.BooleanField("Proposée automatiquement", default=False, editable=False)
    validee_le = models.DateTimeField("Validée le", null=True, blank=True, editable=False)
    validee_par = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", editable=False,
                                    verbose_name="Validée par")
    # L1 pilote (INV-15) : le reste à payer sur lequel le texte a été rédigé. Un brouillon dont le solde a changé depuis est PÉRIMÉ : il est
    # invalidé (jamais corrigé en silence), ne se valide plus et ne part plus. Nul : brouillon antérieur à ce suivi (seul le loyer soldé le périme).
    reste_a_la_redaction = models.DecimalField("Reste à payer lors de la rédaction (€)", max_digits=10, decimal_places=2, null=True, blank=True,
                                               editable=False)
    invalidee_le = models.DateTimeField("Invalidée le", null=True, blank=True, editable=False)
    motif_invalidation = models.CharField("Motif d'invalidation", max_length=200, blank=True, default="", editable=False)

    class Meta:
        ordering = ["echeance_id", "niveau"]
        constraints = [
            models.UniqueConstraint(fields=["echeance", "niveau"], name="relance_loyer_niveau_unique_par_echeance"),
            models.CheckConstraint(condition=models.Q(niveau__in=[1, 2]), name="relance_loyer_niveau_connu"),
            models.CheckConstraint(condition=models.Q(statut="brouillon") | models.Q(date_envoi__isnull=False),
                                   name="relance_loyer_envoyee_a_une_date"),
            # Garde-fou de la Phase 7 : une proposition automatique n'est jamais « envoyée » sans validation humaine enregistrée.
            models.CheckConstraint(condition=models.Q(statut="brouillon") | models.Q(proposee_automatiquement=False)
                                   | models.Q(validee_le__isnull=False),
                                   name="relance_loyer_proposee_envoyee_validee"),
            models.CheckConstraint(condition=models.Q(validee_le__isnull=True, validee_par__isnull=True)
                                   | models.Q(validee_le__isnull=False, validee_par__isnull=False),
                                   name="relance_loyer_validation_complete"),
        ]

    def __str__(self):
        return f"Relance {self.niveau} du loyer n°{self.echeance.numero}"


#====================================================================================================================================
#====================== L1 PILOTE (INV-05) : LECTURE D'UN BAIL DÉPOSÉ, VALEURS PROPOSÉES À VALIDER =================================
#====================================================================================================================================
class DepotBail(RattacheAUneAgence, FichierControle):
    """Un PDF ou un scan de bail déposé dans le stockage privé, relié à un bail existant. Il ne modifie RIEN tant qu'une personne n'a pas confirmé un champ."""
    DEPOSE, ANALYSE, MOTEUR_ABSENT, ECHEC = "depose", "analyse", "moteur_absent", "echec"
    STATUTS = [(DEPOSE, "Déposé"), (ANALYSE, "Lu : valeurs à relire"), (MOTEUR_ABSENT, "Lecture automatique indisponible : saisie à faire"),
               (ECHEC, "Lecture impossible")]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="depots_bail", editable=False, verbose_name="Déposé par")
    bail = models.ForeignKey(FICHE_CONTRAT_BAIL_locat, on_delete=models.PROTECT, related_name="depots", verbose_name="Bail concerné")
    fichier = models.FileField("Fichier du bail", upload_to=chemin_document, storage=stockage_prive)
    nom_original = models.CharField("Nom d'origine", max_length=200)
    format = models.CharField("Format", max_length=10)
    taille = models.PositiveIntegerField("Taille (octets)")
    empreinte = models.CharField("Empreinte SHA-256", max_length=64)
    statut = models.CharField("État", max_length=20, choices=STATUTS, default=DEPOSE)
    moteur = models.CharField("Moteur de lecture", max_length=40, blank=True, default="")
    message = models.CharField("Message", max_length=300, blank=True, default="")
    nombre_pages = models.PositiveSmallIntegerField("Pages lues", default=0)
    cree_le = models.DateTimeField("Déposé le", auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-pk"]
        constraints = [models.UniqueConstraint(fields=["bail", "empreinte"], name="depot_bail_unique_par_bail_et_empreinte")]

    def __str__(self):
        return f"Dépôt « {self.nom_original} » du bail {self.bail_id}"


class ChampBailExtrait(models.Model):
    """Une valeur contractuelle PROPOSÉE (page et extrait source) ; elle ne devient définitive qu'après confirmation explicite, qui seule écrit le bail."""
    PROPOSE, CONFIRME, REJETE = "propose", "confirme", "rejete"
    STATUTS = [(PROPOSE, "À confirmer"), (CONFIRME, "Confirmé"), (REJETE, "Rejeté")]
    SURE, INCERTAIN, ABSENT = "sure", "incertain", "absent"
    CONFIANCES = [(SURE, "Lecture nette"), (INCERTAIN, "Incertain : à vérifier"), (ABSENT, "Non trouvé : à saisir")]

    depot = models.ForeignKey(DepotBail, on_delete=models.CASCADE, related_name="champs")
    champ = models.CharField("Champ du bail", max_length=30)
    valeur_proposee = models.CharField("Valeur proposée", max_length=60, blank=True, default="")
    page = models.PositiveSmallIntegerField("Page source", null=True, blank=True)
    extrait = models.CharField("Extrait source", max_length=300, blank=True, default="")
    confiance = models.CharField("Confiance", max_length=10, choices=CONFIANCES, default=ABSENT)
    statut = models.CharField("Statut", max_length=10, choices=STATUTS, default=PROPOSE)
    valeur_confirmee = models.CharField("Valeur confirmée", max_length=60, blank=True, default="")
    valeur_precedente = models.CharField("Valeur du bail avant confirmation", max_length=60, blank=True, default="")
    confirme_par = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="+", editable=False)
    confirme_le = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["depot", "champ"], name="champ_bail_extrait_unique_par_depot"),
            models.CheckConstraint(
                condition=models.Q(statut="propose") | models.Q(statut="rejete") | (models.Q(statut="confirme") & ~models.Q(valeur_confirmee="")
                                                                                       & models.Q(confirme_par__isnull=False, confirme_le__isnull=False)),
                name="champ_bail_extrait_confirme_est_valide"),
        ]

    def __str__(self):
        return f"{self.champ} : {self.valeur_proposee or '—'} ({self.get_statut_display()})"


#====================================================================================================================================
#====================================== EXTRANET ====================================================================================
#====================================================================================================================================



class FICHE_INFOS_PROPRIETAIRE_EXTRANET(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    proprietaire = models.OneToOneField(
        FICHE_PROPRIETAIRE_locat, 
        on_delete=models.CASCADE, 
        related_name='extranet_infos'
    )
    extranet = models.ForeignKey(
        FICHE_EXTRANET, 
        on_delete=models.CASCADE, 
        related_name='users_proprio'
    )

    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="proprio_infos"
    )
    iscription = models.BooleanField(default=False)
    email_envoye = models.BooleanField(default=False)

    def __str__(self):
        return f"Extranet du propriétaire -- {self.proprietaire}"


class FICHE_INFOS_LOCATAIRE_EXTRANET(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    locataire = models.OneToOneField(
        FICHE_LOCATAIRE_locat, 
        on_delete=models.CASCADE, 
        related_name='extranet_infos'
    )
    extranet = models.ForeignKey(
        FICHE_EXTRANET, 
        on_delete=models.CASCADE, 
        related_name='users_locataire'
    )

    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="locataire_infos"
    )
    iscription = models.BooleanField(default=False)
    email_envoye = models.BooleanField(default=False)

    def __str__(self):
        return f"Extranet du locataire -- {self.locataire}"


class FICHE_INFOS_CONTACT_EXTRANET(RattacheAUneAgence):  # noqa: N801 - nom historique : table et migrations en dépendent
    contact = models.OneToOneField(FICHE_CONTACT_locat, 
        on_delete=models.CASCADE, related_name='extranet_infos')
    extranet = models.ForeignKey(FICHE_EXTRANET, on_delete=models.CASCADE, 
        related_name='users_contact')
    
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name="contact_infos"
    )
    iscription = models.BooleanField(default=False)
    email_envoye = models.BooleanField(default=False)

    def __str__(self):
        return f"Extranet du contact -- {self.contact}"


class HistoriqueBail(RattacheAUneAgence, ModeleImmuable):
    """Une ligne immuable du cycle de vie d'un bail (INV-06) : avenant, renouvellement, sortie, restitution du dépôt, archivage.

    Conserve les valeurs d'AVANT et d'APRÈS (texte : montants en décimal, dates ISO) : l'historique ne se réécrit jamais, une erreur se corrige par
    une nouvelle ligne. `cle_idempotence` rend l'enregistrement rejouable sans doublon. La restitution du dépôt n'enregistre QUE la décision : aucun
    mouvement bancaire ni écriture comptable n'en découle.
    """
    bail = models.ForeignKey(FICHE_CONTRAT_BAIL_locat, on_delete=models.PROTECT, related_name="historique", verbose_name="Bail")
    transition = models.CharField("Opération", max_length=30)
    etat_avant = models.CharField("Étape avant", max_length=20)
    etat_apres = models.CharField("Étape après", max_length=20)
    date_effet = models.DateField("Date d'effet")
    motif = models.CharField("Motif", max_length=300, blank=True, default="")
    avant = models.JSONField("Valeurs avant", default=dict)
    apres = models.JSONField("Valeurs après", default=dict)
    montant_restitue = models.DecimalField("Dépôt restitué (€)", max_digits=10, decimal_places=2, null=True, blank=True)
    montant_retenu = models.DecimalField("Dépôt retenu (€)", max_digits=10, decimal_places=2, null=True, blank=True)
    cle_idempotence = models.CharField("Clé d'idempotence", max_length=100, blank=True, default="")
    acteur = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+", verbose_name="Enregistré par")
    cree_le = models.DateTimeField("Enregistré le", auto_now_add=True)

    class Meta:
        ordering = ["cree_le", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["bail", "cle_idempotence"], condition=~models.Q(cle_idempotence=""),
                                    name="historique_bail_cle_unique_par_bail"),
        ]

    def __str__(self):
        return f"{self.transition} du {self.date_effet} ({self.bail_id})"


class EntreeLocataire(RattacheAUneAgence):
    """Orchestration de l'entrée d'un locataire (INV-07) : dossier -> bail -> état des lieux -> échéancier -> accès externe.

    Une ligne par entrée, retrouvée par sa clé (`cle`, unique dans l'agence) : rejouer la demande reprend la MÊME entrée. Chaque étape est tenue
    dans `EtapeEntree` (une ligne par étape) ; une étape terminée n'est jamais refaite. `donnees` garde la saisie du bail pour reprendre après une erreur.
    """
    EN_COURS, TERMINEE, ABANDONNEE = "en_cours", "terminee", "abandonnee"
    ETATS = [(EN_COURS, "En cours"), (TERMINEE, "Terminée"), (ABANDONNEE, "Abandonnée")]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="entrees_locataire", editable=False, verbose_name="Ouverte par")
    cle = models.CharField("Clé d'idempotence", max_length=100)
    locataire = models.ForeignKey(FICHE_LOCATAIRE_locat, on_delete=models.PROTECT, related_name="entrees", verbose_name="Locataire")
    bail = models.OneToOneField(FICHE_CONTRAT_BAIL_locat, on_delete=models.PROTECT, null=True, blank=True, related_name="entree",
                                verbose_name="Bail créé")
    donnees = models.JSONField("Saisie du bail", default=dict)
    etat = models.CharField("État", max_length=12, choices=ETATS, default=EN_COURS, editable=False)
    cree_le = models.DateTimeField("Ouverte le", auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-pk"]
        constraints = [models.UniqueConstraint(fields=["organisation", "cle"], name="entree_locataire_cle_unique_par_agence")]

    def __str__(self):
        return f"Entrée de {self.locataire}"


class EtapeEntree(models.Model):
    """Une étape de l'entrée d'un locataire : faite, en échec (à reprendre) ou en attente d'une dépendance non branchée."""
    FAITE, ECHEC, ATTENTE = "faite", "echec", "attente"
    ETATS = [(FAITE, "Faite"), (ECHEC, "À reprendre"), (ATTENTE, "En attente")]

    entree = models.ForeignKey(EntreeLocataire, on_delete=models.CASCADE, related_name="etapes")
    etape = models.CharField("Étape", max_length=30)
    etat = models.CharField("État", max_length=10, choices=ETATS)
    detail = models.CharField("Détail", max_length=200, blank=True, default="")
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entree", "etape"], name="etape_entree_unique")]


class AccesExterne(RattacheAUneAgence):
    """Accès d'une personne EXTÉRIEURE à l'agence (INV-16) : un locataire ou un propriétaire, jamais un membre de l'agence ni un prestataire (`md_extranet`).

    Un lien à jeton unique (seul son hachage est conservé), révocable et expirant. Ce que le lien montre est borné par les `DroitAcces` (lot et période) et les
    `DroitPiece` (documents un par un) ; le rôle fixe la nature des données. Chaque requête relit l'accès : une révocation agit à l'instant.
    """
    LOCATAIRE, PROPRIETAIRE = "locataire", "proprietaire"
    ROLES = [(LOCATAIRE, "Locataire"), (PROPRIETAIRE, "Propriétaire")]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="acces_externes_crees", editable=False, verbose_name="Créé par")
    role = models.CharField("Rôle externe", max_length=12, choices=ROLES)
    locataire = models.ForeignKey(FICHE_LOCATAIRE_locat, on_delete=models.PROTECT, null=True, blank=True, related_name="acces_externes")
    proprietaire = models.ForeignKey(FICHE_PROPRIETAIRE_locat, on_delete=models.PROTECT, null=True, blank=True, related_name="acces_externes")
    email = models.EmailField("Adresse de la personne invitée")
    jeton_hash = models.CharField(max_length=64, unique=True)
    cle = models.CharField("Clé d'idempotence", max_length=100, blank=True, default="")
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField("Expire le")
    revoque_le = models.DateTimeField("Révoqué le", null=True, blank=True)
    derniere_utilisation_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(role="locataire", locataire__isnull=False, proprietaire__isnull=True)
                           | models.Q(role="proprietaire", proprietaire__isnull=False, locataire__isnull=True)),
                name="acces_externe_une_seule_partie_selon_le_role"),
            models.UniqueConstraint(fields=["organisation", "cle"], condition=~models.Q(cle=""), name="acces_externe_cle_unique_par_agence"),
        ]

    def __str__(self):
        return f"Accès {self.role} ({self.email})"


class DroitAcces(models.Model):
    """Un lot (ici : un bail) ouvert à un accès externe, éventuellement limité à une période (bornes comprises, vides : sans limite)."""
    acces = models.ForeignKey(AccesExterne, on_delete=models.CASCADE, related_name="droits")
    bail = models.ForeignKey(FICHE_CONTRAT_BAIL_locat, on_delete=models.PROTECT, related_name="droits_acces")
    periode_debut = models.DateField(null=True, blank=True)
    periode_fin = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["acces", "bail"], name="droit_acces_unique_par_bail")]


class DroitPiece(models.Model):
    """Un document de la GED ouvert nommément à un accès externe : sans ligne ici, aucun document n'est téléchargeable."""
    acces = models.ForeignKey(AccesExterne, on_delete=models.CASCADE, related_name="pieces")
    document = models.ForeignKey("md_GED.FICHE_DOCUMENT", on_delete=models.CASCADE, related_name="droits_externes")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["acces", "document"], name="droit_piece_unique")]
