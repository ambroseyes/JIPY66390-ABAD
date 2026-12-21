"""Erreurs d'une transformation de compte (messages lisibles, affichables tels quels)."""


class TransformationError(Exception):
    """Racine des refus de transformation."""


class TransformationRefuseeError(TransformationError):
    """La transformation n'est pas possible dans la situation actuelle ; `bloqueurs` dit pourquoi."""

    def __init__(self, bloqueurs):
        self.bloqueurs = tuple(bloqueurs)
        super().__init__(" ; ".join(self.bloqueurs))


class TransformationNonAutoriseeError(TransformationError):
    """L'auteur n'a pas le droit de demander cette transformation."""
