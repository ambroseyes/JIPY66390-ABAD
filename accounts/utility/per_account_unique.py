"""Unicité par organisation dans les formulaires.

Django ignore les contraintes qui portent sur un champ absent du formulaire : `user` n'y figure pas, donc
un doublon du même compte irait jusqu'à la base et finirait en erreur 500. Ce mixin refuse le doublon
avec un message sur le champ concerné. La base garantit l'unicité par compte (contrainte
(user, champ)) ; le formulaire l'étend à l'organisation : un collègue ne crée pas le même code.
"""
from core.scope import utilisateurs_du_perimetre


class PerAccountUniqueMixin:
    per_account_unique = ()
    duplicate_message = "Cette valeur est déjà utilisée dans votre agence."

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean(self):
        cleaned = super().clean()
        if self.user is None:
            return cleaned
        model = self._meta.model
        for name in self.per_account_unique:
            value = cleaned.get(name)
            if value in (None, ""):
                continue
            others = model.objects.filter(user__in=utilisateurs_du_perimetre(self.user), **{name: value}).exclude(pk=self.instance.pk)
            if others.exists():
                self.add_error(name, self.duplicate_message)
        return cleaned
