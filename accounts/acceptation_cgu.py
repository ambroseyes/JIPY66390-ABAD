"""Inscription : acceptation des conditions générales d'utilisation (voir core/acceptations.py pour la preuve).

Sans CGU publiée en vigueur, les formulaires d'inscription sont fermés (503) : on n'ouvre pas un compte en simulant une acceptation. Avec une CGU, le
formulaire présente la version et son empreinte ; le serveur relit tout à l'envoi et n'enregistre que l'empreinte du texte publié.
"""
from django.shortcuts import render

from core.models import DocumentJuridique

MESSAGE_CASE = "Pour créer votre compte, vous devez accepter les conditions générales d'utilisation (case à cocher ci-dessous)."
MESSAGE_CHANGEES = ("Les conditions générales d'utilisation ont changé depuis l'affichage de ce formulaire. "
                    "Relisez la version à jour ci-dessous et acceptez-la pour continuer.")


def reponse_inscription_fermee(request):
    return render(request, "accounts/inscription_fermee.html", status=503)


class CguRequise:
    """Pour une vue d'inscription en classe, à placer après `InscriptionPubliqueRequise` : sans CGU en vigueur, la page est fermée (GET comme POST)."""

    def dispatch(self, request, *args, **kwargs):
        self.cgu = DocumentJuridique.en_vigueur("cgu")
        if self.cgu is None:
            return reponse_inscription_fermee(request)
        self.context["cgu"] = self.cgu
        return super().dispatch(request, *args, **kwargs)

    def conflit(self, request, form):
        """La version présentée n'est plus applicable : on présente la version à jour (409). Sans CGU en vigueur, l'inscription est fermée."""
        self.cgu = DocumentJuridique.en_vigueur("cgu")
        if self.cgu is None:
            return reponse_inscription_fermee(request)
        self.context["cgu"] = self.cgu
        self.context["form"] = form
        form.add_error(None, MESSAGE_CHANGEES)
        return render(request, self.template_name, self.context, status=409)


def lire_acceptation(donnees):
    """(acceptation, message) : `acceptation` = champs à vérifier côté serveur si la case est cochée et la version lisible ; sinon `message` explique."""
    if donnees.get("accepte_cgu") != "on":
        return None, MESSAGE_CASE
    try:
        version_id = int(donnees.get("version_cgu", ""))
    except ValueError:
        return None, MESSAGE_CHANGEES
    return {"version_id": version_id, "empreinte_presentee": donnees.get("empreinte_cgu", "")}, None
