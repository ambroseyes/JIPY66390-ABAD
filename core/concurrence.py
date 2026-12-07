"""Protection contre les modifications concurrentes (verrouillage optimiste), sans colonne de version ni migration.

Quand deux personnes ouvrent la même fiche, la seconde à enregistrer écraserait en silence le travail de la première. Chaque formulaire de
modification porte donc un champ caché `etat_de_la_fiche` : l'EMPREINTE des valeurs que ce formulaire édite, telles qu'elles sont en base au
moment où la page est affichée. À l'envoi, le serveur la recalcule sur la fiche actuelle :
  - identique : rien n'a bougé, l'enregistrement se poursuit ;
  - différente : quelqu'un a modifié la fiche entre-temps. Rien n'est enregistré ; la saisie reste affichée avec un message, et le champ caché
    prend l'état ACTUEL, de sorte qu'un second « Enregistrer » écrase en connaissance de cause (choix explicite de la personne).

Choix de conception :
  - L'empreinte ne porte que sur les champs du formulaire : une modification d'un champ que ce formulaire n'édite pas n'est pas un conflit.
  - Un champ absent de l'envoi (ancien navigateur, script) n'est pas contrôlé : ce n'est pas un contrôle de sécurité (l'autorisation reste celle
    de `core.autorisation`), seulement une aide contre l'écrasement involontaire. Les tests exigent la présence du champ sur chaque page protégée.
  - Fenêtre résiduelle : entre le contrôle et l'écriture, une troisième modification reste possible (quelques millisecondes). Un verrou de
    ligne (`select_for_update`) la fermerait ; il n'est pas utilisé ici parce que SQLite ne le propose pas.
"""
import hashlib
import json

from django import forms
from django.core.exceptions import FieldDoesNotExist
from django.core.serializers.json import DjangoJSONEncoder
from django.utils.functional import cached_property

NOM_DU_CHAMP = "etat_de_la_fiche"
LONGUEUR = 20
MESSAGE = ("Cette fiche a été modifiée par une autre personne (ou dans un autre onglet) depuis que vous l'avez ouverte. "
           "Vos modifications n'ont pas été enregistrées : relisez-les. Enregistrez de nouveau pour remplacer la version actuelle, "
           "ou rechargez la page pour voir ce qui a changé.")


def empreinte(instance, champs) -> str:
    """Empreinte courte, stable, des valeurs de `champs` (noms de champs du modèle) pour `instance` ; `champs` inconnus du modèle ignorés."""
    meta = instance._meta
    valeurs = {}
    for nom in sorted(champs):
        try:
            champ = meta.get_field(nom)
        except FieldDoesNotExist:      # champ du formulaire qui n'est pas un champ du modèle : hors empreinte
            continue
        if champ.many_to_many:
            valeurs[nom] = sorted(getattr(instance, nom).values_list("pk", flat=True))
        elif hasattr(champ, "value_from_object"):
            valeurs[nom] = champ.value_from_object(instance)
    texte = json.dumps(valeurs, sort_keys=True, cls=DjangoJSONEncoder, default=str)
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()[:LONGUEUR]


class ControleDeConcurrence:
    """À placer AVANT forms.ModelForm dans les bases d'un formulaire de modification ; sans effet à la création (pas encore de fiche)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._empreinte_actuelle = None
        if getattr(self.instance, "pk", None) is not None:
            self._empreinte_actuelle = empreinte(self.instance, list(self.fields))
            self.fields[NOM_DU_CHAMP] = forms.CharField(required=False, widget=forms.HiddenInput, initial=self._empreinte_actuelle)

    @cached_property
    def changed_data(self):
        """Le champ d'état n'est jamais une modification de la personne : `has_changed()` et les vues qui s'y fient (ex. relance validée) l'ignorent."""
        return [nom for nom in super().changed_data if nom != NOM_DU_CHAMP]

    def clean(self):
        donnees = super().clean()
        if self._empreinte_actuelle is None:
            return donnees
        cle = self.add_prefix(NOM_DU_CHAMP)
        recu = (self.data.get(cle) or "").strip()
        if recu and recu != self._empreinte_actuelle:
            self.data = self.data.copy()
            self.data[cle] = self._empreinte_actuelle      # le prochain envoi est un remplacement voulu
            raise forms.ValidationError(MESSAGE, code="conflit")
        return donnees
