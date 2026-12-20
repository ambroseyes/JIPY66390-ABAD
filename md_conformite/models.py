"""MOD-00 minimal (Phase 5, P5.1) : échéances de conformité saisies à la main.

Aucune règle légale ici : la personne saisit elle-même l'échéance. L'outil suit (à faire, faite) et ne certifie jamais qu'une
obligation est remplie ; les règles datées et sourcées viendront d'une matrice validée par un juriste (P5.4, non commencé).
"""
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import F, Q
from core.models import RattacheAUneAgence


class EcheanceConformite(RattacheAUneAgence):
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
    # P5.4 (suite) : règle de la matrice appliquée. Version PRÉCISE de la règle et date de départ utilisées pour calculer l'échéance,
    # pour pouvoir l'expliquer. RESTRICT : une règle utilisée ne disparaît pas. Les deux vont ensemble (contrainte ci-dessous).
    regle = models.ForeignKey("RegleConformite", on_delete=models.RESTRICT, related_name="echeances", null=True, blank=True,
                              editable=False, verbose_name="Règle appliquée")
    point_de_depart = models.DateField("Point de départ du calcul", null=True, blank=True, editable=False)
    # Suite automatique : l'échéance dont celle-ci est la suivante. SET_NULL : supprimer l'ancienne ne supprime pas la suivante.
    # La contrainte ci-dessous garantit AU PLUS UNE suivante par échéance : rouvrir puis refaire ne crée jamais de doublon.
    precedente = models.ForeignKey("self", on_delete=models.SET_NULL, related_name="suivantes", null=True, blank=True,
                                   editable=False, verbose_name="Échéance précédente")
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date_echeance", "pk"]
        indexes = [models.Index(fields=["user", "date_echeance"], name="echeance_conformite_user_date")]
        constraints = [
            models.UniqueConstraint(fields=["precedente"], condition=Q(precedente__isnull=False),
                                    name="echeance_conformite_une_seule_suivante"),
            models.CheckConstraint(
                condition=(Q(regle__isnull=True, point_de_depart__isnull=True)
                           | Q(regle__isnull=False, point_de_depart__isnull=False)),
                name="echeance_conformite_regle_et_depart_ensemble"),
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


# ---------------------------------------------------------------------------------------------------------------------
# P5.4, structure seulement : la matrice réglementaire versionnée.
#
# AUCUNE règle légale n'est écrite ni livrée dans le code ou dans les migrations : la matrice réelle viendra d'un juriste
# (REQ-DEC-05 et 20) et s'entrera par l'administration. Une règle n'est utilisable que validée, complète, sourcée et en vigueur ;
# une règle validée ne se modifie jamais (on crée une nouvelle version) ; une règle FICTIVE (jeu de test) porte toujours la marque
# ci-dessous dans son intitulé et le moteur la refuse hors des tests.
# ---------------------------------------------------------------------------------------------------------------------
MARQUE_FICTIVE = "[FICTIF]"
PERIODICITE_MAXIMALE_EN_MOIS = 1200  # cent ans : au-delà, la saisie est une erreur


class RegleConformite(models.Model):
    BROUILLON, VALIDEE, RETIREE = "brouillon", "validee", "retiree"
    STATUTS = [(BROUILLON, "Brouillon"), (VALIDEE, "Validée"), (RETIREE, "Retirée")]
    CHAMPS_LIBRES = ("statut", "modifie_le", "cree_le", "id")  # seuls champs qui peuvent changer sur une règle validée

    code = models.SlugField("Code de la règle", max_length=60)
    version = models.PositiveIntegerField("Version", validators=[MinValueValidator(1)])
    profil = models.CharField("Qui est concerné", max_length=100,
                              help_text="Profil d'agence ou de bien auquel la règle s'applique (à définir avec le juriste).")
    intitule = models.CharField("Obligation", max_length=200)
    periodicite_mois = models.PositiveSmallIntegerField(
        "Périodicité (mois)", null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(PERIODICITE_MAXIMALE_EN_MOIS)],
        help_text="Nombre de mois entre deux réalisations. La date de départ est la dernière réalisation.")
    source = models.TextField("Source", blank=True, help_text="Texte officiel, article, adresse : jamais de mémoire.")
    date_consultation = models.DateField("Source consultée le", null=True, blank=True)
    reference_validation = models.CharField(
        "Référence de la validation", max_length=200, blank=True,
        help_text="Référence du document de validation par le juriste (jamais un nom de personne).")
    date_validation = models.DateField("Validée le", null=True, blank=True)
    valide_du = models.DateField("En vigueur du", null=True, blank=True)
    valide_au = models.DateField("Jusqu'au (inclus)", null=True, blank=True,
                                 help_text="Vide : sans date de fin connue.")
    statut = models.CharField("Statut", max_length=10, choices=STATUTS, default=BROUILLON)
    fictive = models.BooleanField("Règle fictive (jeu de test)", default=False,
                                  help_text="Réservé aux tests : le moteur refuse une règle fictive hors des tests.")
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code", "profil", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["code", "profil", "version"], name="regle_conformite_version_unique"),
            models.CheckConstraint(
                condition=(Q(statut__in=["brouillon", "retiree"])
                           | (~Q(source="") & ~Q(reference_validation="") & Q(date_consultation__isnull=False)
                              & Q(date_validation__isnull=False) & Q(valide_du__isnull=False) & Q(periodicite_mois__isnull=False) & Q(periodicite_mois__gte=1)
                              & Q(date_validation__gte=F("date_consultation")))),
                name="regle_conformite_validee_complete"),
            models.CheckConstraint(
                condition=Q(valide_au__isnull=True) | (Q(valide_du__isnull=False) & Q(valide_au__gte=F("valide_du"))),
                name="regle_conformite_periode_coherente"),
            models.CheckConstraint(
                condition=Q(fictive=False) | Q(intitule__startswith=MARQUE_FICTIVE),
                name="regle_conformite_fictive_marquee"),
        ]

    def manques(self):
        """Ce qui manque pour qu'une règle soit utilisable ; liste vide si elle est complète."""
        manque = []
        if not (self.source or "").strip():
            manque.append("la source")
        if not (self.reference_validation or "").strip():
            manque.append("la référence de validation")
        for champ, libelle in (("date_consultation", "la date de consultation de la source"),
                               ("date_validation", "la date de validation"), ("valide_du", "le début de la période de vigueur")):
            if getattr(self, champ) is None:
                manque.append(libelle)
        if not self.periodicite_mois or self.periodicite_mois < 1:
            manque.append("la périodicité")
        return manque

    def _verifier_immuabilite(self, verrouiller=False):
        """Une règle validée ne se modifie pas (sauf pour être retirée) ; une règle retirée est définitive.

        `verrouiller` : relit la ligne sous verrou (à appeler dans une transaction) pour que personne ne puisse la valider entre
        ce contrôle et l'écriture qui suit.
        """
        if self.pk is None:
            return None
        lignes = type(self).objects.select_for_update() if verrouiller else type(self).objects
        ancien = lignes.filter(pk=self.pk).first()
        if ancien is None or ancien.statut == self.BROUILLON:
            return ancien
        modifies = [f.name for f in self._meta.concrete_fields
                    if f.name not in self.CHAMPS_LIBRES and getattr(ancien, f.name) != getattr(self, f.name)]
        transition_permise = (ancien.statut, self.statut) in {(self.VALIDEE, self.VALIDEE), (self.VALIDEE, self.RETIREE),
                                                                (self.RETIREE, self.RETIREE)}
        if modifies or not transition_permise:
            raise ValidationError(
                "Une règle validée ne se modifie pas et une règle retirée est définitive : créez une nouvelle version.")
        return ancien

    def _operation_a_journaliser(self, ancien):
        """Ce qu'il faut inscrire dans la piste d'audit après cette écriture, ou None si rien n'a changé."""
        if ancien is None:
            return "creee"
        if ancien.statut != self.statut:
            return "validee" if self.statut == self.VALIDEE else "retiree"
        changes = any(getattr(ancien, f.name) != getattr(self, f.name)
                      for f in self._meta.concrete_fields if f.name not in self.CHAMPS_LIBRES)
        return "modifiee" if changes else None

    def _journaliser(self, operation):
        """Piste d'audit : qui a fait quoi sur quelle règle. Jamais la source ni la référence de validation.

        Appelé APRÈS la transaction d'écriture : une panne de la piste est journalisée par le service d'audit et ne bloque jamais
        le changement (et ne peut pas abîmer la transaction en cours).
        """
        from audit import context  # import tardif : l'audit dépend de l'organisation, pas du modèle de la matrice
        from audit.models import Action
        from audit.services import record
        record(Action.REGLE_CONFORMITE, request=context.current_request(), objet_type=self._meta.label_lower,
               objet_id=self.pk, details={"operation": operation, "code": self.code, "version": self.version,
                                          "statut": self.statut})

    def clean(self):
        super().clean()
        self._verifier_immuabilite()
        if self.statut == self.VALIDEE and self.manques():
            raise ValidationError("Une règle ne peut être validée qu'avec " + ", ".join(self.manques()) + ".")

    def save(self, *args, **kwargs):
        with transaction.atomic():  # contrôle et écriture ensemble, sous verrou : une validation concurrente ne peut pas être écrasée
            ancien = self._verifier_immuabilite(verrouiller=True)
            operation = self._operation_a_journaliser(ancien)
            super().save(*args, **kwargs)
        if operation:
            self._journaliser(operation)

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            statut_en_base = type(self).objects.select_for_update().filter(pk=self.pk).values_list("statut", flat=True).first()
            if statut_en_base not in (None, self.BROUILLON):
                raise ValidationError(
                    "Seul un brouillon se supprime : une règle validée ou retirée garde la trace de ce qui a été appliqué.")
            return super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.code} v{self.version} ({self.profil})"
