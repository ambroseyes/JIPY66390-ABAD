"""Protection contre les modifications concurrentes : une fiche modifiée par quelqu'un d'autre pendant qu'on l'édite n'est pas écrasée en silence.

Voir `core/concurrence.py` pour le principe (empreinte des champs édités, champ caché `etat_de_la_fiche`)."""
import re
import secrets
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.concurrence import MESSAGE, NOM_DU_CHAMP, empreinte
from core.demo import graine
from core.models import Membre, Role
from md_locative.models import FICHE_CONTRAT_BAIL_locat, FICHE_LOCATAIRE_locat

CHAMP = re.compile(r'name="%s" value="([0-9a-f]+)"' % NOM_DU_CHAMP)


def gerant(nom):
    user = User.objects.create_user(nom, f"{nom}@example.com", "x")
    Membre.objects.filter(user=user).update(role=Role.GERANT)
    return user


def etat_de_la_page(reponse):
    trouve = CHAMP.search(reponse.content.decode())
    return trouve.group(1) if trouve else None


class EmpreinteTests(TestCase):
    def setUp(self):
        self.user = gerant("empreinte")
        self.locataire = FICHE_LOCATAIRE_locat.objects.create(user=self.user, name="Alice", email="a@example.com")

    def test_it_changes_when_an_edited_field_changes_and_not_otherwise(self):
        avant = empreinte(self.locataire, ["name", "email"])
        self.assertEqual(avant, empreinte(FICHE_LOCATAIRE_locat.objects.get(pk=self.locataire.pk), ["name", "email"]))
        FICHE_LOCATAIRE_locat.objects.filter(pk=self.locataire.pk).update(telephone="0600000000")
        recharge = FICHE_LOCATAIRE_locat.objects.get(pk=self.locataire.pk)
        self.assertEqual(avant, empreinte(recharge, ["name", "email"]), "un champ que le formulaire n'édite pas n'est pas un conflit")
        self.assertNotEqual(avant, empreinte(recharge, ["name", "email", "telephone"]))

    def test_unknown_names_are_ignored_and_the_result_is_short_and_stable(self):
        valeur = empreinte(self.locataire, ["name", "n_existe_pas"])
        self.assertEqual(valeur, empreinte(self.locataire, ["n_existe_pas", "name"]))
        self.assertRegex(valeur, r"^[0-9a-f]{20}$")

    def test_a_many_to_many_change_is_detected(self):
        bail = FICHE_CONTRAT_BAIL_locat.objects.create(user=self.user, designation="B1", locataire=self.locataire, date_debut=date(2026, 1, 1))
        avant = empreinte(bail, ["colocataires"])
        bail.colocataires.add(self.locataire)
        self.assertNotEqual(avant, empreinte(bail, ["colocataires"]))


class LeChampDEtatNEstPasUneModificationTests(TestCase):
    def test_the_form_reports_no_change_when_only_the_state_field_differs_or_is_missing(self):
        from md_locative.forms import LocataireForm
        user = gerant("pas-un-changement")
        locataire = FICHE_LOCATAIRE_locat.objects.create(user=user, name="Alice", email="a@example.com")
        donnees = {"name": "Alice", "email": "a@example.com", "telephone": "", "adress": ""}
        for etat in (None, "", "0" * 20):
            with self.subTest(etat=etat):
                envoi = dict(donnees) if etat is None else {**donnees, NOM_DU_CHAMP: etat}
                formulaire = LocataireForm(envoi, instance=locataire, user=user)
                self.assertFalse(formulaire.has_changed())
                self.assertNotIn(NOM_DU_CHAMP, formulaire.changed_data)


class ConflitSurUneFicheTests(TestCase):
    def setUp(self):
        self.user = gerant("conflit")
        self.client.force_login(self.user)
        self.locataire = FICHE_LOCATAIRE_locat.objects.create(user=self.user, name="Alice", email="a@example.com")
        self.url = reverse("modifier_locataire", args=[self.locataire.pk])

    def envoyer(self, etat, **valeurs):
        donnees = {"name": "Alice", "email": "a@example.com", "telephone": "", "adress": "", **valeurs}
        if etat is not None:
            donnees[NOM_DU_CHAMP] = etat
        return self.client.post(self.url, donnees)

    def test_the_edit_page_carries_the_state_and_the_creation_page_does_not(self):
        self.assertIsNotNone(etat_de_la_page(self.client.get(self.url)))
        self.assertIsNone(etat_de_la_page(self.client.get(reverse("add_locataire"))))

    def test_an_untouched_record_is_saved_normally(self):
        etat = etat_de_la_page(self.client.get(self.url))
        reponse = self.envoyer(etat, name="Alice Martin")
        self.assertEqual(reponse.status_code, 302)
        self.locataire.refresh_from_db()
        self.assertEqual(self.locataire.name, "Alice Martin")

    def test_a_record_changed_meanwhile_is_not_overwritten_and_the_input_is_kept(self):
        etat = etat_de_la_page(self.client.get(self.url))
        FICHE_LOCATAIRE_locat.objects.filter(pk=self.locataire.pk).update(name="Modifié par une autre personne")
        reponse = self.envoyer(etat, name="Ma version")
        self.assertEqual(reponse.status_code, 200)
        self.locataire.refresh_from_db()
        self.assertEqual(self.locataire.name, "Modifié par une autre personne")
        html = reponse.content.decode()
        self.assertIn("modifiée par une autre personne", html)
        self.assertIn('value="Ma version"', html)

    def test_saving_again_after_the_warning_replaces_the_current_version_on_purpose(self):
        etat = etat_de_la_page(self.client.get(self.url))
        FICHE_LOCATAIRE_locat.objects.filter(pk=self.locataire.pk).update(name="Autre")
        refus = self.envoyer(etat, name="Ma version")
        nouvel_etat = etat_de_la_page(refus)
        self.assertNotEqual(nouvel_etat, etat, "le champ caché prend l'état actuel")
        self.assertEqual(self.envoyer(nouvel_etat, name="Ma version").status_code, 302)
        self.locataire.refresh_from_db()
        self.assertEqual(self.locataire.name, "Ma version")

    def test_a_change_to_a_field_the_form_does_not_edit_is_not_a_conflict(self):
        FICHE_LOCATAIRE_locat.objects.filter(pk=self.locataire.pk).update(user=self.user)
        etat = etat_de_la_page(self.client.get(self.url))
        self.assertEqual(self.envoyer(etat, name="Alice B").status_code, 302)

    def test_a_missing_state_is_not_checked(self):
        """Documenté : aide contre l'écrasement involontaire, pas un contrôle de sécurité (les droits restent ceux de core.autorisation)."""
        self.assertEqual(self.envoyer(None, name="Sans état").status_code, 302)

    def test_the_message_is_part_of_the_error_summary(self):
        etat = etat_de_la_page(self.client.get(self.url))
        FICHE_LOCATAIRE_locat.objects.filter(pk=self.locataire.pk).update(name="Autre")
        html = self.envoyer(etat).content.decode()
        resume = html[html.index('id="resume-erreurs"'):]
        self.assertIn(MESSAGE[:40], resume[:resume.index("</div>")])


class ConflitSurUnBailTests(TestCase):
    def test_a_colocataire_added_meanwhile_is_a_conflict(self):
        user = gerant("conflit-bail")
        self.client.force_login(user)
        principal = FICHE_LOCATAIRE_locat.objects.create(user=user, name="Principal")
        autre = FICHE_LOCATAIRE_locat.objects.create(user=user, name="Colocataire")
        bail = FICHE_CONTRAT_BAIL_locat.objects.create(user=user, designation="B-1", locataire=principal, date_debut=date(2026, 1, 1),
                                                       loyer_mensuel=Decimal("500"))
        url = reverse("modifier_bail", args=[bail.pk])
        etat = etat_de_la_page(self.client.get(url))
        self.assertIsNotNone(etat)
        bail.colocataires.add(autre)
        reponse = self.client.post(url, {"designation": "B-1", "nature": "habitation", "locataire": principal.pk, "date_debut": "2026-01-01",
                                         "loyer_mensuel": "500", "charges_mensuelles": "0", "depot_garantie": "0", NOM_DU_CHAMP: etat})
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("modifiée par une autre personne", reponse.content.decode())
        self.assertEqual(list(bail.colocataires.all()), [autre], "la modification de l'autre personne est conservée")


class TouteLesPagesDeModificationPortentLEtatTests(TestCase):
    """Sur les données de démonstration : chaque page de modification protégée porte le champ (sinon la protection serait silencieusement absente)."""

    @classmethod
    def setUpTestData(cls):
        graine.semer(ecrire=lambda *_a, **_k: None, choisi=f"Essai-{secrets.token_hex(8)}-Xq9")

    def pages(self):
        from md_conformite.models import EcheanceConformite
        from md_GED.models import FICHE_CLASSEUR, FICHE_DOCUMENT
        from md_locative.models import RelanceLoyer
        from md_reg.models import FICHE_PROJET_MANDAT
        gerant_demo = get_user_model().objects.filter(membre__role=Role.GERANT).order_by("pk").first()
        mandat = FICHE_PROJET_MANDAT.objects.filter(is_mandat=True).first()
        projet = FICHE_PROJET_MANDAT.objects.filter(is_mandat=False).first()
        EcheanceConformite.objects.get_or_create(user=gerant_demo, intitule="Essai", date_echeance=date.today())
        liste = [
            ("locataire", FICHE_LOCATAIRE_locat.objects.first(), "modifier_locataire"),
            ("bail", FICHE_CONTRAT_BAIL_locat.objects.first(), "modifier_bail"),
            ("mandat", mandat, "modifier_mandat_reg"),
            ("projet de mandat", projet, "modifier_proj_mandat_reg"),
            ("échéance de conformité", EcheanceConformite.objects.first(), "modifier_echeance_conformite"),
            ("classeur", FICHE_CLASSEUR.objects.first(), "update_classGD"),
            ("document", FICHE_DOCUMENT.objects.first(), "update_docGD"),
            ("relance", RelanceLoyer.objects.filter(statut="brouillon").first(), "modifier_relance"),
        ]
        return gerant_demo, liste

    def test_every_protected_edit_page_has_the_state_field(self):
        utilisateur, liste = self.pages()
        self.client.force_login(utilisateur)
        absents, verifies = [], 0
        for nom, objet, route in liste:
            if objet is None:
                absents.append(f"{nom} : aucune donnée de démonstration (non vérifié)")
                continue
            reponse = self.client.get(reverse(route, args=[objet.pk]))
            self.assertEqual(reponse.status_code, 200, f"{nom} : {route}")
            self.assertIsNotNone(etat_de_la_page(reponse), f"{nom} : le champ {NOM_DU_CHAMP} manque sur {route}")
            verifies += 1
        self.assertGreaterEqual(verifies, 6, f"trop peu de pages vérifiées : {absents}")
