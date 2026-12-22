"""INV-19 : un écran, un PDF, un XLSX et un CSV alimentés par la MÊME requête métier. Parité des périmètres, montants et totaux au centime.

Jeu de données : un mois, deux baux, règlements et une annulation, montants à centimes ; filtres actifs (bail, nature). Une seconde agence a des mouvements
que personne d'autre ne doit voir. EUR et CHF ne sont jamais additionnés : test au niveau des écrivains avec des lignes qui portent une devise.
"""
import csv
import io
import re
from decimal import Decimal
from functools import partial
from types import SimpleNamespace
from unittest import mock

from django.urls import reverse
from openpyxl import load_workbook

from md_locative.export_releve import csv_du_releve, xlsx_du_releve
from md_locative.export_releve_pdf import pdf_du_releve
from md_locative.models import EcheanceLoyer, MouvementLoyer
from md_locative.releve_devises import totaux_par_devise
from md_locative.reglements import ReglementRefuseError, Releve, annuler_reglement, enregistrer_reglement, releve
from tests.support_graphe import BaseGraphe, jour

D = Decimal
MOIS = {"debut": "2026-06-01", "fin": "2026-06-30"}


def montants_du_csv(contenu):
    lignes = list(csv.reader(io.StringIO(contenu.decode("utf-8-sig")), delimiter=";"))
    en_tete, corps = lignes[0], lignes[1:]
    i_devise, i_montant = en_tete.index("Devise"), en_tete.index(next(c for c in en_tete if c.startswith("Montant")))
    mouvements = sorted((l[1], l[0], l[i_devise], D(l[i_montant])) for l in corps if l and l[0][:2] == "20")
    totaux = {(l[0], l[i_devise]): D(l[i_montant]) for l in corps if l and l[0].startswith(("Total", "Net"))}
    return mouvements, totaux


def montants_du_xlsx(contenu):
    feuille = load_workbook(io.BytesIO(contenu)).active
    lignes = list(feuille.iter_rows(values_only=True))
    en_tete, corps = lignes[0], lignes[1:]
    i_devise, i_montant = en_tete.index("Devise"), len(en_tete) - 1
    mouvements = sorted((l[1], l[0].date().isoformat(), l[i_devise], D(str(l[i_montant]))) for l in corps if hasattr(l[0], "date"))
    totaux = {(l[0], l[i_devise]): D(str(l[i_montant])) for l in corps if isinstance(l[0], str) and l[0].startswith(("Total", "Net"))}
    return mouvements, totaux


def texte_du_pdf(contenu):
    """Le texte dessiné du PDF non compressé : chaînes de `(…) Tj`, échappements PDF défaits (parenthèses, octal)."""
    def defaire(m):
        return chr(int(m.group(1), 8)) if m.group(1).isdigit() and len(m.group(1)) == 3 else m.group(1)
    return "\n".join(re.sub(r"\\([0-7]{3}|.)", defaire, c.decode("latin-1")) for c in re.findall(rb"\((.*)\) Tj", contenu))


def montants_du_pdf(contenu):
    texte = texte_du_pdf(contenu)
    mouvements = sorted((m.group(2), m.group(1), m.group(3), D(m.group(4))) for m in
                        re.finditer(r"(\d{4}-\d\d-\d\d) \| (.*?) \| éch\. \d+ \| .*? \| ([A-Z]{3}) (-?\d+\.\d\d)", texte))
    totaux = {(m.group(1), m.group(2)): D(m.group(3)) for m in re.finditer(r"^((?:Total|Net)[^:\n]*?) : ([A-Z]{3}) (-?\d+\.\d\d)$", texte, re.M)}
    return mouvements, totaux


class BaseParite(BaseGraphe):
    def setUp(self):
        super().setUp()
        self.bail_a = self.bail(designation="BAIL-A")
        self.bail_b = self.bail(designation="BAIL-B", adresse="3 allée des Roses")
        a = EcheanceLoyer.objects.create(user=self.moi, bail=self.bail_a, numero=1, date_echeance=jour(6, 1), montant=D("1000.00"))
        b = EcheanceLoyer.objects.create(user=self.moi, bail=self.bail_b, numero=1, date_echeance=jour(6, 1), montant=D("500.00"))
        regle = lambda e, m, j, c, u=self.moi: enregistrer_reglement(e.pk, D(m), jour(6, j), c, u, aujourd_hui=jour(12, 1))
        self.r1, self.r2, self.r3 = regle(a, "333.33", 3, "k1"), regle(a, "0.10", 9, "k2"), regle(b, "250.05", 12, "k3")
        annuler_reglement(self.r2.mouvement.pk, "erreur", self.moi)
        regle(a, "0.20", 20, "k4")
        # hors période (juillet) : ne doit apparaître nulle part
        enregistrer_reglement(a.pk, D("10.00"), jour(7, 2), "k5", self.moi, aujourd_hui=jour(12, 1))
        # autre agence : invisible
        bail_e = self.bail(owner=self.etranger, designation="BAIL-ETR", adresse="9 rue Étrangère")
        e = EcheanceLoyer.objects.create(user=self.etranger, bail=bail_e, numero=1, date_echeance=jour(6, 1), montant=D("999.99"))
        enregistrer_reglement(e.pk, D("999.99"), jour(6, 4), "ke", self.etranger, aujourd_hui=jour(12, 1))
        patch = mock.patch("md_locative.views_finance.pdf_du_releve", partial(pdf_du_releve, comprime=False))
        patch.start()
        self.addCleanup(patch.stop)
        self.client.force_login(self.moi)

    def sorties(self, **filtres):
        parametres = {**MOIS, **filtres}
        ecran = self.client.get(reverse("releve_reglements"), parametres)
        reponses = {nom: self.client.get(reverse(f"releve_reglements_{nom}"), parametres) for nom in ("csv", "xlsx", "pdf")}
        for nom, r in reponses.items():
            self.assertEqual(r.status_code, 200, nom)
        return ecran.content.decode(), {n: r.content for n, r in reponses.items()}


class ParitePerimetreEtTotauxTests(BaseParite):
    def attendu(self, **filtres):
        sens = filtres.get("sens")
        bail = filtres.get("bail")
        return releve(self.moi, jour(6, 1), jour(6, 30), bail_pk=int(bail) if bail else None, sens=sens)

    def verifier(self, **filtres):
        ecran, fichiers = self.sorties(**filtres)
        service = self.attendu(**filtres)
        attendus = sorted((m.echeance.bail.designation, m.date_valeur.isoformat(), "EUR", m.montant) for m in service.lignes)
        lus = {"csv": montants_du_csv(fichiers["csv"]), "xlsx": montants_du_xlsx(fichiers["xlsx"]), "pdf": montants_du_pdf(fichiers["pdf"])}
        total = totaux_par_devise(service)[0]
        for nom, (mouvements, totaux) in lus.items():
            self.assertEqual(mouvements, attendus, f"mêmes lignes dans {nom}")
            valeurs = sorted(totaux.values())
            self.assertEqual(valeurs, sorted([total.encaisse, total.annule, total.net]), f"mêmes totaux dans {nom}")
            self.assertEqual(totaux[("Net", "EUR")], total.net)
        for montant in (total.encaisse, total.annule, total.net):
            self.assertIn(f"{montant:.2f}".replace(".", ","), ecran, "même total à l'écran (affiché dans la langue de l'interface)")
        self.assertEqual(ecran.count("<tr><td>"), len(service.lignes), "même nombre de lignes à l'écran")
        return service, total

    def test_one_month_without_filter(self):
        service, total = self.verifier()
        self.assertEqual((total.encaisse, total.annule, total.net), (D("583.68"), D("0.10"), D("583.58")))
        self.assertEqual(len(service.lignes), 5)

    def test_filtered_on_a_lease(self):
        _, total = self.verifier(bail=str(self.bail_a.pk))
        self.assertEqual(total.net, D("333.53"))

    def test_filtered_on_the_nature_of_the_movement(self):
        _, total = self.verifier(sens="annulation")
        self.assertEqual((total.encaisse, total.annule, total.net), (D("0.00"), D("0.10"), D("-0.10")))

    def test_both_filters_together(self):
        _, total = self.verifier(bail=str(self.bail_b.pk), sens="reglement")
        self.assertEqual(total.net, D("250.05"))

    def test_the_export_links_carry_the_active_filters(self):
        ecran, _ = self.sorties(bail=str(self.bail_a.pk), sens="reglement")
        for nom in ("csv", "xlsx", "pdf"):
            self.assertIn(f"releve.{nom}?", ecran)
        self.assertIn(f"bail={self.bail_a.pk}", ecran)
        self.assertIn("sens=reglement", ecran)

    def test_an_empty_filter_result_gives_zero_totals_everywhere(self):
        ecran, fichiers = self.sorties(debut="2026-02-01", fin="2026-02-28")
        for nom, lire in (("csv", montants_du_csv), ("xlsx", montants_du_xlsx), ("pdf", montants_du_pdf)):
            mouvements, totaux = lire(fichiers[nom])
            self.assertEqual((mouvements, set(totaux.values())), ([], {D("0.00")}))
        self.assertIn("Aucun mouvement", ecran)


class IsolationEtErreursTests(BaseParite):
    def test_another_agency_sees_no_amount_or_export_line(self):
        self.client.force_login(self.etranger)
        ecran, fichiers = self.sorties()
        for contenu in (ecran, *[f.decode("latin-1", "ignore") for f in (fichiers["csv"], fichiers["pdf"])]):
            self.assertNotIn("583.58", contenu.replace(",", "."))
            self.assertNotIn("BAIL-A", contenu)
        self.assertEqual(montants_du_csv(fichiers["csv"])[0][0][0], "BAIL-ETR")
        self.assertNotIn(D("583.58"), montants_du_xlsx(fichiers["xlsx"])[1].values())

    def test_a_lease_of_another_agency_is_refused_in_every_format(self):
        bail_etranger = EcheanceLoyer.objects.get(user=self.etranger).bail_id
        for nom in ("csv", "xlsx", "pdf"):
            r = self.client.get(reverse(f"releve_reglements_{nom}"), {**MOIS, "bail": bail_etranger})
            self.assertEqual(r.status_code, 404, nom)
            self.assertNotIn("Retry-After", r.headers)
            self.assertNotIn(b"999.99", r.content)
        self.assertIn("Bail introuvable", self.client.get(reverse("releve_reglements"), {**MOIS, "bail": bail_etranger}).content.decode())

    def test_invalid_filters_are_visible_errors_in_every_output(self):
        for filtre in ({"sens": "x"}, {"bail": "abc"}):
            self.assertEqual(self.client.get(reverse("releve_reglements_pdf"), {**MOIS, **filtre}).status_code, 400)
            self.assertIn("role=\"alert\"", self.client.get(reverse("releve_reglements"), {**MOIS, **filtre}).content.decode())

    def test_pdf_requires_login_and_reading_right(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("releve_reglements_pdf"), MOIS).status_code, 302)
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(reverse("releve_reglements_pdf"), MOIS).status_code, 200)

    def test_the_service_refuses_an_unknown_nature(self):
        with self.assertRaises(ReglementRefuseError):
            releve(self.moi, jour(6, 1), jour(6, 30), sens="autre")


class DevisesTests(BaseGraphe):
    """Les écrivains séparent les devises : aucune somme EUR + CHF, au centime près dans les trois formats fichier."""

    def ligne(self, sens, montant, devise, jour_=5, bail="BAIL-X"):
        return SimpleNamespace(sens=sens, montant=D(montant), devise=devise, date_valeur=jour(6, jour_), motif="", get_sens_display=lambda: sens.capitalize(),
                               echeance=SimpleNamespace(numero=1, bail=SimpleNamespace(designation=bail)))

    def releve_mixte(self):
        lignes = (self.ligne("reglement", "100.10", "EUR"), self.ligne("reglement", "200.20", "CHF", 6),
                  self.ligne("annulation", "50.05", "CHF", 7), self.ligne("reglement", "0.01", "EUR", 8))
        return Releve(encaisse=D("300.31"), annule=D("50.05"), net=D("250.26"), lignes=lignes)   # totaux « mélangés » : ne doivent apparaître nulle part

    def test_totals_are_one_per_currency_and_never_summed(self):
        par = {t.devise: t for t in totaux_par_devise(self.releve_mixte())}
        self.assertEqual((par["EUR"].net, par["CHF"].encaisse, par["CHF"].annule, par["CHF"].net), (D("100.11"), D("200.20"), D("50.05"), D("150.15")))

    def test_every_file_format_carries_the_same_per_currency_totals(self):
        r = self.releve_mixte()
        attendu = {("Total encaissé (EUR)", "EUR"): D("100.11"), ("Total annulé (EUR)", "EUR"): D("0.00"), ("Net (EUR)", "EUR"): D("100.11"),
                   ("Total encaissé (CHF)", "CHF"): D("200.20"), ("Total annulé (CHF)", "CHF"): D("50.05"), ("Net (CHF)", "CHF"): D("150.15")}
        csv_m, csv_t = montants_du_csv(csv_du_releve(r))
        xlsx_m, xlsx_t = montants_du_xlsx(xlsx_du_releve(r))
        pdf_m, pdf_t = montants_du_pdf(pdf_du_releve(r, comprime=False))
        self.assertEqual(csv_t, attendu)
        self.assertEqual(xlsx_t, attendu)
        self.assertEqual(pdf_t, attendu)
        self.assertEqual(csv_m, xlsx_m)
        self.assertEqual(csv_m, pdf_m)
        for sortie in (csv_du_releve(r).decode("utf-8-sig"),):
            self.assertNotIn("300.31", sortie)
            self.assertNotIn("250.26", sortie)

    def test_the_mixed_header_does_not_claim_euros(self):
        en_tete = csv_du_releve(self.releve_mixte()).decode("utf-8-sig").splitlines()[0]
        self.assertNotIn("(EUR)", en_tete)
        self.assertIn("Devise", en_tete)
