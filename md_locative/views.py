"""Locataires : liste, création, modification, suppression, toujours dans le périmètre de l'agence."""
import logging
import uuid
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import DatabaseError, DataError, IntegrityError, transaction
from django.db.models import Count, F, ProtectedError, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.views.decorators.http import require_GET, require_http_methods

from accounts.utility.confirm_delete import ConfirmDeleteMixin
from core.scope import fiches_de_l_agence
from md_GED.models import FICHE_DOCUMENT
from django.conf import settings

from audit.models import Action, Resultat
from audit.services import record
from md_locative.forms import BailForm, LocataireForm, ReglementForm, RelanceForm
from md_locative.loyers import generer_echeances
from md_locative.models import (DepotBail, DroitAcces, EcheanceLoyer, EntreeLocataire, FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat,
                                HistoriqueBail, MouvementLoyer, RelanceLoyer)
from core.pagination import paginer
from md_locative.reglements import LONGUEUR_CLE_MAX, ReglementRefuseError, annuler_cumul
from md_locative.reglements import enregistrer_reglement as enregistrer_reglement_du_journal
from md_locative import cycle_bail, relance_assistee
from md_locative.relances import (MESSAGE_VALIDATION_REQUISE, NIVEAUX, RelanceEnvoiError, RelanceImpossibleError,
                                  RelanceNonValideeError, contenu_pdf_relance, eligibilite,
                                  envoyer_par_email, rediger_relance, verifier)
from md_locative.quittances import QuittanceImpossibleError, contenu_quittance, pdf_quittance

LOGIN = "accounts_login"
logger = logging.getLogger(__name__)
NAV = "locataires"
DUPLICATE_MESSAGE = "Un locataire de votre agence a déjà cette adresse e-mail."


def _locataires_de_l_agence(request):
    return fiches_de_l_agence(FICHE_LOCATAIRE_locat.objects.all(), request.user)


@login_required(login_url=LOGIN)
def liste_locataires(request):
    locataires = (_locataires_de_l_agence(request)
                  .annotate(nb_baux=Count("baux", distinct=True) + Count("baux_en_colocation", distinct=True))
                  .order_by("name", "pk"))
    return render(request, "md_locative/locataires.html", {"nav_actif": NAV, "locataires": paginer(request, locataires)})


@login_required(login_url=LOGIN)
@require_GET
def detail_locataire(request, pk):
    """Fiche en consultation : texte statique, sans champ ; « Modifier » n'est proposé qu'à qui peut enregistrer (gabarit : `peut_ecrire`)."""
    locataire = get_object_or_404(_locataires_de_l_agence(request), pk=pk)
    baux = (FICHE_CONTRAT_BAIL_locat.objects.filter(Q(locataire=locataire) | Q(colocataires=locataire)).distinct().order_by("designation", "pk"))
    aujourd_hui = timezone.localdate()
    return render(request, "md_locative/locataire_detail.html", {
        "nav_actif": NAV, "locataire": locataire, "baux": [(bail, bail.statut(aujourd_hui)) for bail in baux]})


def _formulaire(request, locataire):
    form = LocataireForm(request.POST or None, instance=locataire, user=request.user)
    if request.method == "POST" and form.is_valid():
        enregistre = form.save(commit=False)
        if locataire is None:
            enregistre.user = request.user
        try:
            with transaction.atomic():
                enregistre.save()
        except IntegrityError:
            # Course entre deux envois simultanés : la contrainte de la base a refusé le doublon.
            form.add_error("email", DUPLICATE_MESSAGE)
        else:
            messages.success(request, "Locataire modifié." if locataire else "Locataire enregistré.")
            return redirect("liste_locataires")
    return render(request, "md_locative/locataire_form.html", {"nav_actif": NAV, "form": form, "locataire": locataire})


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_locataire(request):
    return _formulaire(request, None)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def modifier_locataire(request, pk):
    return _formulaire(request, get_object_or_404(_locataires_de_l_agence(request), pk=pk))


def _baux_du_locataire(locataire):
    """Les références des baux qui le lient (principal ou colocataire), terminés compris."""
    liens = FICHE_CONTRAT_BAIL_locat.objects.filter(locataire=locataire) | \
        FICHE_CONTRAT_BAIL_locat.objects.filter(colocataires=locataire)
    return sorted(set(liens.values_list("designation", flat=True)))


class SupprimerLocataire(ConfirmDeleteMixin, LoginRequiredMixin, View):
    """GET : confirmation sans écriture ; POST : suppression (réservée au gérant par le contrôle des rôles).

    Refusée tant qu'un bail (même terminé) relie ce locataire : l'historique d'un bail ne disparaît pas en silence.
    """
    libelle = "ce locataire"
    retour = "liste_locataires"
    libelle_retour = "Locataires"
    nav_actif = NAV

    def get_model(self, request, pk):
        try:
            return _locataires_de_l_agence(request).get(pk=pk)
        except FICHE_LOCATAIRE_locat.DoesNotExist:
            raise Http404 from None

    def extra_details(self, objet):
        baux = _baux_du_locataire(objet)
        return [("Baux liés (suppression impossible)", ", ".join(baux))] if baux else []

    def post(self, request, pk, *args, **kwargs):
        locataire = self.get_model(request, pk)
        baux = _baux_du_locataire(locataire)
        if baux:
            messages.error(request, "Ce locataire est lié aux baux " + ", ".join(baux)
                           + " : supprimez ou modifiez ces baux avant de le supprimer.")
            return redirect("liste_locataires")
        locataire.delete()
        messages.success(request, "Locataire supprimé.")
        return redirect("liste_locataires")


# -- baux -----------------------------------------------------------------------------------------------------------
def _baux_de_l_agence(request):
    return fiches_de_l_agence(FICHE_CONTRAT_BAIL_locat.objects.all(), request.user)


@login_required(login_url=LOGIN)
def liste_baux(request):
    aujourd_hui = timezone.localdate()
    baux = (_baux_de_l_agence(request).select_related("locataire", "proprietaire")
            .prefetch_related("colocataires").order_by("designation", "pk"))
    page = paginer(request, baux)
    lignes = [{"bail": bail, "statut": bail.statut(aujourd_hui)} for bail in page]
    return render(request, "md_locative/baux.html", {"nav_actif": "baux", "lignes": lignes, "page": page})


@login_required(login_url=LOGIN)
@require_GET
def detail_bail(request, pk):
    bail = get_object_or_404(_baux_de_l_agence(request).select_related("locataire", "proprietaire").prefetch_related("colocataires"), pk=pk)
    return render(request, "md_locative/bail_detail.html", {
        "nav_actif": "baux", "bail": bail, "statut": bail.statut(timezone.localdate()),
        "operations": [(nom, cycle_bail.LIBELLES[nom]) for nom in cycle_bail.operations_possibles(bail)],
        "historique": bail.historique.select_related("acteur")})


def _generer(bail):
    """Nombre d'échéances créées, ou None si l'écriture a échoué (la cause va aux journaux, jamais à l'écran)."""
    try:
        with transaction.atomic():
            return generer_echeances(bail)
    except (IntegrityError, DataError):
        logger.exception("génération de l'échéancier impossible (bail %s)", bail.pk)
        return None


def _formulaire_bail(request, bail):
    form = BailForm(request.POST or None, instance=bail, user=request.user)
    if request.method == "POST" and form.is_valid():
        enregistre = form.save(commit=False)
        if bail is None:
            enregistre.user = request.user
        try:
            with transaction.atomic():
                enregistre.save()
                form.save_m2m()
        except IntegrityError:
            # Course entre deux envois : la contrainte de la base a refusé la référence en double (seulement elle).
            form.add_error("designation", "Un bail de votre agence a déjà cette référence.")
        else:
            if bail is not None:  # modifier un bail ne réécrit jamais un échéancier existant
                messages.success(request, "Bail modifié.")
            else:
                creees = _generer(enregistre)
                if creees is None:
                    messages.warning(request, "Bail enregistré, mais ses échéances de loyer n'ont pas pu être générées : "
                                              "utilisez « Ajouter les mois manquants » sur la page de ses loyers.")
                else:
                    messages.success(request, f"Bail enregistré : {creees} échéance(s) de loyer créée(s).")
            return redirect("liste_baux")
    return render(request, "md_locative/bail_form.html", {"nav_actif": "baux", "form": form, "bail": bail})


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def add_bail(request):
    return _formulaire_bail(request, None)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def modifier_bail(request, pk):
    bail = get_object_or_404(_baux_de_l_agence(request), pk=pk)
    if not cycle_bail.modifiable_a_la_main(bail):
        messages.error(request, "Ce bail n'est plus en vigueur : il ne se modifie plus par ce formulaire. Utilisez les opérations du cycle de vie du bail.")
        return redirect("detail_bail", pk=bail.pk)
    return _formulaire_bail(request, bail)


def _reglements_du_bail(bail):
    return EcheanceLoyer.objects.filter(bail=bail, montant_regle__gt=0).count()


def _relances_du_bail(bail):
    return RelanceLoyer.objects.filter(echeance__bail=bail).count()


def _liens_proteges_du_bail(bail):
    """[(libellé, nombre)] des relations PROTECT récentes du bail (historique, entrée, états des lieux, accès externes, dépôts) : celles qui bloquent la suppression."""
    comptes = (("Lignes d'historique", HistoriqueBail.objects.filter(bail=bail).count()),
               ("Entrées de locataire", EntreeLocataire.objects.filter(bail=bail).count()),
               ("États des lieux", bail.etats_des_lieux.count()),
               ("Droits d'accès externes", DroitAcces.objects.filter(bail=bail).count()),
               ("Dépôts de bail", DepotBail.objects.filter(bail=bail).count()))
    return [(libelle, nombre) for libelle, nombre in comptes if nombre]


def _refus_liens_proteges(liens):
    detail = ", ".join(f"{nombre} {libelle[0].lower() + libelle[1:]}" for libelle, nombre in liens)
    return f"Ce bail ne peut pas être supprimé : il est relié à {detail}. Archivez-le plutôt (l'historique se conserve)."


class SupprimerBail(ConfirmDeleteMixin, LoginRequiredMixin, View):
    """GET : confirmation ; POST : suppression avec son échéancier non réglé.

    Refusée si un règlement est enregistré (historique financier) ou si des documents sont rattachés (ils pointent
    vers le bail sans suppression en cascade).
    """
    libelle = "ce bail"
    retour = "liste_baux"
    libelle_retour = "Baux"
    nav_actif = "baux"

    def get_model(self, request, pk):
        try:
            return _baux_de_l_agence(request).get(pk=pk)
        except FICHE_CONTRAT_BAIL_locat.DoesNotExist:
            raise Http404 from None

    def extra_details(self, objet):
        details = []
        reglements = _reglements_du_bail(objet)
        if reglements:
            details.append(("Règlements enregistrés (suppression impossible)", str(reglements)))
        relances = _relances_du_bail(objet)
        if relances:
            details.append(("Relances enregistrées (suppression impossible)", str(relances)))
        details.extend((f"{libelle} (suppression impossible)", str(nombre)) for libelle, nombre in _liens_proteges_du_bail(objet))
        return details

    def post(self, request, pk, *args, **kwargs):
        bail = self.get_model(request, pk)
        refus = None
        try:
            with transaction.atomic():
                # Les contrôles et la suppression se font sous le même verrou : rien ne peut s'ajouter entre les deux.
                verrouille = FICHE_CONTRAT_BAIL_locat.objects.select_for_update().get(pk=bail.pk)
                # Un règlement en cours verrouille son échéance : on prend les mêmes verrous AVANT de compter, sinon un paiement
                # validé entre le comptage et la suppression serait effacé avec l'échéancier.
                list(EcheanceLoyer.objects.select_for_update().filter(bail=verrouille).values_list("pk", flat=True))
                reglements = _reglements_du_bail(verrouille)
                relances = _relances_du_bail(verrouille)
                documents = FICHE_DOCUMENT.objects.filter(bail=verrouille).count()
                liens = _liens_proteges_du_bail(verrouille)
                if liens:
                    refus = _refus_liens_proteges(liens)
                elif reglements:
                    refus = f"Ce bail a {reglements} règlement(s) de loyer enregistré(s) : il ne peut pas être supprimé."
                elif relances:
                    refus = f"Ce bail a {relances} relance(s) de loyer enregistrée(s) : il ne peut pas être supprimé."
                elif documents:
                    refus = f"Ce bail a {documents} document(s) rattaché(s) : détachez-les ou supprimez-les d'abord."
                else:
                    verrouille.echeances_loyer.all().delete()
                    verrouille.delete()
        except (ProtectedError, IntegrityError):
            logger.exception("suppression du bail %s refusée par la base", bail.pk)
            refus = ("Ce bail vient d'être relié à d'autres données (relances, règlements, documents, états des lieux…) : "
                     "il n'a pas été supprimé, rien n'est perdu.")
        if refus:
            messages.error(request, refus)
        else:
            messages.success(request, "Bail supprimé.")
        return redirect("liste_baux")


# -- loyers ---------------------------------------------------------------------------------------------------------
def _echeances_de_l_agence(request):
    return fiches_de_l_agence(EcheanceLoyer.objects.all(), request.user)


@login_required(login_url=LOGIN)
def liste_loyers(request, pk):
    bail = get_object_or_404(_baux_de_l_agence(request).select_related("locataire"), pk=pk)
    aujourd_hui = timezone.localdate()
    echeances = list(bail.echeances_loyer.order_by("numero"))
    lignes = [{"echeance": e, "statut": e.statut(aujourd_hui)} for e in echeances]
    du = sum((e.montant for e in echeances), Decimal("0"))
    regle = sum((e.montant_regle for e in echeances), Decimal("0"))
    totaux = {"du": du, "regle": regle, "reste": du - regle,
              "en_retard": sum(1 for ligne in lignes if ligne["statut"] == EcheanceLoyer.STATUT_EN_RETARD)}
    return render(request, "md_locative/loyers.html", {"nav_actif": "baux", "bail": bail, "lignes": lignes, "totaux": totaux})


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def completer_echeancier(request, pk):
    """Ajoute les mois manquants (bail prolongé, durée indéterminée) sans toucher aux échéances existantes."""
    bail = get_object_or_404(_baux_de_l_agence(request), pk=pk)
    creees = _generer(bail)
    if creees is None:
        messages.error(request, "Les échéances n'ont pas pu être générées : vérifiez les dates et les montants du bail.")
    else:
        messages.success(request, f"{creees} échéance(s) de loyer ajoutée(s)." if creees else "L'échéancier est déjà complet.")
    return redirect("liste_loyers", pk=bail.pk)


def _montant_poste(request):
    """Le montant posté, normalisé à deux décimales pour être comparé au montant d'un règlement déjà enregistré (« » si illisible)."""
    try:
        return str(Decimal(request.POST.get("montant", "").replace(",", ".")).quantize(Decimal("0.01")))
    except (InvalidOperation, ValueError):
        return ""


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def enregistrer_reglement(request, pk):
    """Enregistre un règlement dans le journal ; la clé d'idempotence du formulaire fait qu'un double envoi ne règle qu'une fois."""
    echeance = get_object_or_404(_echeances_de_l_agence(request).select_related("bail"), pk=pk)
    cle = request.POST.get("cle_idempotence") or uuid.uuid4().hex
    if len(cle) > LONGUEUR_CLE_MAX:
        cle = uuid.uuid4().hex                       # une clé fournie par le client n'entre jamais dans la base si elle est démesurée
    form = ReglementForm(request.POST or None, echeance=echeance, initial={"montant": echeance.reste_a_payer, "cle_idempotence": cle})
    rejeu = request.method == "POST" and MouvementLoyer.objects.filter(echeance=echeance, cle_idempotence=cle).first()
    if rejeu and rejeu.sens == MouvementLoyer.REGLEMENT and str(rejeu.montant) == _montant_poste(request):
        messages.success(request, "Règlement déjà enregistré.")      # même clé, même montant : un rejeu, rien n'est refait
        return redirect("liste_loyers", pk=echeance.bail_id)
    if rejeu:
        form.add_error(None, "Cette clé d'idempotence a déjà servi pour un autre mouvement : rechargez la page avant de saisir un règlement.")
    elif request.method == "POST" and form.is_valid():
        montant, date = form.cleaned_data["montant"], form.cleaned_data["date_reglement"]
        try:
            enregistrer = enregistrer_reglement_du_journal(echeance.pk, montant, date, cle, request.user, timezone.localdate())
        except ReglementRefuseError as refus:
            form.add_error("montant", str(refus))
        except DatabaseError:
            logger.exception("règlement de l'échéance %s : écriture impossible (base de données)", echeance.pk)
            form.add_error(None, "Le règlement n'a pas pu être enregistré : réessayez dans un instant. Rien n'a été modifié.")
        else:
            record(Action.REGLEMENT_LOYER, request=request, objet_type="md_locative.echeanceloyer",
                   objet_id=echeance.pk, details={"operation": "enregistre", "montant": str(montant), "mouvement": enregistrer.mouvement.pk})
            messages.success(request, "Règlement enregistré.")
            return redirect("liste_loyers", pk=echeance.bail_id)
    return render(request, "md_locative/reglement_form.html",
                  {"nav_actif": "baux", "form": form, "echeance": echeance, "cle_idempotence": cle})


@login_required(login_url=LOGIN)
@require_GET
def telecharger_quittance(request, pk):
    """Quittance PDF d'un mois entièrement réglé ; sinon retour à l'échéancier avec l'explication."""
    echeance = get_object_or_404(
        _echeances_de_l_agence(request).select_related("bail__locataire", "bail__proprietaire"), pk=pk)
    try:
        contenu = contenu_quittance(echeance, timezone.localdate())
    except QuittanceImpossibleError:
        messages.error(request, "Une quittance n'est délivrée que pour un mois entièrement réglé.")
        return redirect("liste_loyers", pk=echeance.bail_id)
    reponse = HttpResponse(pdf_quittance(contenu), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{contenu.nom_fichier}"'
    add_never_cache_headers(reponse)  # document personnel : jamais conservé par un cache partagé
    record(Action.TELECHARGEMENT_DOCUMENT, request=request, objet_type="md_locative.echeanceloyer",
           objet_id=echeance.pk, details={"type": "quittance"})
    return reponse


class SupprimerReglement(ConfirmDeleteMixin, LoginRequiredMixin, View):
    """Annule le cumul réglé d'une échéance (erreur de saisie) : réservé au gérant (le nom de la route contient « supprim »)."""
    libelle = "le règlement de cette échéance"
    retour = "liste_baux"
    libelle_retour = "Baux"
    nav_actif = "baux"

    def get_model(self, request, pk):
        try:
            return _echeances_de_l_agence(request).get(pk=pk)
        except EcheanceLoyer.DoesNotExist:
            raise Http404 from None

    def extra_details(self, objet):
        return [("Montant réglé qui sera annulé", f"{objet.montant_regle} €")]

    def post(self, request, pk, *args, **kwargs):
        echeance = self.get_model(request, pk)
        bail_id = echeance.bail_id
        try:
            lignes = annuler_cumul(echeance.pk, request.user)
        except ReglementRefuseError as refus:
            messages.error(request, str(refus))
            return redirect("liste_loyers", pk=bail_id)
        except DatabaseError:
            logger.exception("annulation du règlement de l'échéance %s : écriture impossible (base de données)", echeance.pk)
            messages.error(request, "Le règlement n'a pas pu être annulé : réessayez dans un instant. Rien n'a été modifié.")
            return redirect("liste_loyers", pk=bail_id)
        record(Action.REGLEMENT_LOYER, request=request, objet_type="md_locative.echeanceloyer",
               objet_id=echeance.pk, details={"operation": "annule", "montant": str(sum((ligne.montant for ligne in lignes), Decimal("0")))})
        messages.success(request, "Règlement annulé.")
        return redirect("liste_loyers", pk=bail_id)


# -- relances de loyers impayés -------------------------------------------------------------------------------------
def _relances_de_l_agence(request):
    return fiches_de_l_agence(RelanceLoyer.objects.all(), request.user).select_related(
        "echeance__bail__locataire", "echeance__bail__proprietaire")


@login_required(login_url=LOGIN)
def liste_relances(request):
    """Les loyers en retard de l'agence, avec l'état de chaque niveau de relance et ce qu'on peut faire ensuite."""
    aujourd_hui = timezone.localdate()
    echeances = (fiches_de_l_agence(EcheanceLoyer.objects.all(), request.user).filter(date_echeance__lt=aujourd_hui, montant_regle__lt=F("montant"))
                 .select_related("bail__locataire").prefetch_related("relances").order_by("date_echeance", "pk"))
    page = paginer(request, echeances)
    lignes = []
    for echeance in page:
        par_niveau = {r.niveau: r for r in echeance.relances.all()}
        possibles = []
        for niveau in NIVEAUX:
            try:
                verifier(echeance, niveau, aujourd_hui, par_niveau)
            except RelanceImpossibleError:
                continue
            possibles.append(niveau)
        lignes.append({"echeance": echeance, "jours": (aujourd_hui - echeance.date_echeance).days,
                       "relances": [par_niveau[n] for n in NIVEAUX if n in par_niveau], "possibles": possibles})
    return render(request, "md_locative/relances.html", {"nav_actif": "baux", "lignes": lignes, "page": page})


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def creer_relance(request, pk, niveau):
    echeance = get_object_or_404(_echeances_de_l_agence(request).select_related("bail__locataire", "bail__proprietaire"), pk=pk)
    aujourd_hui = timezone.localdate()
    try:
        eligibilite(echeance, niveau, aujourd_hui)
        objet, corps = rediger_relance(echeance, niveau, aujourd_hui)
        with transaction.atomic():
            relance = RelanceLoyer.objects.create(user=echeance.user, echeance=echeance, niveau=niveau, objet=objet, corps=corps,
                                                  reste_a_la_redaction=echeance.reste_a_payer)
    except RelanceImpossibleError as erreur:
        messages.error(request, str(erreur))
        return redirect("liste_relances")
    except IntegrityError:  # deux créations simultanées : la contrainte de la base a refusé la seconde
        messages.error(request, f"La relance {niveau} existe déjà pour ce loyer.")
        return redirect("liste_relances")
    record(Action.RELANCE_LOYER, request=request, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
           details={"operation": "creee", "niveau": niveau})
    messages.success(request, "Brouillon créé : relisez-le et modifiez-le avant de l'envoyer.")
    return redirect("modifier_relance", pk=relance.pk)


@login_required(login_url=LOGIN)
@require_http_methods(["GET", "POST"])
def modifier_relance(request, pk):
    relance = get_object_or_404(_relances_de_l_agence(request), pk=pk)
    contexte = {"nav_actif": "baux", "relance": relance, "email_actif": settings.RENT_REMINDER_EMAIL_ENABLED}
    if relance.statut != RelanceLoyer.STATUT_ENVOYEE:   # solde relu à l'ouverture : ce que la personne voit est ce que la confirmation recontrôlera
        contexte.update(reste_actuel=relance.echeance.reste_a_payer,
                        motif_peremption=relance_assistee.motif_de_peremption(relance, relance.echeance, timezone.localdate()))
    if relance.statut == RelanceLoyer.STATUT_ENVOYEE:
        if request.method == "POST":
            messages.error(request, "Cette relance est déjà envoyée : elle n'est plus modifiable.")
            return redirect("liste_relances")
        return render(request, "md_locative/relance_form.html", {**contexte, "form": None})
    form = RelanceForm(request.POST or None, instance=relance)
    if request.method == "POST" and form.is_valid():
        validation_annulee = form.has_changed() and relance.validee_le is not None
        relance = form.save(commit=False)
        if validation_annulee:   # un texte modifié après validation doit être relu et validé de nouveau
            relance.validee_le, relance.validee_par = None, None
        relance.save()
        if validation_annulee:
            record(Action.RELANCE_LOYER, request=request, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
                   details={"operation": "validation_annulee", "niveau": relance.niveau})
            messages.warning(request, "Relance enregistrée : le texte a changé, la validation est annulée. Une personne doit la valider de nouveau.")
        else:
            messages.success(request, "Relance enregistrée.")
        return redirect("liste_relances")
    return render(request, "md_locative/relance_form.html", {**contexte, "form": form})


def _marquer_envoyee(request, relance, mode):
    """Passe le brouillon à « envoyée » (jour et mode conservés) et le journalise ; renvoie False s'il l'était déjà."""
    with transaction.atomic():
        verrouillee = RelanceLoyer.objects.select_for_update().get(pk=relance.pk)
        if verrouillee.statut == RelanceLoyer.STATUT_ENVOYEE:
            return False
        if verrouillee.proposee_automatiquement and verrouillee.validee_le is None:
            raise RelanceNonValideeError(MESSAGE_VALIDATION_REQUISE)
        verrouillee.statut, verrouillee.mode_envoi, verrouillee.date_envoi = RelanceLoyer.STATUT_ENVOYEE, mode, timezone.localdate()
        verrouillee.save(update_fields=["statut", "mode_envoi", "date_envoi"])
    record(Action.RELANCE_LOYER, request=request, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
           details={"operation": "envoyee", "niveau": relance.niveau, "mode": mode})
    return True


def _refus_de_peremption(request, relance):
    """Motif de refus (brouillon périmé, invalidé au passage) ou, si le formulaire affiche un solde, solde relu différent ; None sinon."""
    motif = relance_assistee.controler_et_invalider(relance.pk, timezone.localdate())
    if motif is not None:
        return f"Brouillon périmé, il ne peut plus être validé ni envoyé : {motif}"
    affiche = request.POST.get("reste_affiche", "").strip()
    if affiche:
        try:
            valeur = Decimal(affiche.replace(",", "."))
        except InvalidOperation:
            return "Le solde affiché est illisible : relisez la page avant de confirmer."
        reste = EcheanceLoyer.objects.get(pk=relance.echeance_id).reste_a_payer
        if valeur != reste:
            return f"Le solde a changé depuis votre lecture : il reste {reste} €. Relisez avant de confirmer."
    return None


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def valider_relance(request, pk):
    """Une PERSONNE relit une proposition automatique et la valide (qui, quand) : seule cette validation permet de l'envoyer."""
    relance = get_object_or_404(_relances_de_l_agence(request), pk=pk)
    if relance.statut != RelanceLoyer.STATUT_ENVOYEE:
        refus = _refus_de_peremption(request, relance)
        if refus:
            messages.error(request, refus)
            return redirect("liste_relances")
    with transaction.atomic():
        verrouillee = RelanceLoyer.objects.select_for_update().get(pk=relance.pk)
        if verrouillee.statut == RelanceLoyer.STATUT_ENVOYEE:
            messages.error(request, "Cette relance est déjà envoyée : elle ne se valide plus.")
            return redirect("liste_relances")
        if not verrouillee.proposee_automatiquement:
            messages.info(request, "Cette relance n'a pas été proposée automatiquement : elle n'a pas besoin de validation.")
            return redirect("liste_relances")
        if verrouillee.validee_le is not None:
            messages.info(request, "Cette relance est déjà validée.")
            return redirect("liste_relances")
        verrouillee.validee_le, verrouillee.validee_par = timezone.now(), request.user
        verrouillee.save(update_fields=["validee_le", "validee_par"])
    record(Action.RELANCE_LOYER, request=request, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
           details={"operation": "validee", "niveau": relance.niveau})
    messages.success(request, "Proposition validée : elle peut maintenant être marquée envoyée ou envoyée.")
    return redirect("liste_relances")


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def marquer_relance_envoyee(request, pk):
    relance = get_object_or_404(_relances_de_l_agence(request), pk=pk)
    try:   # le marquage manuel consigne un FAIT (la personne l'a envoyée elle-même) : il reste possible, même périmé (comportement validé)
        envoyee = _marquer_envoyee(request, relance, "manuel")
    except RelanceNonValideeError as erreur:
        messages.error(request, str(erreur))
        return redirect("liste_relances")
    if envoyee:
        messages.success(request, "Relance marquée comme envoyée.")
    else:
        messages.error(request, "Cette relance est déjà envoyée.")
    return redirect("liste_relances")


@login_required(login_url=LOGIN)
@require_http_methods(["POST"])
def envoyer_relance_email(request, pk):
    """Envoi réel par e-mail : désactivé par défaut (réglage d'environnement), un seul envoi par relance.

    La ligne est verrouillée PENDANT l'envoi : deux clics ou deux onglets ne peuvent pas envoyer deux fois, et le statut
    comme le retard du loyer sont relus sous verrou (une relance déjà envoyée ou un loyer soldé depuis ne part pas).
    """
    relance = get_object_or_404(_relances_de_l_agence(request), pk=pk)
    if not settings.RENT_REMINDER_EMAIL_ENABLED:
        messages.error(request, "L'envoi par e-mail est désactivé sur cette plateforme : téléchargez le PDF ou marquez la relance comme envoyée.")
        return redirect("liste_relances")
    refus = None
    parti = False  # le message est-il déjà parti ? (si la base échoue ensuite, il ne faut pas laisser croire qu'il n'a pas été envoyé)
    try:
        with transaction.atomic():
            verrouillee = RelanceLoyer.objects.select_for_update(of=("self",)).get(pk=relance.pk)
            echeance = EcheanceLoyer.objects.get(pk=verrouillee.echeance_id)
            if verrouillee.statut == RelanceLoyer.STATUT_ENVOYEE:
                refus = "Cette relance est déjà envoyée."
            elif verrouillee.proposee_automatiquement and verrouillee.validee_le is None:
                refus = MESSAGE_VALIDATION_REQUISE     # jamais d'envoi d'une proposition automatique que personne n'a validée
            elif (motif := relance_assistee.motif_de_peremption(verrouillee, echeance, timezone.localdate())) is not None:
                refus = f"Brouillon périmé, il ne part pas : {motif} Un gérant peut supprimer ce brouillon."
            else:
                envoyer_par_email(verrouillee)
                parti = True
                verrouillee.statut, verrouillee.mode_envoi = RelanceLoyer.STATUT_ENVOYEE, "email"
                verrouillee.date_envoi = timezone.localdate()
                verrouillee.save(update_fields=["statut", "mode_envoi", "date_envoi"])
    except RelanceEnvoiError as erreur:
        record(Action.RELANCE_LOYER, request=request, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
               resultat=Resultat.ECHEC, details={"operation": "envoyee", "niveau": relance.niveau, "mode": "email"})
        messages.error(request, str(erreur))
        return redirect("liste_relances")
    except DatabaseError:
        logger.exception("relance %s : écriture impossible après l'envoi (message parti : %s)", relance.pk, parti)
        record(Action.RELANCE_LOYER, request=request, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
               resultat=Resultat.ECHEC, details={"operation": "envoyee", "niveau": relance.niveau, "mode": "email"})
        messages.error(request, "Le message est parti mais son statut n'a pas pu être enregistré : marquez-la comme envoyée à la main pour ne pas la renvoyer."
                       if parti else "La relance n'a pas pu être envoyée (erreur d'enregistrement) : réessayez plus tard.")
        return redirect("liste_relances")
    if refus:
        relance_assistee.controler_et_invalider(relance.pk, timezone.localdate())   # conserve l'invalidation d'un brouillon périmé
        messages.error(request, refus)
        return redirect("liste_relances")
    record(Action.RELANCE_LOYER, request=request, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
           details={"operation": "envoyee", "niveau": relance.niveau, "mode": "email"})
    messages.success(request, "Relance envoyée par e-mail.")
    return redirect("liste_relances")


@login_required(login_url=LOGIN)
@require_GET
def telecharger_relance(request, pk):
    relance = get_object_or_404(_relances_de_l_agence(request), pk=pk)
    contenu = contenu_pdf_relance(relance)
    reponse = HttpResponse(pdf_quittance(contenu), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{contenu.nom_fichier}"'
    add_never_cache_headers(reponse)  # contient le nom et l'adresse d'un locataire
    record(Action.TELECHARGEMENT_DOCUMENT, request=request, objet_type="md_locative.relanceloyer", objet_id=relance.pk,
           details={"type": "relance"})
    return reponse


class SupprimerRelance(ConfirmDeleteMixin, LoginRequiredMixin, View):
    """Supprime un BROUILLON (réservé au gérant) ; une relance envoyée fait partie de l'historique."""
    libelle = "cette relance"
    retour = "liste_relances"
    libelle_retour = "Relances"
    nav_actif = "baux"

    def get_model(self, request, pk):
        try:
            return _relances_de_l_agence(request).get(pk=pk)
        except RelanceLoyer.DoesNotExist:
            raise Http404 from None

    def extra_details(self, objet):
        return [("Objet", objet.objet)]

    def post(self, request, pk, *args, **kwargs):
        relance = self.get_model(request, pk)
        if relance.statut == RelanceLoyer.STATUT_ENVOYEE:
            messages.error(request, "Cette relance est envoyée : elle fait partie de l'historique et ne peut pas être supprimée.")
            return redirect("liste_relances")
        niveau, identifiant = relance.niveau, relance.pk
        relance.delete()
        record(Action.RELANCE_LOYER, request=request, objet_type="md_locative.relanceloyer", objet_id=identifiant,
               details={"operation": "supprimee", "niveau": niveau})
        messages.success(request, "Brouillon supprimé.")
        return redirect("liste_relances")
