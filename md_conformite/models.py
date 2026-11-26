"""MOD-00 minimal (Phase 5, P5.1) : échéances de conformité saisies à la main.

Aucune règle légale ici : la personne saisit elle-même l'échéance. L'outil suit (à faire, faite) et ne certifie jamais qu'une
obligation est remplie ; les règles datées et sourcées viendront d'une matrice validée par un juriste (P5.4, non commencé).
"""
from django.contrib.auth.models import User
from django.db import models


class EcheanceConformite(models.Model):
    A_FAIRE, FAIT = "a_faire", "fait"
    STATUTS = [(A_FAIRE, "À faire"), (FAIT, "Fait")]
    # Libellés affichés : « Fait » dit qu'une échéance SAISIE est faite, jamais que l'obligation est remplie.
    FAITE, EN_RETARD, A_VENIR = "Fait", "En retard", "À venir"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="echeances_conformite",
                             verbose_name="Compte propriétaire", editable=False)
    intitule = models.CharField("Intitulé", max_length=200)
    date_echeance = models.DateField("Échéance", db_index=True)
    statut = models.CharField("Statut", max_length=10, choices=STATUTS, default=A_FAIRE)
    date_realisation = models.DateField("Faite le", null=True, blank=True)
    notes = models.TextField("Notes", blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date_echeance", "pk"]
        indexes = [models.Index(fields=["user", "date_echeance"], name="echeance_conformite_user_date")]
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(statut="a_faire", date_realisation__isnull=True)
                           | models.Q(statut="fait", date_realisation__isnull=False)),
                name="echeance_conformite_statut_et_date_coherents"),
        ]

    def statut_affiche(self, aujourd_hui):
        if self.statut == self.FAIT:
            return self.FAITE
        return self.EN_RETARD if self.date_echeance < aujourd_hui else self.A_VENIR

    def __str__(self):
        return f"{self.intitule} ({self.date_echeance:%d/%m/%Y})"
