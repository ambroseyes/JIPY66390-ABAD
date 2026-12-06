"""Texte d'aide d'un champ de nouveau mot de passe : les règles réelles des validateurs, en texte simple.

`password_validators_help_text_html` renvoie une liste HTML ; le composant de champ échappe l'aide (et la place dans un paragraphe), d'où ce texte brut."""
from django.contrib.auth.password_validation import password_validators_help_texts
from django.utils.functional import lazy


def _regles() -> str:
    return " ".join(password_validators_help_texts())


aide_nouveau_mot_de_passe = lazy(_regles, str)
