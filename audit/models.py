"""Piste d'audit en ajout seul (ADR-0006).

L'application ne modifie ni ne supprime jamais un événement : l'ORM refuse (PermissionError) et, sur SQLite,
des déclencheurs de base refusent aussi les requêtes directes (migration 0002). L'acteur et l'organisation
sont des identifiants simples, sans clé étrangère : supprimer un compte ne doit ni effacer ni modifier
l'historique.
"""
from django.db import models


class Action(models.TextChoices):
    CONNEXION = "connexion", "Connexion"
    DECONNEXION = "deconnexion", "Déconnexion"
    CONNEXION_BLOQUEE = "connexion_bloquee", "Connexion bloquée (trop d'échecs)"
    SUPPRESSION = "suppression", "Suppression"
    REFUS_ACCES = "refus_acces", "Accès refusé"
    TELECHARGEMENT_DOCUMENT = "telechargement_document", "Téléchargement de document"
    INVITATION_ENVOYEE = "invitation_envoyee", "Invitation envoyée"
    INVITATION_REVOQUEE = "invitation_revoquee", "Invitation révoquée"
    INVITATION_ACCEPTEE = "invitation_acceptee", "Invitation acceptée"
    ROLE_MODIFIE = "role_modifie", "Rôle d'un membre modifié"
    MEMBRE_DESACTIVE = "membre_desactive", "Accès d'un membre désactivé"
    MEMBRE_REACTIVE = "membre_reactive", "Accès d'un membre réactivé"
    REGLEMENT_LOYER = "reglement_loyer", "Règlement de loyer"
    RELANCE_LOYER = "relance_loyer", "Relance de loyer"
    GERANT_CREE = "gerant_cree", "Premier gérant créé par la commande d'installation"
    DOCUMENT_RATTACHE = "document_rattache", "Document sans propriétaire rattaché à un compte"
    ECHEANCE_CONFORMITE = "echeance_conformite", "Échéance de conformité (création, modification, faite, rouverte)"
    AGENCE_CHANGEE = "agence_changee", "Agence active changée (de, vers)"
    REGLE_CONFORMITE = "regle_conformite", "Règle de la matrice réglementaire (création, modification, validation, retrait)"
    # SEC-19 : second facteur, administration, privilèges, sessions, finances. Jamais de secret ni de code dans les détails.
    MFA_ACTIVE = "mfa_active", "Second facteur activé"
    MFA_REUSSI = "mfa_reussi", "Second facteur vérifié"
    MFA_ECHEC = "mfa_echec", "Second facteur refusé ou bloqué"
    MFA_CODE_SECOURS = "mfa_code_secours", "Code de secours utilisé ou régénéré"
    MFA_REINITIALISE = "mfa_reinitialise", "Second facteur réinitialisé"
    REAUTHENTIFICATION = "reauthentification", "Ré-authentification par mot de passe (opération sensible)"
    COMPTE_PRIVILEGIE = "compte_privilegie", "Compte privilégié créé ou privilège accordé/retiré (is_staff, is_superuser)"
    PERMISSIONS_MODIFIEES = "permissions_modifiees", "Permissions ou groupes d'un compte modifiés"
    ELEVATION_REFUSEE = "elevation_refusee", "Tentative d'élévation de privilège refusée"
    ACTION_ADMINISTRATION = "action_administration", "Action d'administration (ajout, modification, suppression, action groupée)"
    SESSIONS_REVOQUEES = "sessions_revoquees", "Sessions d'un compte révoquées"
    SESSION_ADMIN_EXPIREE = "session_admin_expiree", "Session d'administration expirée par inactivité"
    MODIFICATION_FINANCIERE = "modification_financiere", "Fiche financière ou comptable créée ou modifiée"


class Resultat(models.TextChoices):
    SUCCES = "succes", "Succès"
    ECHEC = "echec", "Échec"
    REFUS = "refus", "Refus"


class AuditQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError("La piste d'audit est en ajout seul : mise à jour interdite.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise PermissionError("La piste d'audit est en ajout seul : mise à jour interdite.")

    def delete(self):
        raise PermissionError("La piste d'audit est en ajout seul : suppression interdite.")


class AuditEvent(models.Model):
    horodatage = models.DateTimeField(auto_now_add=True, db_index=True)
    acteur_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    organisation_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    action = models.CharField(max_length=40, choices=Action.choices, db_index=True)
    objet_type = models.CharField(max_length=100, blank=True)
    objet_id = models.CharField(max_length=64, blank=True)
    resultat = models.CharField(max_length=10, choices=Resultat.choices, default=Resultat.SUCCES)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)
    # SEC-19 : identifiant de corrélation (celui de la requête, en-tête X-Request-ID) pour relier les événements d'une même action.
    correlation_id = models.CharField(max_length=64, blank=True, default="", db_index=True)

    objects = AuditQuerySet.as_manager()

    class Meta:
        ordering = ["-id"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("La piste d'audit est en ajout seul : un événement existant ne se modifie pas.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("La piste d'audit est en ajout seul : suppression interdite.")

    def __str__(self):
        return f"{self.horodatage:%Y-%m-%d %H:%M:%S} {self.action} {self.resultat}"
