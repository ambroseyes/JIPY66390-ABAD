"""Formulaire de la simulation de portefeuille (INV-18), soumis en GET : rien n'est enregistré. Les hypothèses saisies deviennent un `Hypotheses`."""
from datetime import date
from decimal import Decimal

from django import forms

from core.lecture_valeurs import lire_montant_positif_ou_nul, lire_taux
from md_finance.simulation_portefeuille import (Achat, Cession, Financement, Hypotheses, Travaux, Vacance, simuler_portefeuille)
from md_reg.forms import appliquer_les_styles

MESSAGE_MONTANT = "Saisissez un montant en euros, au plus deux décimales, par exemple 1250 ou 1 250,50."
MESSAGE_ENTIER = "Saisissez un nombre entier de mois."
MESSAGE_TAUX = "Saisissez un pourcentage de 0 à 100, par exemple 2,5."
MESSAGE_BLOC_INCOMPLET = "Renseignez tous les champs obligatoires du scénario « {nom} », ou videz-les tous."
TEXTE = forms.TextInput(attrs={"inputmode": "decimal", "autocomplete": "off"})
NUMERIQUE = forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"})

# préfixe : (nom, type de champ pour chaque suffixe -> (libellé, genre, obligatoire))
BLOCS = {
    "ach": ("Achat", (("mois", "Mois de l'achat (1 = premier mois)", "mois", True), ("prix", "Prix d'achat (€)", "montant", True),
                      ("frais", "Frais d'acquisition (% du prix)", "taux", True), ("apport", "Apport (€)", "montant", True),
                      ("loyer", "Loyer mensuel attendu (€)", "montant", True), ("charges", "Charges mensuelles (€)", "montant", True),
                      ("taux", "Taux du financement (%)", "taux", True), ("duree", "Durée du financement (mois)", "mois", True))),
    "ces": ("Cession", (("mois", "Mois de la vente", "mois", True), ("prix", "Prix de vente (€)", "montant", True),
                        ("frais", "Frais de vente (% du prix)", "taux", True), ("crd", "Capital restant dû à rembourser (€)", "montant", True),
                        ("loyer", "Loyer mensuel perdu (€)", "montant", True), ("charges", "Charges mensuelles évitées (€)", "montant", False),
                        ("mensualite", "Mensualité supprimée (€)", "montant", False))),
    "fin": ("Financement", (("mois", "Mois du financement", "mois", True), ("montant", "Montant emprunté (€)", "montant", True),
                            ("taux", "Taux (%)", "taux", True), ("duree", "Durée (mois)", "mois", True))),
    "tra": ("Travaux", (("mois", "Mois des travaux", "mois", True), ("cout", "Coût (€)", "montant", True),
                        ("indispo", "Mois d'indisponibilité du bien", "mois", True), ("loyer", "Loyer mensuel perdu (€)", "montant", True))),
    "vac": ("Vacance", (("mois", "Premier mois de vacance", "mois", True), ("nb", "Nombre de mois vacants", "mois", True),
                        ("loyer", "Loyer mensuel perdu (€)", "montant", True))),
}


class SimulationPortefeuilleForm(forms.Form):
    depart = forms.DateField(label="Date de départ", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                             error_messages={"invalid": "Saisissez une date valide."})
    horizon = forms.IntegerField(label="Horizon (mois, 1 à 120)", min_value=1, max_value=120, widget=NUMERIQUE,
                                 error_messages={"invalid": MESSAGE_ENTIER})
    loyers = forms.CharField(label="Loyers mensuels du portefeuille (€)", widget=TEXTE)
    charges = forms.CharField(label="Charges mensuelles (€)", widget=TEXTE)
    mensualites = forms.CharField(label="Mensualités de prêts existants (€)", widget=TEXTE)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.resultat = None
        for prefixe, (_nom, champs) in BLOCS.items():
            for suffixe, libelle, genre, _ in champs:
                self.fields[f"{prefixe}_{suffixe}"] = forms.CharField(label=libelle, required=False, widget=NUMERIQUE if genre == "mois" else TEXTE)
        appliquer_les_styles(self)

    def _lire(self, nom, genre):
        brut = self.cleaned_data.get(nom, "")
        try:
            if genre == "montant":
                valeur = lire_montant_positif_ou_nul(brut)
            elif genre == "taux":
                valeur = lire_taux(brut)
            else:
                valeur = int(str(brut).strip()) if str(brut).strip() else None
        except ValueError:
            self.add_error(nom, {"montant": MESSAGE_MONTANT, "taux": MESSAGE_TAUX}.get(genre, MESSAGE_ENTIER))
            return None
        return valeur

    def _lire_bloc(self, prefixe):
        nom, champs = BLOCS[prefixe]
        valeurs = {suffixe: self._lire(f"{prefixe}_{suffixe}", genre) for suffixe, _l, genre, _o in champs}
        if all(v is None for v in valeurs.values()):
            return None
        if any(valeurs[s] is None for s, _l, _g, obligatoire in champs if obligatoire):
            if not any(self.has_error(f"{prefixe}_{s}") for s, *_ in champs):
                self.add_error(f"{prefixe}_{champs[0][0]}", MESSAGE_BLOC_INCOMPLET.format(nom=nom))
            return None
        return {s: (v if v is not None else Decimal("0.00")) for s, v in valeurs.items()}

    def _scenarios(self):
        blocs = {prefixe: self._lire_bloc(prefixe) for prefixe in BLOCS}
        v = blocs
        suite = []
        if v["ach"]:
            a = v["ach"]
            suite.append(Achat("Achat", a["mois"], a["prix"], a["frais"], a["apport"], a["loyer"], a["charges"], a["taux"], a["duree"]))
        if v["ces"]:
            c = v["ces"]
            suite.append(Cession("Cession", c["mois"], c["prix"], c["frais"], c["crd"], c["loyer"], c["charges"], c["mensualite"]))
        if v["fin"]:
            f = v["fin"]
            suite.append(Financement("Financement", f["mois"], f["montant"], f["taux"], f["duree"]))
        if v["tra"]:
            t = v["tra"]
            suite.append(Travaux("Travaux", t["mois"], t["cout"], t["indispo"], t["loyer"]))
        if v["vac"]:
            w = v["vac"]
            suite.append(Vacance("Vacance", w["mois"], w["nb"], w["loyer"]))
        return tuple(suite)

    def clean(self):
        donnees = super().clean()
        base = {nom: self._lire(nom, "montant") for nom in ("loyers", "charges", "mensualites") if nom in donnees}
        for nom, valeur in base.items():
            if valeur is None and not self.has_error(nom):
                self.add_error(nom, MESSAGE_MONTANT)
        scenarios = self._scenarios()
        if not self.errors:
            try:
                self.resultat = simuler_portefeuille(Hypotheses(donnees["depart"] if isinstance(donnees["depart"], date) else None,
                                                                donnees["horizon"], base["loyers"], base["charges"], base["mensualites"], scenarios))
            except ValueError as erreur:    # le message ne reprend aucune valeur saisie
                raise forms.ValidationError(str(erreur)) from None
        return donnees
