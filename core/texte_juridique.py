"""Mise en page d'un texte juridique saisi en markdown minimal : titres, paragraphes, listes à puces, gras.

Le résultat est une structure (jamais du HTML) que le gabarit affiche avec l'échappement automatique de Django : aucun balisage saisi dans le texte
n'est interprété, et aucun `|safe` n'est nécessaire. Seules ces marques sont reconnues ; tout le reste est du texte.

Blocs : ("titre2", segments) pour `# ` et `## ` ; ("titre3", segments) pour `### ` ; ("paragraphe", segments) ; ("liste", [segments, …]).
Un segment est (texte, gras).
"""
Segments = tuple[tuple[str, bool], ...]


def _segments(texte: str) -> Segments:
    morceaux = texte.split("**")
    if len(morceaux) % 2 == 0:                 # un `**` jamais refermé : on ne devine pas, tout reste du texte
        return ((texte, False),)
    return tuple((m, i % 2 == 1) for i, m in enumerate(morceaux) if m)


def vers_blocs(contenu: str) -> list[tuple]:
    blocs: list[tuple] = []
    paragraphe: list[str] = []
    liste: list[Segments] = []

    def clore_paragraphe():
        if paragraphe:
            blocs.append(("paragraphe", _segments(" ".join(paragraphe))))
            paragraphe.clear()

    def clore_liste():
        if liste:
            blocs.append(("liste", list(liste)))
            liste.clear()

    for ligne in contenu.splitlines():
        texte = ligne.strip()
        if not texte:
            clore_paragraphe()
            clore_liste()
        elif texte.startswith("### "):
            clore_paragraphe(); clore_liste()
            blocs.append(("titre3", _segments(texte[4:].strip())))
        elif texte.startswith("## ") or texte.startswith("# "):
            clore_paragraphe(); clore_liste()
            blocs.append(("titre2", _segments(texte.lstrip("#").strip())))
        elif texte.startswith("- "):
            clore_paragraphe()
            liste.append(_segments(texte[2:].strip()))
        else:
            clore_liste()
            paragraphe.append(texte)
    clore_paragraphe()
    clore_liste()
    return blocs
