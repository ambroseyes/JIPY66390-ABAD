"""Phase C, lot C5 : badge d'état (`{% badge_etat %}`) et niveaux d'état centralisés (core/etats.py)."""
import re
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.template import TemplateSyntaxError, engines
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.etats import NIVEAUX, NIVEAU_PAR_DEFAUT, NIVEAU_DES_ETATS, niveau_de
from core.models import Membre, Role
from md_conformite.models import EcheanceConformite
from md_finance.models import FICHE_ECHEANCE, FICHE_PRET_IMMOBILIER
from md_locative.models import EcheanceLoyer, FICHE_CONTRAT_BAIL_locat
from md_reg.models import FICHE_PROJET_MANDAT
from md_travaux.models import FICHE_DOSSIER_TRAVAUX
from tests.factories import make
from tests.ui_migration import RACINE

AUJOURD_HUI = date.today()
HIER, DEMAIN = AUJOURD_HUI - timedelta(days=1), AUJOURD_HUI + timedelta(days=1)


def rendre(source: str, **contexte) -> str:
    return engines["django"].from_string("{% load composants %}" + source).render(contexte)


class NiveauxTests(SimpleTestCase):
    def test_every_level_used_is_a_known_one(self):
        self.assertTrue(set(NIVEAU_DES_ETATS.values()) <= set(NIVEAUX))
        self.assertIn(NIVEAU_PAR_DEFAUT, NIVEAUX)

    def test_an_unknown_label_is_neutral_rather_than_a_guess(self):
        self.assertEqual(niveau_de("Libellé jamais vu"), "neutre")

    def test_a_late_state_is_always_danger_and_a_settled_one_always_success(self):
        for libelle in ("En retard", "Expiré"):
            self.assertEqual(niveau_de(libelle), "danger")
        for libelle in ("Réglé", "Réglée", "Fait", "Terminée"):
            self.assertEqual(niveau_de(libelle), "succes")

    def test_every_state_the_models_can_display_has_a_declared_level(self):
        """Dérive : un nouvel état ajouté à un modèle sans niveau déclaré ferait afficher un badge neutre par oubli."""
        a_couvrir = {
            *(getattr(EcheanceLoyer, n) for n in dir(EcheanceLoyer) if n.startswith("STATUT_")),
            *(getattr(FICHE_CONTRAT_BAIL_locat, n) for n in dir(FICHE_CONTRAT_BAIL_locat) if n.startswith("STATUT_")),
            EcheanceConformite.FAITE, EcheanceConformite.EN_RETARD, EcheanceConformite.A_VENIR,
            *(libelle for _valeur, libelle in FICHE_DOSSIER_TRAVAUX._meta.get_field("statut").choices),
            "Réglée", "En retard", "À venir", "Expiré",          # prêts (md_finance.views) et mandats (gabarit)
        }
        manquants = sorted(libelle for libelle in a_couvrir if libelle not in NIVEAU_DES_ETATS)
        self.assertEqual(manquants, [])


class BadgeTests(SimpleTestCase):
    def test_it_shows_the_label_as_text_with_the_level_of_the_state(self):
        self.assertEqual(rendre('{% badge_etat "En retard" %}'), '<span class="badge badge--danger">En retard</span>')
        self.assertEqual(rendre("{% badge_etat statut %}", statut="Réglé"), '<span class="badge badge--succes">Réglé</span>')

    def test_the_label_is_escaped(self):
        self.assertIn("&lt;b&gt;", rendre("{% badge_etat statut %}", statut="<b>"))

    def test_an_explicit_level_overrides_the_declared_one(self):
        self.assertIn("badge--danger", rendre('{% badge_etat "3 en retard" niveau="danger" %}'))
        self.assertIn("badge--neutre", rendre('{% badge_etat "En retard" niveau="neutre" %}'))

    def test_an_unknown_explicit_level_is_refused(self):
        with self.assertRaises(ValueError):
            rendre('{% badge_etat "X" niveau="fluo" %}')

    def test_an_empty_state_shows_a_dash_not_an_empty_badge(self):
        for vide in ("", None):
            self.assertEqual(rendre("{% badge_etat statut %}", statut=vide), "—")

    def test_an_undeclared_label_is_a_neutral_badge(self):
        self.assertIn("badge--neutre", rendre('{% badge_etat "Autre chose" %}'))


class StyleDesBadgesTests(SimpleTestCase):
    def test_each_level_has_a_style_that_never_relies_on_color_alone(self):
        css = (RACINE / "static" / "css" / "serenity.css").read_text(encoding="utf-8")
        for niveau in NIVEAUX:
            with self.subTest(niveau):
                self.assertRegex(css, r"\.badge--%s \{ color: var\(--couleur-[a-z-]+\); \}" % niveau)
        base = re.search(r"\.badge \{([^}]*)\}", css).group(1)
        self.assertIn("border: 1px solid currentColor", base)          # forme visible en plus de la couleur
        self.assertIn("var(--couleur-surface)", base)                  # fond sur lequel le contraste des jetons est testé


class BoutonDesactiveTests(SimpleTestCase):
    def test_a_disabled_button_or_link_has_a_distinct_non_interactive_style(self):
        css = (RACINE / "static" / "css" / "serenity.css").read_text(encoding="utf-8")
        regle = re.search(r"\.bouton:disabled, \.bouton\[aria-disabled=\"true\"\] \{([^}]*)\}", css)
        self.assertIsNotNone(regle)
        self.assertIn("cursor: not-allowed", regle.group(1))
        self.assertIn("pointer-events: none", regle.group(1))
        self.assertNotIn("opacity", regle.group(1))                   # le contraste du texte ne doit pas dépendre d'une transparence


class BoutonEnFormeDeLienTests(SimpleTestCase):
    def test_a_form_button_styled_as_a_link_looks_like_the_other_actions_of_its_row(self):
        """Marquer comme faite, Rouvrir, Valider la relance… : des boutons POST mêlés à des liens ne doivent pas s'afficher en boutons natifs."""
        css = (RACINE / "static" / "css" / "serenity.css").read_text(encoding="utf-8")
        regle = re.search(r"button\.lien-seul \{([^}]*)\}", css)
        self.assertIsNotNone(regle, "aucune règle pour button.lien-seul")
        for declaration in ("background: none", "border: 0", "font: inherit", "text-decoration: underline", "cursor: pointer"):
            self.assertIn(declaration, regle.group(1))
        self.assertIn("color: var(--couleur-primaire)", regle.group(1))


class PagesAvecBadgesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("badges", "b@badges.fr", "x")
        Membre.objects.filter(user=cls.user).update(role=Role.GERANT)

    def setUp(self):
        self.client.force_login(self.user)

    def badge(self, page, niveau, libelle):
        self.assertContains(page, f'<span class="badge badge--{niveau}">{libelle}</span>', html=False)

    def test_loan_installments_show_settled_and_late_as_badges(self):
        pret = make(FICHE_PRET_IMMOBILIER, self.user)
        make(FICHE_ECHEANCE, self.user, pret_immo=pret, numero_echeance=1, is_regle=True, date_echeance=HIER)
        make(FICHE_ECHEANCE, self.user, pret_immo=pret, numero_echeance=2, is_regle=False, date_echeance=HIER)
        page = self.client.get(reverse("list_echeances", args=[pret.pk]))
        self.badge(page, "succes", "Réglée")
        self.badge(page, "danger", "En retard")

    def test_the_loans_list_shows_the_late_count_as_a_danger_badge(self):
        pret = make(FICHE_PRET_IMMOBILIER, self.user)
        make(FICHE_ECHEANCE, self.user, pret_immo=pret, numero_echeance=1, is_regle=False, date_echeance=HIER)
        self.badge(self.client.get(reverse("list_prets")), "danger", "1 en retard")

    def test_compliance_deadlines_show_late_upcoming_and_done_as_badges(self):
        reglages = dict(regle=None, point_de_depart=None)
        make(EcheanceConformite, self.user, statut="a_faire", date_realisation=None, date_echeance=HIER, **reglages)
        make(EcheanceConformite, self.user, statut="a_faire", date_realisation=None, date_echeance=DEMAIN, **reglages)
        make(EcheanceConformite, self.user, statut="fait", date_realisation=HIER, date_echeance=HIER, **reglages)
        page = self.client.get(reverse("liste_echeances_conformite"))
        self.badge(page, "danger", "En retard")
        self.badge(page, "neutre", "À venir")
        self.badge(page, "succes", "Fait")

    def test_a_compliance_deadline_detail_shows_its_state_as_a_badge(self):
        echeance = make(EcheanceConformite, self.user, statut="a_faire", date_realisation=None, date_echeance=HIER, regle=None, point_de_depart=None)
        self.badge(self.client.get(reverse("detail_echeance_conformite", args=[echeance.pk])), "danger", "En retard")

    def test_mandates_show_expired_and_running_as_badges(self):
        for fin in (HIER, DEMAIN):
            make(FICHE_PROJET_MANDAT, self.user, is_mandat=True, date_deb=HIER - timedelta(days=30), date_fin=fin)
        page = self.client.get(reverse("liste_mandat"))
        self.badge(page, "danger", "Expiré")
        self.badge(page, "info", "En cours")

    def test_works_show_their_status_label_as_a_badge_not_the_raw_code(self):
        dossier = make(FICHE_DOSSIER_TRAVAUX, self.user)
        FICHE_DOSSIER_TRAVAUX.objects.filter(pk=dossier.pk).update(statut="en_attente")
        page = self.client.get(reverse("liste_dossier_travaux"))
        self.badge(page, "attention", "En attente")
        self.assertNotContains(page, ">en_attente<")

    def test_leases_and_rents_show_their_state_as_badges(self):
        bail = make(FICHE_CONTRAT_BAIL_locat, self.user, date_debut=HIER - timedelta(days=60), date_fin=None)
        make(EcheanceLoyer, self.user, bail=bail, numero=1, montant=Decimal("100"), montant_regle=Decimal("100"), date_echeance=HIER)
        make(EcheanceLoyer, self.user, bail=bail, numero=2, montant=Decimal("100"), montant_regle=Decimal("0"), date_echeance=HIER - timedelta(days=30))
        self.badge(self.client.get(reverse("liste_baux")), "info", "En cours")
        loyers = self.client.get(reverse("liste_loyers", args=[bail.pk]))
        self.badge(loyers, "succes", "Réglé")
        self.badge(loyers, "danger", "En retard")

    def test_no_template_shows_a_state_as_bare_text_or_bold_any_more(self):
        motifs = (r"<strong class=\"etat", r"\{% if statut == EN_RETARD %\}<strong>", r"<td>\{\{ ligne\.statut \}\}</td>")
        for fichier in RACINE.rglob("*.html"):
            if any(p in {".venv", "reports", "media", "staticfiles", "composants"} for p in fichier.relative_to(RACINE).parts):
                continue
            texte = fichier.read_text(encoding="utf-8")
            for motif in motifs:
                with self.subTest(f"{fichier.name} : {motif}"):
                    self.assertIsNone(re.search(motif, texte))
