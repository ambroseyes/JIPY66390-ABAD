from django.shortcuts import render


def forbidden(request, message=""):
    """Réponse 403 : la page d'erreur du projet avec une explication lisible (jamais de détail technique)."""
    return render(request, "403.html", {"message": message}, status=403)
