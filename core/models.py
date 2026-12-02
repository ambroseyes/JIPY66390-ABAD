"""Agence (Organisation), membre et rôle : fondation de l'isolation entre clients (ADR-0004, décision D2).

Une agence par utilisateur, trois rôles. L'organisation est la frontière de tenant ; son application
aux modules métier se fait par incréments (R2.2), pas ici.
"""
import datetime
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    GERANT = "gerant", "Gérant"
    COLLABORATEUR = "collaborateur", "Collaborateur"
    LECTURE_SEULE = "lecture_seule", "Lecture seule"


class Organisation(models.Model):
    nom = models.CharField("Nom de l'agence", max_length=200)
    cree_le = models.DateTimeField("Créée le", auto_now_add=True)

    def __str__(self):
        return self.nom


class Membre(models.Model):
    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="membres")
    # OneToOne : une agence par utilisateur (D2).
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membre")
    role = models.CharField("Rôle", max_length=20, choices=Role.choices, default=Role.COLLABORATEUR)

    def __str__(self):
        return f"{self.user} — {self.get_role_display()} — {self.organisation}"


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
