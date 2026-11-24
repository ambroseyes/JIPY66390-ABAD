"""Unicité par compte dans les formulaires.

Django ignore les contraintes qui portent sur un champ absent du formulaire : `user` n'y figure pas, donc
un doublon du même compte irait jusqu'à la base et finirait en erreur 500. Ce mixin refuse le doublon
avec un message sur le champ concerné.
"""


class PerAccountUniqueMixin:
    per_account_unique = ()
    duplicate_message = "Cette valeur est déjà utilisée dans votre compte."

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
            others = model.objects.filter(user=self.user, **{name: value}).exclude(pk=self.instance.pk)
            if others.exists():
                self.add_error(name, self.duplicate_message)
        return cleaned
