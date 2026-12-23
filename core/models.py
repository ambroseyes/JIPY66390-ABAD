"""Agence (Organisation), membre et rôle : fondation de l'isolation entre clients (ADR-0004, décision D2).

Une agence par utilisateur, trois rôles. L'organisation est la frontière de tenant ; son application
aux modules métier se fait par incréments (R2.2), pas ici.
"""
import datetime
import hashlib
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.immuable import ModeleImmuable


class Role(models.TextChoices):
    GERANT = "gerant", "Gérant"
    COLLABORATEUR = "collaborateur", "Collaborateur"
    LECTURE_SEULE = "lecture_seule", "Lecture seule"


class TypeCompte(models.TextChoices):
    """Type de compte d'une agence : dimension INDÉPENDANTE du rôle, de l'offre souscrite et des permissions (voir docs/identites/COMPTES.md)."""

    PERSONNEL = "personnel", "Personnel"
    PROFESSIONNEL = "professionnel", "Professionnel"
    EQUIPE = "equipe", "Équipe"
    ENTREPRISE = "entreprise", "Entreprise"


class Organisation(models.Model):
    nom = models.CharField("Nom de l'agence", max_length=200)
    # Défaut « personnel » : ce champ n'est lu par aucun code existant, donc aucune agence existante ne change de comportement ; chaque compte naît avec une agence personnelle.
    type_compte = models.CharField("Type de compte", max_length=20, choices=TypeCompte.choices, default=TypeCompte.PERSONNEL, db_default=TypeCompte.PERSONNEL)
    cree_le = models.DateTimeField("Créée le", auto_now_add=True)

    def __str__(self):
        return self.nom


class FichierControle(models.Model):
    """Quarantaine d'un fichier envoyé (SEC-12) : seul un fichier « validé » peut être téléchargé.

    Le contrôle de contenu (`core.controle_contenu`) a lieu AVANT tout enregistrement, sur tous les chemins d'envoi : un fichier enregistré a donc déjà
    passé ce contrôle, d'où la valeur par défaut « validé ». « En attente » apparaît quand un moteur antivirus est configuré mais ne répond pas
    (fail secure) ; « refusé » quand une nouvelle analyse trouve un fichier infecté. Les lignes antérieures à ce champ sont validées (contrôle d'accès inchangé).
    """

    statut_controle = models.CharField("Contrôle du fichier", max_length=12, choices=[("en_attente", "En attente d'analyse"), ("valide", "Validé"), ("refuse", "Refusé")],
                                       default="valide", db_index=True, editable=False)

    class Meta:
        abstract = True


class RattacheAUneAgence(models.Model):
    """Fiche métier possédée par une AGENCE (IAM-3). `organisation` est posée à la création depuis l'agence de l'auteur (`user`) ; vide si l'auteur n'en a pas.

    Étape additive : les filtres lisent encore l'auteur (`core.scope`) ; ils passeront à l'agence aux incréments suivants. Jamais écrasée si elle est fournie.
    ATTENTION : `bulk_create` n'appelle pas `save` : l'appelant fournit alors `organisation` lui-même.
    """

    organisation = models.ForeignKey("core.Organisation", null=True, blank=True, editable=False, on_delete=models.PROTECT, related_name="+")

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        # Une panne de base sur cette recherche remonte telle quelle : mieux vaut un enregistrement refusé qu'une fiche créée sans agence.
        # Agence ACTIVE de l'auteur quand il est connu en mémoire (`user.agence_active_id`) ; sinon sa plus ancienne adhésion.
        if self._state.adding and self.organisation_id is None and getattr(self, "user_id", None) is not None:
            from core.agence_active import adhesion_active
            auteur = self._state.fields_cache.get("user")        # l'auteur déjà en mémoire (vue) porte son agence active ; sinon, sa plus ancienne adhésion
            adhesions = adhesion_active(auteur) if auteur is not None else Membre.objects.filter(user_id=self.user_id).order_by("pk")
            self.organisation_id = adhesions.values_list("organisation_id", flat=True).first()
        super().save(*args, **kwargs)


class Membre(models.Model):
    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="membres")
    # IAM-3 (C3) : un compte peut appartenir à plusieurs agences (une adhésion par agence) ; `user.membre` désigne l'adhésion de l'agence ACTIVE.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="adhesions", related_query_name="membre")
    role = models.CharField("Rôle", max_length=20, choices=Role.choices, default=Role.COLLABORATEUR)
    # IAM-2 : rôle propre à l'agence, par-dessus un rôle système de repli (lecture seule). Vide : le rôle système fait foi.
    role_agence = models.ForeignKey("RoleDefini", null=True, blank=True, on_delete=models.SET_NULL, related_name="membres_porteurs")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "organisation"], name="membre_une_adhesion_par_agence")]

    def __str__(self):
        return f"{self.user} — {self.get_role_display()} — {self.organisation}"


class SessionUtilisateur(models.Model):
    """Une session ouverte par un utilisateur (IAM-6) : de quoi la lister et la fermer. La clé est un secret : jamais affichée ni journalisée.

    Aucune adresse IP ni agent navigateur n'est conservé (minimisation) : seule la date d'ouverture l'est.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions_ouvertes")
    session_key = models.CharField(max_length=40, unique=True)
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-cree_le", "pk"]


# Rôles qu'une invitation peut accorder : jamais « gérant » (une promotion est une action distincte).
INVITABLE_ROLES = (Role.COLLABORATEUR, Role.LECTURE_SEULE)
VALIDITE_INVITATION = datetime.timedelta(days=7)


class InvitationQuerySet(models.QuerySet):
    def en_attente(self):
        return self.filter(utilisee_le__isnull=True, revoquee_le__isnull=True, expire_le__gt=timezone.now())


class Invitation(models.Model):
    """Invitation d'une adresse à rejoindre une agence. Le jeton n'est jamais conservé : seul son hachage l'est."""

    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="invitations")
    email = models.EmailField("Adresse invitée")
    role = models.CharField("Rôle", max_length=20, choices=[(r.value, r.label) for r in INVITABLE_ROLES])
    jeton_hash = models.CharField(max_length=64, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField()
    utilisee_le = models.DateTimeField(null=True, blank=True)
    revoquee_le = models.DateTimeField(null=True, blank=True)
    invite_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")

    objects = InvitationQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]

    def est_valide(self):
        return self.utilisee_le is None and self.revoquee_le is None and self.expire_le > timezone.now()

    def __str__(self):
        return f"Invitation {self.pk} — {self.organisation}"


class Permission(models.Model):
    """Une action que le serveur peut autoriser ou refuser (ex. « donnees.supprimer ») ; le catalogue vit dans `core.catalogue`."""

    code = models.CharField(max_length=100, unique=True)
    libelle = models.CharField("Libellé", max_length=200)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.code


class RoleDefini(models.Model):
    """Rôle porteur de permissions. `organisation` vide : rôle système (commun, non modifiable) ; sinon rôle propre à l'agence (ADR-0005).

    Pour l'instant `Membre.role` désigne un rôle système par son code ; les rôles d'agence arrivent à l'incrément suivant.
    """

    organisation = models.ForeignKey(Organisation, null=True, blank=True, on_delete=models.CASCADE, related_name="roles_definis")
    code = models.CharField(max_length=50)
    nom = models.CharField("Nom", max_length=100)
    systeme = models.BooleanField("Rôle système", default=False)
    permissions = models.ManyToManyField(Permission, blank=True, related_name="roles")

    class Meta:
        ordering = ["organisation_id", "code"]
        constraints = [
            models.UniqueConstraint(fields=["organisation", "code"], name="role_defini_code_unique_par_organisation"),
            models.UniqueConstraint(fields=["code"], condition=models.Q(organisation__isnull=True),
                                    name="role_defini_code_systeme_unique"),
            models.CheckConstraint(condition=models.Q(systeme=False) | models.Q(organisation__isnull=True),
                                   name="role_defini_systeme_sans_organisation"),
        ]

    def __str__(self):
        return self.nom


class EvenementMetier(models.Model):
    """Fait passé et immuable (ADR-0007) : table de sortie écrite dans la transaction du changement d'état.

    Seul `distribue_le` (suivi de la distribution) change après l'écriture, par `core.evenements`, jamais par `save()`.
    La charge ne contient que le strict nécessaire : jamais de donnée personnelle superflue.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=100, db_index=True)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="evenements")
    objet_type = models.CharField(max_length=100)
    objet_id = models.CharField(max_length=64)
    acteur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    emis_le = models.DateTimeField(default=timezone.now, db_index=True)
    charge = models.JSONField(default=dict, blank=True)
    correlation = models.UUIDField(default=uuid.uuid4, db_index=True)
    distribue_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["emis_le", "id"]
        indexes = [models.Index(fields=["distribue_le", "emis_le"], name="evenement_metier_a_distribuer")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Un événement métier est un fait passé : il ne se modifie pas.")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.type} ({self.objet_type} {self.objet_id})"


class LivraisonEvenement(models.Model):
    """Livraison d'un événement à UN abonné : chaque abonné réussit, échoue ou est abandonné indépendamment des autres."""

    evenement = models.ForeignKey(EvenementMetier, on_delete=models.CASCADE, related_name="livraisons")
    abonne = models.CharField(max_length=100)
    livree_le = models.DateTimeField(null=True, blank=True)
    tentatives = models.PositiveSmallIntegerField(default=0)
    # Classe de l'erreur seulement, jamais son message : il pourrait contenir une donnée personnelle.
    derniere_erreur = models.CharField(max_length=100, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["evenement", "abonne"], name="livraison_evenement_une_par_abonne")]

    def __str__(self):
        return f"{self.abonne} <- {self.evenement_id}"


class ReglageAutonomie(models.Model):
    """Niveau d'autonomie choisi par une agence pour une action : il ne peut que BAISSER le niveau, jamais dépasser le plafond du risque."""

    NIVEAUX = (("assiste", "Assisté"), ("semi_automatique", "Semi-automatique"), ("automatique", "Automatique"))

    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="reglages_autonomie")
    code_action = models.CharField(max_length=100)
    niveau = models.CharField(max_length=20, choices=NIVEAUX)
    modifie_le = models.DateTimeField(auto_now=True)
    modifie_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organisation", "code_action"], name="reglage_autonomie_un_par_action"),
            models.CheckConstraint(condition=models.Q(niveau__in=["assiste", "semi_automatique", "automatique"]),
                                   name="reglage_autonomie_niveau_connu"),
        ]

    def __str__(self):
        return f"{self.code_action} : {self.niveau}"


class Tache(models.Model):
    """Une action nécessaire, proposée puis suivie jusqu'à sa clôture vérifiée. Ses états sont ceux de `core.taches.MACHINE_TACHE`.

    Le journal de la tâche est la table d'événements (`correlation`). Seuls la classe de la dernière erreur et jamais son message sont conservés.
    `niveau` et `risque_eleve` sont l'instantané des règles AU MOMENT de la proposition : un réglage ultérieur ne change pas une tâche en cours.
    """

    STATUTS = ("proposee", "escaladee", "validee", "en_cours", "terminee", "echouee", "refusee", "annulee")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="taches")
    code_action = models.CharField(max_length=100, db_index=True)
    titre = models.CharField(max_length=200)
    objet_type = models.CharField(max_length=100, blank=True)
    objet_id = models.CharField(max_length=64, blank=True)
    charge = models.JSONField(default=dict, blank=True)
    cle = models.CharField("Clé d'idempotence", max_length=200)
    statut = models.CharField(max_length=20, default="proposee")
    niveau = models.CharField(max_length=20, choices=ReglageAutonomie.NIVEAUX)
    risque_eleve = models.BooleanField(default=False)
    priorite = models.PositiveSmallIntegerField(default=3)
    tentatives = models.PositiveSmallIntegerField(default=0)
    max_tentatives = models.PositiveSmallIntegerField(default=3)
    derniere_erreur = models.CharField(max_length=100, blank=True)
    cree_le = models.DateTimeField(default=timezone.now)
    echeance_validation = models.DateTimeField()
    execution_prevue_le = models.DateTimeField()
    demarree_le = models.DateTimeField(null=True, blank=True)
    terminee_le = models.DateTimeField(null=True, blank=True)
    validee_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    validee_le = models.DateTimeField(null=True, blank=True)
    correlation = models.UUIDField(default=uuid.uuid4, db_index=True)
    evenement_source = models.UUIDField(null=True, blank=True)

    class Meta:
        ordering = ["priorite", "cree_le", "id"]
        indexes = [models.Index(fields=["statut", "execution_prevue_le"], name="tache_a_executer")]
        constraints = [
            models.UniqueConstraint(fields=["organisation", "cle"], name="tache_une_par_cle_et_agence"),
            models.CheckConstraint(condition=models.Q(priorite__gte=1, priorite__lte=4), name="tache_priorite_de_1_a_4"),
            models.CheckConstraint(condition=models.Q(statut__in=["proposee", "escaladee", "validee", "en_cours", "terminee", "echouee",
                                                                  "refusee", "annulee"]), name="tache_statut_connu"),
        ]

    def __str__(self):
        return f"{self.code_action} [{self.statut}]"


class DocumentJuridiqueError(ValueError):
    """Une opération refusée sur un document juridique (modification d'une version publiée, publication d'un texte encore marqué brouillon…)."""


# Un texte qui porte encore l'une de ces marques n'est pas un texte définitif : il ne se publie pas.
MARQUES_DE_BROUILLON = ("Projet soumis à validation", "Projet à valider", "Projet v", "Lorem ipsum", "À COMPLÉTER", "À VÉRIFIER",
                        "Note rédactionnelle", "Note de rédaction")
CHAMPS_FIGES_APRES_PUBLICATION = ("type", "version", "langue", "titre", "contenu", "publie_le", "en_vigueur_le", "requiert_acceptation",
                                  "resume_des_changements", "publie_par_id")


class DocumentJuridiqueQuerySet(models.QuerySet):
    """Une version publiée ne se modifie ni ne se supprime, y compris en masse (sinon `queryset.update()` contournerait `save()`)."""

    def update(self, **champs):
        if self.filter(statut__in=DocumentJuridique.STATUTS_FIGES).exists():
            raise DocumentJuridiqueError("Une version publiée d'un document juridique ne se modifie pas : publier une nouvelle version.")
        return super().update(**champs)

    def delete(self):
        if self.filter(statut__in=DocumentJuridique.STATUTS_FIGES).exists():
            raise DocumentJuridiqueError("Une version publiée d'un document juridique ne se supprime pas.")
        return super().delete()


class DocumentJuridique(models.Model):
    """Un document juridique (conditions générales…) : une version, dans une langue, d'abord brouillon, puis publiée et figée.

    Une version publiée est la preuve de ce qui a été présenté : ni son texte, ni son titre, ni ses dates ne changent ; une évolution est une nouvelle
    version. L'empreinte (SHA-256 du texte) permet de prouver, plus tard, quel texte une personne a accepté. Rien ne publie automatiquement : la
    publication est un acte explicite (`publier`), refusé tant que le texte porte une marque de brouillon.
    """
    BROUILLON, PUBLIE, ARCHIVE = "brouillon", "publie", "archive"
    STATUTS_FIGES = (PUBLIE, ARCHIVE)
    TYPES = (("cgu", "Conditions générales d'utilisation"), ("cgv", "Conditions générales de vente"),
             ("confidentialite", "Politique de confidentialité"), ("mentions_legales", "Mentions légales"),
             ("cookies", "Politique relative aux cookies"), ("dpa", "Accord de traitement des données personnelles"))
    STATUTS = ((BROUILLON, "Brouillon"), (PUBLIE, "Publié"), (ARCHIVE, "Archivé"))

    type = models.CharField("Type", max_length=30, choices=TYPES)
    version = models.CharField("Version", max_length=20)
    langue = models.CharField("Langue", max_length=10, default="fr")
    titre = models.CharField("Titre", max_length=255)
    contenu = models.TextField("Texte")
    empreinte = models.CharField("Empreinte SHA-256 du texte", max_length=64, editable=False)
    statut = models.CharField("Statut", max_length=10, choices=STATUTS, default=BROUILLON)
    publie_le = models.DateTimeField("Publié le", null=True, blank=True)
    en_vigueur_le = models.DateTimeField("En vigueur le", null=True, blank=True)
    requiert_acceptation = models.BooleanField("Exige une acceptation", default=True,
                                               help_text="Faux pour une simple correction éditoriale : on ne recueille pas de nouvelle acceptation.")
    resume_des_changements = models.TextField("Résumé des changements", blank=True)
    publie_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", editable=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    objects = DocumentJuridiqueQuerySet.as_manager()

    class Meta:
        verbose_name = "document juridique"
        verbose_name_plural = "documents juridiques"
        ordering = ["type", "langue", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["type", "version", "langue"], name="document_juridique_une_version_par_langue"),
            models.CheckConstraint(condition=models.Q(statut="brouillon") | (models.Q(publie_le__isnull=False) & models.Q(en_vigueur_le__isnull=False)),
                                   name="document_juridique_publie_avec_dates"),
            models.CheckConstraint(condition=models.Q(statut__in=["brouillon", "publie", "archive"]), name="document_juridique_statut_connu"),
        ]

    def __str__(self):
        return f"{self.get_type_display()} {self.version} ({self.langue}, {self.get_statut_display().lower()})"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            enregistre = type(self).objects.get(pk=self.pk)
            if enregistre.statut in self.STATUTS_FIGES:
                autorise = (enregistre.statut == self.PUBLIE and self.statut == self.ARCHIVE) or self.statut == enregistre.statut   # seul passage permis : publié → archivé
                if not autorise or any(getattr(enregistre, c) != getattr(self, c) for c in CHAMPS_FIGES_APRES_PUBLICATION):
                    raise DocumentJuridiqueError("Une version publiée d'un document juridique ne se modifie pas : publier une nouvelle version.")
        self.empreinte = hashlib.sha256(self.contenu.encode("utf-8")).hexdigest()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.statut in self.STATUTS_FIGES:
            raise DocumentJuridiqueError("Une version publiée ou archivée d'un document juridique ne se supprime pas.")
        return super().delete(*args, **kwargs)

    @property
    def est_publie(self):
        return self.statut == self.PUBLIE

    def marques_de_brouillon(self):
        return [m for m in MARQUES_DE_BROUILLON if m.lower() in self.contenu.lower()]

    def publier(self, en_vigueur_le=None, par=None):
        """Publie cette version : elle devient figée. Refuse un texte qui porte encore une marque de brouillon, ou déjà publié."""
        if self.statut != self.BROUILLON:
            raise DocumentJuridiqueError("Cette version est déjà publiée.")
        marques = self.marques_de_brouillon()
        if marques:
            raise DocumentJuridiqueError(f"Le texte porte encore une marque de brouillon ({', '.join(marques)}) : le valider et la retirer avant de publier.")
        maintenant = timezone.now()
        self.statut, self.publie_le, self.en_vigueur_le = self.PUBLIE, maintenant, en_vigueur_le or maintenant
        self.publie_par = par
        self.save()

    def archiver(self):
        """Archive une version publiée : elle n'est plus en vigueur mais se conserve (preuve des acceptations), toujours figée."""
        if not self.est_publie:
            raise DocumentJuridiqueError("Seule une version publiée peut être archivée.")
        self.statut = self.ARCHIVE
        self.save()

    @classmethod
    def en_vigueur(cls, type, langue="fr", maintenant=None):
        """La version publiée la plus récemment entrée en vigueur (date atteinte) pour ce type et cette langue, ou None."""
        return (cls.objects.filter(type=type, langue=langue, statut=cls.PUBLIE, en_vigueur_le__lte=maintenant or timezone.now())
                .order_by("-en_vigueur_le", "-version").first())

    @classmethod
    def dernier_brouillon(cls, type, langue="fr"):
        return cls.objects.filter(type=type, langue=langue, statut=cls.BROUILLON).order_by("-version").first()


class AcceptationJuridique(ModeleImmuable):
    """Preuve qu'une personne a accepté une version précise d'un document : écrite une fois, jamais modifiée ni supprimée.

    Tout vient du serveur : l'identifiant de la personne, l'heure (UTC), l'empreinte du texte PUBLIÉ (jamais une valeur fournie par le navigateur),
    le contexte et l'identifiant de requête. Ni adresse IP ni agent utilisateur : aucune nécessité documentée de les conserver. À la suppression d'un
    compte, la preuve reste, rattachée au seul identifiant numérique (`identifiant_utilisateur`), sans donnée d'identité. La version acceptée est
    protégée : une version portant des preuves ne peut pas être supprimée.
    """
    SIGNUP, UPDATE, CHECKOUT = "signup", "update", "checkout"
    CONTEXTES = ((SIGNUP, "Inscription"), (UPDATE, "Mise à jour applicable"), (CHECKOUT, "Souscription"))

    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="acceptations_juridiques")
    identifiant_utilisateur = models.BigIntegerField("Identifiant de l'utilisateur", db_index=True)
    document = models.ForeignKey(DocumentJuridique, on_delete=models.PROTECT, related_name="acceptations")
    empreinte_acceptee = models.CharField("Empreinte du texte accepté", max_length=64)
    acceptee_le = models.DateTimeField("Acceptée le (UTC, serveur)", default=timezone.now)
    contexte = models.CharField("Contexte", max_length=20, choices=CONTEXTES)
    identifiant_de_requete = models.CharField("Identifiant de requête", max_length=64, blank=True)
    client = models.ForeignKey("Organisation", null=True, blank=True, on_delete=models.SET_NULL, related_name="acceptations_juridiques",
                               help_text="Client contractant, pour une acceptation qui l'engage (CGV, DPA).")

    class Meta:
        verbose_name = "acceptation juridique"
        verbose_name_plural = "acceptations juridiques"
        ordering = ["-acceptee_le", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["identifiant_utilisateur", "document"], condition=models.Q(client__isnull=True),
                                    name="acceptation_une_par_utilisateur_et_version"),
            models.UniqueConstraint(fields=["identifiant_utilisateur", "document", "client"], condition=models.Q(client__isnull=False),
                                    name="acceptation_une_par_utilisateur_version_et_client"),
        ]

    def __str__(self):
        return f"{self.identifiant_utilisateur} a accepté {self.document} ({self.get_contexte_display()})"

