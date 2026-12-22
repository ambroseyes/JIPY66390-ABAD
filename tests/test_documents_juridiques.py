"""Documents juridiques versionnés (CGU…) : un brouillon ne se présente jamais comme définitif, une version publiée ne change plus,
un texte qui porte encore une marque de brouillon ne se publie pas, et la page publique n'affiche que ce qui est en vigueur."""
import hashlib
import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path

from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import DocumentJuridique, DocumentJuridiqueError
from core.texte_juridique import vers_blocs

TEXTE = "## Section\n\nUn paragraphe avec du **gras**.\n\n### Article 1 — Objet\n\nPremier.\n\n- un\n- deux\n"
FICHIER_REEL = Path(__file__).resolve().parent.parent / "core" / "documents_juridiques" / "cgu-1.0.fr.md"


def cgu(version="1.0", contenu=TEXTE, **champs):
    return DocumentJuridique.objects.create(type="cgu", version=version, langue="fr", titre="Conditions générales d'utilisation", contenu=contenu, **champs)


class ModeleTests(TestCase):
    def test_a_new_document_is_a_draft_with_the_fingerprint_of_its_content(self):
        document = cgu()
        self.assertEqual(document.statut, "brouillon")
        self.assertEqual(document.empreinte, hashlib.sha256(TEXTE.encode("utf-8")).hexdigest())
        self.assertIsNone(document.publie_le)

    def test_a_draft_can_still_be_edited_and_its_fingerprint_follows(self):
        document = cgu()
        document.contenu = "Autre texte."
        document.save()
        document.refresh_from_db()
        self.assertEqual(document.empreinte, hashlib.sha256(b"Autre texte.").hexdigest())

    def test_a_type_version_and_language_exist_once(self):
        cgu()
        with self.assertRaises(IntegrityError), transaction.atomic():
            cgu()

    def test_publishing_stamps_the_dates_and_freezes_the_document(self):
        document = cgu(contenu="Texte définitif.")
        document.publier()
        document.refresh_from_db()
        self.assertEqual(document.statut, "publie")
        self.assertIsNotNone(document.publie_le)
        self.assertIsNotNone(document.en_vigueur_le)

    def test_publishing_can_set_a_future_effective_date(self):
        document = cgu(contenu="Texte définitif.")
        plus_tard = timezone.now() + timedelta(days=30)
        document.publier(en_vigueur_le=plus_tard)
        self.assertEqual(document.en_vigueur_le, plus_tard)

    def test_a_text_that_still_carries_a_draft_mark_cannot_be_published(self):
        for marque in ("Version : 1.0 — Projet soumis à validation", "Lorem ipsum dolor sit amet", "À COMPLÉTER : raison sociale"):
            with self.subTest(marque):
                document = cgu(version=f"v{abs(hash(marque)) % 10000}", contenu=f"Texte.\n\n{marque}\n")
                with self.assertRaises(DocumentJuridiqueError):
                    document.publier()
                document.refresh_from_db()
                self.assertEqual(document.statut, "brouillon")

    def test_a_published_document_is_immutable(self):
        document = cgu(contenu="Texte définitif.")
        document.publier()
        for champ, valeur in (("contenu", "Modifié."), ("titre", "Autre titre"), ("version", "9.9"), ("type", "cgv")):
            with self.subTest(champ):
                modifie = DocumentJuridique.objects.get(pk=document.pk)
                setattr(modifie, champ, valeur)
                with self.assertRaises(DocumentJuridiqueError):
                    modifie.save()
        with self.assertRaises(DocumentJuridiqueError):
            DocumentJuridique.objects.filter(pk=document.pk).update(contenu="Contournement")
        with self.assertRaises(DocumentJuridiqueError):
            DocumentJuridique.objects.filter(pk=document.pk).delete()
        with self.assertRaises(DocumentJuridiqueError):
            document.delete()
        self.assertEqual(DocumentJuridique.objects.get(pk=document.pk).contenu, "Texte définitif.")

    def test_a_published_document_cannot_be_published_again(self):
        document = cgu(contenu="Texte définitif.")
        document.publier()
        with self.assertRaises(DocumentJuridiqueError):
            document.publier()

    def test_a_draft_can_be_deleted(self):
        document = cgu()
        document.delete()
        self.assertFalse(DocumentJuridique.objects.exists())

    def test_the_database_itself_refuses_a_published_row_without_dates(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            DocumentJuridique.objects.bulk_create([DocumentJuridique(type="cgu", version="1.0", langue="fr", titre="T", contenu="x", statut="publie")])

    def test_the_document_in_force_is_the_latest_published_one_already_effective(self):
        ancien = cgu(version="1.0", contenu="Ancien.")
        ancien.publier(en_vigueur_le=timezone.now() - timedelta(days=60))
        recent = cgu(version="2.0", contenu="Récent.")
        recent.publier(en_vigueur_le=timezone.now() - timedelta(days=1))
        futur = cgu(version="3.0", contenu="Futur.")
        futur.publier(en_vigueur_le=timezone.now() + timedelta(days=30))
        cgu(version="4.0", contenu="Brouillon.")
        self.assertEqual(DocumentJuridique.en_vigueur("cgu", "fr").version, "2.0")
        self.assertIsNone(DocumentJuridique.en_vigueur("cgv", "fr"))
        self.assertIsNone(DocumentJuridique.en_vigueur("cgu", "en"))


class RendeurTests(SimpleTestCase):
    def test_headings_paragraphs_bold_and_lists_become_blocks(self):
        blocs = vers_blocs(TEXTE)
        self.assertEqual([b[0] for b in blocs], ["titre2", "paragraphe", "titre3", "paragraphe", "liste"])
        self.assertEqual(blocs[1][1], (("Un paragraphe avec du ", False), ("gras", True), (".", False)))
        self.assertEqual(len(blocs[4][1]), 2)

    def test_markup_stays_plain_text(self):
        blocs = vers_blocs("<script>alert(1)</script> et <b>x</b>\n")
        self.assertEqual(blocs[0][1][0][0], "<script>alert(1)</script> et <b>x</b>")

    def test_an_empty_text_gives_no_block(self):
        self.assertEqual(vers_blocs("\n\n  \n"), [])

    def test_an_unclosed_bold_mark_is_kept_as_text(self):
        self.assertEqual(vers_blocs("Un **gras jamais fermé")[0][1], (("Un **gras jamais fermé", False),))


class CommandeTests(TestCase):
    def charger(self, dossier=None):
        sortie = StringIO()
        call_command("charger_documents_juridiques", *(["--dossier", str(dossier)] if dossier else []), stdout=sortie)
        return sortie.getvalue()

    def dossier(self, contenu="# MON TITRE\n## Sous-titre\n\nTexte.\n", nom="cgu-1.0.fr.md"):
        dossier = Path(tempfile.mkdtemp())
        (dossier / nom).write_text(contenu, encoding="utf-8")
        return dossier

    def test_the_dossier_cgu_loads_as_a_draft_with_its_articles(self):
        self.charger()
        document = DocumentJuridique.objects.get(type="cgu", version="1.0", langue="fr")
        self.assertEqual(document.statut, "brouillon")
        self.assertEqual(document.titre, "Conditions générales d'utilisation (CGU)")
        self.assertGreaterEqual(document.contenu.count("## Article"), 15)
        self.assertFalse(document.contenu.lstrip().startswith("# "))             # le titre n'est pas répété dans le contenu
        self.assertEqual(document.marques_de_brouillon(), [])                    # CGU V1.0 validée le 21/12/2026 : plus de marque de projet
        document.publier()                                                      # donc publiable (la commande, elle, ne publie jamais)
        self.assertEqual(document.statut, "publie")

    def test_loading_twice_changes_nothing(self):
        self.charger()
        self.charger()
        self.assertEqual(DocumentJuridique.objects.count(), 6)

    def test_a_changed_file_updates_the_draft(self):
        dossier = self.dossier()
        self.charger(dossier)
        (dossier / "cgu-1.0.fr.md").write_text("# MON TITRE\n\nTexte corrigé.\n", encoding="utf-8")
        self.charger(dossier)
        document = DocumentJuridique.objects.get(type="cgu")
        self.assertIn("Texte corrigé.", document.contenu)
        self.assertEqual(DocumentJuridique.objects.count(), 1)

    def test_a_changed_file_never_overwrites_a_published_version(self):
        dossier = self.dossier(contenu="# MON TITRE\n\nTexte définitif.\n")
        self.charger(dossier)
        DocumentJuridique.objects.get(type="cgu").publier()
        (dossier / "cgu-1.0.fr.md").write_text("# MON TITRE\n\nAutre texte.\n", encoding="utf-8")
        with self.assertRaises(CommandError):
            self.charger(dossier)
        self.assertIn("Texte définitif.", DocumentJuridique.objects.get(type="cgu").contenu)

    def test_a_file_with_an_unknown_type_or_a_bad_name_is_refused(self):
        for nom in ("inconnu-1.0.fr.md", "cgu.md", "cgu-1.0.md"):
            with self.subTest(nom), self.assertRaises(CommandError):
                self.charger(self.dossier(nom=nom))

    def test_an_empty_file_or_without_title_is_refused(self):
        for contenu in ("", "Pas de titre.\n", "# \n\nTexte\n"):
            with self.subTest(contenu), self.assertRaises(CommandError):
                self.charger(self.dossier(contenu=contenu))

    def test_the_repository_file_is_the_one_loaded_by_default(self):
        self.assertTrue(FICHIER_REEL.exists())


class PagePubliqueTests(TestCase):
    def page(self):
        return self.client.get(reverse("conditions_generales"))

    def test_without_any_document_the_page_says_so_and_is_not_an_error(self):
        page = self.page()
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "pas encore publié")

    @override_settings(DEMO_MODE=True)
    def test_a_draft_is_shown_with_a_banner_saying_it_is_not_final(self):
        cgu(contenu="## Section\n\nTexte du brouillon.\n")
        page = self.page()
        self.assertContains(page, "Texte du brouillon.")
        self.assertContains(page, 'role="note"')
        self.assertContains(page, "pas de valeur contractuelle")
        self.assertContains(page, "Projet soumis à validation")

    def test_a_published_version_shows_its_version_date_and_fingerprint_without_the_draft_banner(self):
        document = cgu(contenu="## Section\n\nTexte en vigueur.\n")
        document.publier()
        page = self.page()
        self.assertContains(page, "Texte en vigueur.")
        self.assertContains(page, "Version 1.0")
        self.assertContains(page, document.empreinte[:12])
        self.assertNotContains(page, "pas de valeur contractuelle")

    @override_settings(DEMO_MODE=True)
    def test_the_published_version_wins_over_a_newer_draft(self):
        cgu(version="1.0", contenu="Texte publié.").publier()
        cgu(version="2.0", contenu="Texte du brouillon suivant.")
        page = self.page()
        self.assertContains(page, "Texte publié.")
        self.assertNotContains(page, "Texte du brouillon suivant.")

    def test_a_published_version_not_yet_effective_is_not_shown_as_in_force(self):
        cgu(contenu="Texte futur.").publier(en_vigueur_le=timezone.now() + timedelta(days=10))
        page = self.page()
        self.assertNotContains(page, "Texte futur.")                       # pas encore en vigueur : pas montré comme tel
        self.assertContains(page, "pas encore publié")

    def test_the_content_is_escaped(self):
        cgu(contenu="<script>alert(1)</script>\n")
        self.assertNotContains(self.page(), "<script>alert(1)</script>")

    def test_the_page_is_reachable_without_signing_in(self):
        self.client.logout()
        self.assertEqual(self.page().status_code, 200)

    def test_the_page_has_one_main_heading_and_the_skip_link_target(self):
        cgu()
        corps = self.page().content.decode()
        self.assertEqual(corps.count("<h1"), 1)
        self.assertIn('id="contenu"', corps)


class FauxTexteTests(TestCase):
    def test_no_template_carries_placeholder_text(self):
        racine = Path(__file__).resolve().parent.parent
        fautifs = []
        for gabarit in racine.rglob("*.html"):
            if {".venv", "staticfiles", "node_modules", "docs"} & set(gabarit.relative_to(racine).parts):
                continue
            if "lorem ipsum" in gabarit.read_text(errors="ignore").lower():
                fautifs.append(str(gabarit.relative_to(racine)))
        self.assertEqual(fautifs, [], "faux texte à remplacer")

    def test_the_registration_dialog_links_to_the_public_conditions_page(self):
        from tests.juridique import cgu_publiee
        cgu_publiee()                                       # sans CGU publiée, la page de choix est fermée (voir test_acceptation_juridique)
        page = self.client.get(reverse("accounts_register_index")).content.decode()
        self.assertIn(f'href="{reverse("conditions_generales")}" target="_blank" rel="noopener"', page)


class AdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import User
        cls.admin = User.objects.create_superuser("admin-juridique", "a@juridique.fr", "x")

    def setUp(self):
        self.client.force_login(self.admin)

    def publier(self, *documents):
        return self.client.post(reverse("admin:core_documentjuridique_changelist"),
                                {"action": "publier_les_documents", "_selected_action": [d.pk for d in documents]}, follow=True)

    def test_the_list_shows_documents_with_their_status(self):
        cgu()
        page = self.client.get(reverse("admin:core_documentjuridique_changelist"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Brouillon")

    def test_the_publish_action_publishes_a_clean_draft(self):
        document = cgu(contenu="Texte définitif.")
        self.publier(document)
        document.refresh_from_db()
        self.assertEqual(document.statut, "publie")

    def test_the_publish_action_refuses_a_draft_that_still_carries_a_mark_and_says_why(self):
        document = cgu(contenu="Texte.\n\nProjet soumis à validation\n")
        page = self.publier(document)
        document.refresh_from_db()
        self.assertEqual(document.statut, "brouillon")
        self.assertContains(page, "marque de brouillon")

    def test_a_published_document_is_read_only_and_cannot_be_deleted_from_the_admin(self):
        document = cgu(contenu="Texte définitif.")
        document.publier()
        page = self.client.get(reverse("admin:core_documentjuridique_change", args=[document.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'name="contenu"')
        reponse = self.client.post(reverse("admin:core_documentjuridique_delete", args=[document.pk]), {"post": "yes"})
        self.assertEqual(reponse.status_code, 403)
        self.assertTrue(DocumentJuridique.objects.filter(pk=document.pk).exists())

    def test_the_fingerprint_is_displayed_but_not_editable(self):
        document = cgu()
        page = self.client.get(reverse("admin:core_documentjuridique_change", args=[document.pk]))
        self.assertContains(page, document.empreinte)
        self.assertNotContains(page, 'name="empreinte"')


FICHIERS_DU_DOSSIER = {"cgu": "Conditions générales d'utilisation", "cgv": "Conditions générales de vente", "mentions_legales": "Mentions légales",
                       "confidentialite": "Politique de confidentialité", "dpa": "Accord de traitement", "cookies": "Politique relative aux cookies"}
ROUTES = {"cgu": "conditions_generales", "cgv": "conditions_generales_de_vente", "mentions_legales": "mentions_legales",
          "confidentialite": "politique_de_confidentialite", "dpa": "accord_de_traitement_des_donnees", "cookies": "politique_cookies"}


class MarquesDuDossierTests(TestCase):
    def test_every_marker_used_by_the_dossier_blocks_publication(self):
        for marque in ("Entrée en vigueur : [À COMPLÉTER APRÈS VALIDATION]", "[À VÉRIFIER SUR JUSTIFICATIF RNE/Kbis]", "Projet à valider • 5 décembre 2026",
                       "Note rédactionnelle : à retirer", "Projet v1.0, 5 décembre 2026"):
            with self.subTest(marque):
                document = cgu(version=f"m{abs(hash(marque)) % 100000}", contenu=f"Texte.\n\n{marque}\n")
                with self.assertRaises(DocumentJuridiqueError):
                    document.publier()


class DossierCompletTests(TestCase):
    def test_the_six_documents_of_the_dossier_load_as_drafts_and_only_the_validated_cgu_can_be_published_as_is(self):
        call_command("charger_documents_juridiques", stdout=StringIO())
        self.assertEqual({d.type for d in DocumentJuridique.objects.all()}, set(FICHIERS_DU_DOSSIER))
        for type_, debut_du_titre in FICHIERS_DU_DOSSIER.items():
            with self.subTest(type_):
                document = DocumentJuridique.objects.get(type=type_)
                self.assertEqual(document.statut, "brouillon")
                self.assertTrue(document.titre.startswith(debut_du_titre), document.titre)
                if type_ == "cgu":      # validée le 21/12/2026 : sans marque de projet
                    self.assertEqual(document.marques_de_brouillon(), [])
                    continue
                self.assertTrue(document.marques_de_brouillon(), "le dossier porte encore ses marques de projet")
                with self.assertRaises(DocumentJuridiqueError):
                    document.publier()

    def test_the_stored_text_is_exactly_the_text_of_the_file_after_its_title(self):
        call_command("charger_documents_juridiques", stdout=StringIO())
        fichier = (FICHIER_REEL.parent / "cgv-1.0.fr.md").read_text(encoding="utf-8").splitlines()
        stocke = DocumentJuridique.objects.get(type="cgv").contenu
        self.assertEqual(stocke.strip(), "\n".join(fichier[1:]).strip())


class VisibiliteTests(TestCase):
    """Un brouillon (avec ses « [À COMPLÉTER] ») ne s'affiche pas au public : seulement en démonstration, en développement ou au personnel."""

    def page(self, type_="cgu"):
        return self.client.get(reverse(ROUTES[type_]))

    def test_the_public_never_sees_a_draft(self):
        cgu(contenu="## S\n\nTexte du brouillon [À COMPLÉTER].\n")
        page = self.page()
        self.assertContains(page, "pas encore publié")
        self.assertNotContains(page, "Texte du brouillon")

    def test_a_draft_is_shown_in_demonstration_mode_with_its_banner(self):
        cgu(contenu="## S\n\nTexte du brouillon.\n")
        with self.settings(DEMO_MODE=True):
            page = self.page()
        self.assertContains(page, "Texte du brouillon.")
        self.assertContains(page, "pas de valeur contractuelle")

    def test_a_draft_is_shown_to_staff(self):
        from django.contrib.auth.models import User
        cgu(contenu="## S\n\nTexte du brouillon.\n")
        self.client.force_login(User.objects.create_user("perso", "p@x.fr", "x", is_staff=True))
        self.assertContains(self.page(), "Texte du brouillon.")

    def test_a_draft_is_not_shown_to_an_ordinary_signed_in_user(self):
        from django.contrib.auth.models import User
        cgu(contenu="## S\n\nTexte du brouillon.\n")
        self.client.force_login(User.objects.create_user("simple", "s@x.fr", "x"))
        self.assertNotContains(self.page(), "Texte du brouillon.")

    def test_a_published_version_is_shown_to_everyone(self):
        cgu(contenu="## S\n\nTexte publié.\n").publier()
        self.assertContains(self.page(), "Texte publié.")


class RoutesEtPiedDePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("charger_documents_juridiques", stdout=StringIO())

    def test_each_document_has_its_public_page_showing_its_own_text_in_demonstration_mode(self):
        for type_, nom in ROUTES.items():
            with self.subTest(type_), self.settings(DEMO_MODE=True):
                page = self.client.get(reverse(nom))
                self.assertEqual(page.status_code, 200)
                self.assertContains(page, DocumentJuridique.objects.get(type=type_).titre.replace("'", "&#x27;"))

    def test_the_footer_of_the_access_pages_lists_only_what_the_requester_may_read(self):
        page = self.client.get(reverse("accounts_login")).content.decode()
        for nom in ROUTES.values():
            self.assertNotIn(reverse(nom), page)                      # rien de publié : aucun lien vers une page vide
        DocumentJuridique.objects.get(type="mentions_legales")        # (le dossier est chargé)
        with self.settings(DEMO_MODE=True):
            page = self.client.get(reverse("accounts_login")).content.decode()
        for nom in ROUTES.values():
            self.assertIn(reverse(nom), page)

    def test_a_published_document_appears_in_the_footer_for_everyone(self):
        document = DocumentJuridique.objects.get(type="cookies")
        document.contenu = "Texte définitif des cookies.\n"
        document.save()
        document.publier()
        page = self.client.get(reverse("accounts_login")).content.decode()
        self.assertIn(reverse("politique_cookies"), page)
        self.assertNotIn(reverse("conditions_generales_de_vente"), page)
