"""Documents (GED) : classeurs et documents du compte connecté, avec téléchargement contrôlé."""
import logging
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from abonnements.services import AbonnementRefuseError, verifier_depot
from core.fichiers import lecture_permise, refuser_lecture, refuser_non_valide, reponse_telechargement
from core.pagination import paginer
from core.services import organisation_de
from core.scope import fiches_de_l_agence
from audit.models import Action
from audit.services import record
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods

from md_GED.forms import ClasseGDForm, DocumentGDForm
from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
from core.listes import ConfigurationListe, appliquer, lire_etat

logger = logging.getLogger(__name__)
LOGIN = "accounts_login"


LISTE_CLASSEURS = ConfigurationListe(colonnes={"nom": "name", "documents": "nombre_de_documents"}, recherche=("name",), ordre_par_defaut=("name", "pk"))

def _mes_classeurs(request):
    return fiches_de_l_agence(FICHE_CLASSEUR.objects.all(), request.user)


def _mes_documents(request):
    return fiches_de_l_agence(FICHE_DOCUMENT.objects.all(), request.user).select_related("classeur", "proprietaire")


def _supprimer_le_fichier(document):
    """Efface le fichier du disque ; une erreur est journalisée mais ne bloque jamais la suppression."""
    try:
        document.fichier.delete(save=False)
    except OSError:
        logger.exception("Suppression du fichier impossible : %s", document.fichier.name)


@login_required(login_url=LOGIN)
def index_ged(request):
    return render(request, "md_GD/hub.html", {
        "nav_actif": "documents",
        "nb_classeurs": _mes_classeurs(request).count(),
        "nb_documents": _mes_documents(request).count(),
    })


# -- classeurs ---------------------------------------------------------------
@login_required(login_url=LOGIN)
def liste_classeurs(request):
    etat = lire_etat(request, LISTE_CLASSEURS)
    classeurs = paginer(request, appliquer(_mes_classeurs(request).annotate(nombre_de_documents=Count("documents")), LISTE_CLASSEURS, etat))  # un seul comptage SQL
    return render(request, "md_GD/classeurs.html", {
        "nav_actif": "documents", "classeurs": classeurs, "etat_liste": etat,
        "lignes": [(c, c.nombre_de_documents) for c in classeurs],
    })


def _formulaire_classeur(request, instance):
    form = ClasseGDForm(request.POST if request.method == "POST" else None, instance=instance, user=request.user)
    if request.method == "POST" and form.is_valid():
        classeur = form.save(commit=False)
        if instance is None:  # l'auteur reste celui qui a créé la fiche
            classeur.user = request.user
        classeur.save()
        messages.success(request, "Classeur modifié." if instance else "Classeur enregistré.")
        return redirect("list_classGD")
    return render(request, "md_GD/classeur_form.html", {
        "nav_actif": "documents", "form": form, "instance": instance,
        "titre": f"Modifier le classeur {instance.name}" if instance else "Nouveau classeur",
    })


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_classeur(request):
    return _formulaire_classeur(request, None)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def update_classeur(request, ged_id):
    return _formulaire_classeur(request, get_object_or_404(_mes_classeurs(request), pk=ged_id))


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def supprimer_classeur(request, ged_id):
    classeur = get_object_or_404(_mes_classeurs(request), pk=ged_id)
    nb = FICHE_DOCUMENT.objects.filter(classeur=classeur).count()
    refus = None
    if nb:
        refus = (f"Ce classeur contient {nb} document{'s' if nb > 1 else ''}. "
                 f"Déplacez-{'les' if nb > 1 else 'le'} ou supprimez-{'les' if nb > 1 else 'le'} "
                 "avant de supprimer le classeur.")
    if request.method == "POST":
        if refus:
            messages.error(request, refus)
        else:
            try:
                with transaction.atomic():
                    classeur.delete()
            except IntegrityError:  # un document apparu depuis le comptage : la base refuse (RESTRICT), rien n'est perdu
                logger.exception("suppression du classeur %s refusée par la base", classeur.pk)
                messages.error(request, "Un document vient d'être ajouté à ce classeur : il n'a pas été supprimé.")
            else:
                messages.success(request, "Classeur supprimé.")
        return redirect("list_classGD")
    return render(request, "md_GD/confirmer.html", {
        "nav_actif": "documents", "titre": f"Supprimer le classeur {classeur.name}",
        "retour": "list_classGD", "libelle_retour": "Classeurs", "refus": refus,
        "question": "Voulez-vous vraiment supprimer ce classeur ? Cette action est définitive.",
        "details": [("Classeur", classeur.name)], "bouton": "Supprimer définitivement",
    })


# -- documents -----------------------------------------------------------------
@login_required(login_url=LOGIN)
def liste_documents(request):
    return render(request, "md_GD/documents.html", {
        "nav_actif": "documents", "documents": paginer(request, _mes_documents(request).order_by("-id"))})


def _depot_permis(form, instance, user) -> bool:
    """Quotas de l'offre (documents, stockage) vérifiés au dépôt d'un NOUVEAU document ; un refus s'affiche dans le formulaire, rien n'est stocké."""
    fichier = form.cleaned_data.get("fichier")
    if instance is not None or fichier is None:
        return True
    try:
        verifier_depot(organisation_de(user), fichier.size)
    except AbonnementRefuseError as refus:
        form.add_error(None, str(refus))
        return False
    return True


def _formulaire_document(request, instance):
    ancien_fichier = instance.fichier.name if instance else None
    donnees = request.POST if request.method == "POST" else None
    form = DocumentGDForm(donnees, request.FILES if donnees is not None else None,
                          instance=instance, user=request.user)
    if request.method == "POST" and form.is_valid() and _depot_permis(form, instance, request.user):
        document = form.save(commit=False)
        if instance is None:
            document.user = request.user
        document.save()
        if ancien_fichier and ancien_fichier != document.fichier.name:
            try:
                document.fichier.storage.delete(ancien_fichier)
            except OSError:
                logger.exception("Ancien fichier non supprimé : %s", ancien_fichier)
        messages.success(request, "Document modifié." if instance else "Document enregistré.")
        return redirect("list_docGD")
    return render(request, "md_GD/document_form.html", {
        "nav_actif": "documents", "form": form, "instance": instance,
        "titre": f"Modifier le document {instance.name}" if instance else "Nouveau document",
        "nb_classeurs": form.fields["classeur"].queryset.count(),
    })


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_document(request):
    return _formulaire_document(request, None)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def update_document(request, doc_id):
    return _formulaire_document(request, get_object_or_404(_mes_documents(request), pk=doc_id))


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def supprimer_document(request, doc_id):
    document = get_object_or_404(_mes_documents(request), pk=doc_id)
    if request.method == "POST":
        _supprimer_le_fichier(document)
        document.delete()
        messages.success(request, "Document supprimé.")
        return redirect("list_docGD")
    return render(request, "md_GD/confirmer.html", {
        "nav_actif": "documents", "titre": f"Supprimer le document {document.name}",
        "retour": "list_docGD", "libelle_retour": "Documents", "refus": None,
        "question": "Voulez-vous vraiment supprimer ce document et son fichier ? Cette action est définitive.",
        "details": [("Document", document.name), ("Classeur", document.classeur or "Aucun")],
        "bouton": "Supprimer définitivement",
    })


@login_required(login_url=LOGIN)
def telecharger_document(request, doc_id):
    """Seul le compte propriétaire reçoit le fichier, toujours en téléchargement (jamais affiché dans la page)."""
    if not lecture_permise(request.user):
        return refuser_lecture(request, "document")
    document = get_object_or_404(_mes_documents(request), pk=doc_id)
    if document.statut_controle != "valide":
        return refuser_non_valide(request, "document")
    try:
        fichier = document.fichier.open("rb")
    except (FileNotFoundError, ValueError) as erreur:
        raise Http404("Fichier introuvable") from erreur  # la cause reste dans les journaux : un fichier manquant se diagnostique
    nom = f"{slugify(document.name) or 'document'}{Path(document.fichier.name).suffix.lower()}"
    record(Action.TELECHARGEMENT_DOCUMENT, request=request, objet_type="document", objet_id=document.pk)
    return reponse_telechargement(fichier, document.fichier.name, nom)
