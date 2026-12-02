"""P5.5 : dossier de preuve (PDF) d'une échéance de conformité.

Le dossier RASSEMBLE ce que l'outil connaît (échéance, règle appliquée avec sa source, pièces avec leur empreinte, historique d'audit) ;
il n'atteste JAMAIS que l'obligation est remplie et le dit en tête et en pied. Toutes les règles ci-dessous sont FICTIVES (jeu de test) :
la matrice livrée est vide et aucune règle légale n'est écrite dans le code.

Deux niveaux : le CONTENU (objet immuable, testé en texte) et le PDF (octets, testé sur sa forme). Les dates sont fixes.
"""
import dataclasses
import datetime
import errno
import hashlib
import re
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import OperationalError, connection, transaction
from django.test import TestCase
from django.urls import reverse

from audit.models import Action, AuditEvent
from core.models import Membre, Role
from md_conformite import dossier_preuve
from md_conformite.dossier_preuve import construire_contenu, rendre_pdf
from md_conformite.models import EcheanceConformite, RegleConformite
from md_GED.models import FICHE_DOCUMENT
from tests.test_conformite_regle import ACCEPTER_FICTIVES, regle

D = datetime.date
AUJOURD_HUI = D(2026, 11, 26)
CONFORME = re.compile(r"\bconformes?\b", re.IGNORECASE)
MENTION = "Ce document ne certifie pas que l'obligation est remplie"
CHEMIN_DU_SERVEUR = "/var/interne/secret-disque"
SHA_ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"  # SHA-256 de b"abc"
OBJET = "md_conformite.echeanceconformite"


def texte(contenu):
    return "\n".join(contenu.lignes)


def pdf_lisible(contenu):
    return rendre_pdf(contenu, comprime=False)


def fichier(contenu=b"abc", nom="attestation.pdf"):
    return SimpleUploadedFile(nom, contenu, content_type="application/pdf")


def pages_du_pdf(pdf):
    return len(re.findall(rb"/Type /Page(?!s)", pdf))


class Base(TestCase):
    def setUp(self):
        self.client.raise_request_exception = False
        self.alice = User.objects.create_user("alice", "alice@agence-a.fr")     # gérante, agence A
        self.bob = User.objects.create_user("bob", "bob@agence-a.fr")           # collaborateur, agence A
        self.lea = User.objects.create_user("lea", "lea@agence-a.fr")           # lecture seule, agence A
        self.carol = User.objects.create_user("carol", "carol@agence-c.fr")     # gérante, agence C
        agence = self.alice.membre.organisation
        agence.nom = "Agence des Tilleuls"
        agence.save()
        Membre.objects.filter(user=self.bob).update(organisation=agence, role=Role.COLLABORATEUR)
        Membre.objects.filter(user=self.lea).update(organisation=agence, role=Role.LECTURE_SEULE)
        self.echeance = EcheanceConformite.objects.create(
            user=self.alice, intitule="Contrôle annuel de la chaudière", date_echeance=D(2026, 12, 31))

    def piece(self, nom="Attestation 2026", contenu=b"abc", echeance=None, user=None):
        return FICHE_DOCUMENT.objects.create(user=user or self.alice, name=nom, fichier=fichier(contenu),
                                             echeance_conformite=echeance or self.echeance)

    def relier(self, **overrides):
        """Lie l'échéance à une règle fictive, sans passer par le moteur (le dossier lit seulement ce qui est enregistré)."""
        r = regle(**overrides)
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(regle=r, point_de_depart=D(2026, 1, 15))
        self.echeance.refresh_from_db()
        return r

    def contenu(self):
        return construire_contenu(self.echeance, AUJOURD_HUI)

    def url_du_dossier(self, echeance=None):
        return reverse("dossier_preuve_echeance", args=[(echeance or self.echeance).pk])


@ACCEPTER_FICTIVES
class EnteteEtEcheanceTests(Base):
    def test_the_header_names_the_agency_the_date_and_says_in_plain_words_that_nothing_is_certified(self):
        lignes = self.contenu().lignes
        self.assertIn("Agence des Tilleuls", texte(self.contenu()))
        self.assertIn("26/11/2026", texte(self.contenu()))
        self.assertTrue(any(MENTION in ligne for ligne in lignes[:8]), "mention absente de l'en-tête")
        self.assertTrue(any(MENTION in ligne for ligne in lignes[-6:]), "mention absente du pied")

    def test_the_deadline_is_described_with_status_and_completion_date(self):
        self.assertIn("Contrôle annuel de la chaudière", texte(self.contenu()))
        self.assertIn("31/12/2026", texte(self.contenu()))
        self.assertIn("À venir", texte(self.contenu()))
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(statut="fait", date_realisation=D(2026, 10, 1))
        self.echeance.refresh_from_db()
        self.assertIn("Fait", texte(self.contenu()))
        self.assertIn("01/10/2026", texte(self.contenu()))

    def test_an_overdue_deadline_says_so(self):
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(date_echeance=D(2026, 1, 1))
        self.echeance.refresh_from_db()
        self.assertIn("En retard", texte(self.contenu()))

    def test_long_notes_are_cut_at_a_word_boundary_and_the_cut_is_announced(self):
        mots = [f"{chr(97 + i % 26)}" * 100 for i in range(60)]
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(notes=" ".join(mots))
        self.echeance.refresh_from_db()
        t = texte(self.contenu())
        self.assertIn("notes tronquées", t)
        affiches = re.findall(r"\b([a-z])\1*\b", t)  # chaque suite d'une même lettre est un mot des notes
        mots_affiches = [m.group(0) for m in re.finditer(r"\b([a-z])\1{20,}\b", t)]
        self.assertTrue(mots_affiches)
        self.assertTrue(all(len(m) == 100 for m in mots_affiches), "un mot a été coupé en deux")
        self.assertLess(len(mots_affiches), 60)
        self.assertTrue(affiches)

    def test_short_notes_are_complete_and_keep_their_line_breaks(self):
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(notes="ligne A\nligne B")
        self.echeance.refresh_from_db()
        lignes = self.contenu().lignes
        self.assertIn("ligne A", lignes)
        self.assertIn("ligne B", lignes)
        self.assertNotIn("notes tronquées", texte(self.contenu()))


@ACCEPTER_FICTIVES
class RegleTests(Base):
    def test_a_deadline_without_a_rule_says_it_was_entered_by_hand(self):
        self.assertIn("Aucune règle de la matrice appliquée : échéance saisie à la main", texte(self.contenu()))

    def test_the_rule_is_described_with_its_full_source_and_its_validation(self):
        self.relier(source="Article fictif 1\n\nAlinéa fictif 2 : l'exemple d'une source\nsur plusieurs lignes")
        t = texte(self.contenu())
        for attendu in ("regle-fictive-lien", "version 1", "profil-fictif", "[FICTIF] Règle de lien", "12 mois",
                        "10/01/2020", "VALIDATION FICTIVE DE TEST", "01/02/2020", "15/01/2026"):
            with self.subTest(attendu=attendu):
                self.assertIn(attendu, t)
        lignes = self.contenu().lignes
        self.assertIn("Article fictif 1", lignes)
        self.assertIn("Alinéa fictif 2 : l'exemple d'une source", lignes)
        self.assertIn("sur plusieurs lignes", lignes)
        self.assertNotIn("Aucune règle de la matrice appliquée", t)
        self.assertNotIn("retirée", t)
        self.assertNotIn("plus en vigueur", t)

    def test_a_rule_whose_source_is_empty_says_so_instead_of_staying_silent(self):
        r = self.relier()
        RegleConformite.objects.filter(pk=r.pk).update(source="", statut=RegleConformite.RETIREE)  # la base interdit une source vide sur une règle validée
        self.echeance.refresh_from_db()
        self.assertIn("source non renseignée", texte(self.contenu()))

    def test_a_retired_rule_is_flagged_clearly(self):
        r = self.relier()
        RegleConformite.objects.filter(pk=r.pk).update(statut=RegleConformite.RETIREE)
        self.echeance.refresh_from_db()
        self.assertIn("retirée", texte(self.contenu()))

    def test_a_rule_no_longer_in_force_is_flagged_with_its_end_date(self):
        r = self.relier()
        RegleConformite.objects.filter(pk=r.pk).update(valide_au=D(2026, 6, 30))
        self.echeance.refresh_from_db()
        t = texte(self.contenu())
        self.assertIn("plus en vigueur", t)
        self.assertIn("30/06/2026", t)

    def test_a_rule_still_in_force_is_not_flagged(self):
        r = self.relier()
        RegleConformite.objects.filter(pk=r.pk).update(valide_au=D(2026, 11, 26))  # dernier jour inclus
        self.echeance.refresh_from_db()
        self.assertNotIn("plus en vigueur", texte(self.contenu()))

    def test_a_very_long_source_is_cut_only_beyond_the_declared_limit_and_says_so(self):
        self.relier(source="x" * 50)
        with mock.patch.object(dossier_preuve, "MAX_SOURCE_CARACTERES", 20):
            t = texte(self.contenu())
        self.assertIn("source tronquée", t.lower())
        self.assertNotIn("x" * 21, t)


@ACCEPTER_FICTIVES
class PiecesTests(Base):
    def test_the_sha256_of_a_known_file_is_exact_and_computed_from_the_private_storage(self):
        self.piece(nom="Attestation 2026", contenu=b"abc")
        t = texte(self.contenu())
        self.assertIn("Attestation 2026", t)
        self.assertIn(SHA_ABC, self.contenu().lignes)
        self.assertIn("3 octets", t)

    def test_the_hash_follows_the_bytes_on_disk_not_a_stored_value(self):
        document = self.piece()
        Path(document.fichier.path).write_bytes(b"autre contenu")
        self.assertIn(hashlib.sha256(b"autre contenu").hexdigest(), self.contenu().lignes)
        self.assertNotIn(SHA_ABC, texte(self.contenu()))

    def test_no_piece_is_said_in_words(self):
        self.assertIn("Aucune pièce jointe", texte(self.contenu()))

    def test_a_missing_file_is_reported_without_a_server_path_and_the_rest_is_kept(self):
        manquante = self.piece(nom="Pièce manquante")
        self.piece(nom="Pièce saine", contenu=b"abc")
        Path(manquante.fichier.path).unlink()
        t = texte(self.contenu())
        self.assertIn("fichier introuvable", t.lower())
        self.assertIn(SHA_ABC, t)
        self.assertNotIn(str(settings.PRIVATE_MEDIA_ROOT), t)
        self.assertNotIn("moduleGED", t)
        self.assertTrue(pdf_lisible(self.contenu()).startswith(b"%PDF"))

    def test_a_piece_without_any_file_name_is_reported_as_missing(self):
        document = self.piece()
        FICHE_DOCUMENT.objects.filter(pk=document.pk).update(fichier="")
        self.assertIn("fichier introuvable", texte(self.contenu()).lower())

    def test_every_kind_of_read_failure_is_reported_as_unreadable_without_disclosing_anything(self):
        self.piece()
        erreurs = (PermissionError(errno.EACCES, "Permission denied", CHEMIN_DU_SERVEUR),
                   OSError(errno.EIO, "Input/output error", CHEMIN_DU_SERVEUR),
                   OSError(CHEMIN_DU_SERVEUR),
                   SuspiciousFileOperation(CHEMIN_DU_SERVEUR))
        for erreur in erreurs:
            with self.subTest(erreur=repr(erreur)), mock.patch("django.db.models.fields.files.FieldFile.open", side_effect=erreur):
                t = texte(self.contenu())
                self.assertIn("illisible", t.lower())
                for fuite in ("secret-disque", "Permission denied", "Input/output error", str(settings.PRIVATE_MEDIA_ROOT)):
                    self.assertNotIn(fuite, t)

    def test_a_failure_in_the_middle_of_the_read_is_reported_as_unreadable(self):
        self.piece()

        class Cassee:
            def read(self, _taille=-1):
                raise OSError(errno.EIO, "Input/output error", CHEMIN_DU_SERVEUR)

            def close(self):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *_exc):
                return False

        with mock.patch("django.db.models.fields.files.FieldFile.open", return_value=Cassee()):
            t = texte(self.contenu())
        self.assertIn("illisible", t.lower())
        self.assertNotIn("secret-disque", t)

    def test_a_failure_is_logged_for_the_administrator(self):
        self.piece()
        with mock.patch("django.db.models.fields.files.FieldFile.open", side_effect=PermissionError(errno.EACCES, "refusé")), \
                self.assertLogs("md_conformite.dossier_preuve", level="WARNING"):
            self.contenu()

    def test_the_file_is_read_by_blocks_never_whole(self):
        contenu = b"z" * (dossier_preuve.BLOC_LECTURE * 3 + 17)
        self.piece(contenu=contenu)
        tailles = []
        vrai_open = type(FICHE_DOCUMENT().fichier).open

        class Espion:
            def __init__(self, flux):
                self.flux = flux

            def read(self, taille=-1):
                tailles.append(taille)
                return self.flux.read(taille)

            def close(self):
                self.flux.close()

            def __enter__(self):
                return self

            def __exit__(self, *_exc):
                self.close()
                return False

        def ouvrir(champ, mode="rb"):
            return Espion(vrai_open(champ, mode))

        with mock.patch("django.db.models.fields.files.FieldFile.open", ouvrir):
            t = texte(self.contenu())
        self.assertIn(hashlib.sha256(contenu).hexdigest(), t)
        self.assertGreaterEqual(len(tailles), 4)
        self.assertTrue(all(isinstance(n, int) and 0 < n <= dossier_preuve.BLOC_LECTURE for n in tailles), tailles)

    def test_a_file_above_the_size_limit_is_reported_and_not_hashed(self):
        self.piece(contenu=b"y" * 100)
        with mock.patch.object(dossier_preuve, "MAX_OCTETS_PAR_PIECE", 50):
            t = texte(self.contenu())
        self.assertIn("trop volumineux", t.lower())
        self.assertNotIn(hashlib.sha256(b"y" * 100).hexdigest(), t)

    def test_pieces_of_another_deadline_are_not_listed(self):
        autre = EcheanceConformite.objects.create(user=self.alice, intitule="Autre", date_echeance=D(2026, 5, 5))
        self.piece(nom="Pièce de l'autre", echeance=autre)
        self.assertNotIn("Pièce de l'autre", texte(self.contenu()))

    def test_pieces_beyond_the_limit_are_counted_not_silently_dropped(self):
        for i in range(5):
            self.piece(nom=f"Pièce {i}")
        with mock.patch.object(dossier_preuve, "MAX_PIECES", 3):
            t = texte(self.contenu())
        self.assertIn("2 pièces non listées", t)
        self.assertIn("Pièce 2", t)
        self.assertNotIn("Pièce 3", t)


@ACCEPTER_FICTIVES
class HistoriqueTests(Base):
    def evenement(self, objet_id=None, acteur=None, details=None, action=Action.ECHEANCE_CONFORMITE, objet_type=OBJET):
        return AuditEvent.objects.create(action=action, acteur_id=(acteur or self.bob).pk, objet_type=objet_type,
                                         objet_id=str(objet_id or self.echeance.pk), details=details or {"operation": "creee"})

    def test_events_of_this_deadline_are_listed_with_the_account_number_and_never_the_email(self):
        self.evenement(details={"operation": "faite"})
        t = texte(self.contenu())
        self.assertIn(f"compte n° {self.bob.pk}", t)
        self.assertIn("faite", t)
        self.assertNotIn("@", t)
        self.assertNotIn("bob@agence-a.fr", t)

    def test_events_of_other_objects_and_other_deadlines_are_excluded(self):
        autre = EcheanceConformite.objects.create(user=self.alice, intitule="Autre", date_echeance=D(2026, 5, 5))
        self.evenement(objet_id=autre.pk, details={"operation": "creee", "regle": "AUTRE-ECHEANCE"})
        self.evenement(objet_type="md_conformite.regleconformite", details={"operation": "validee", "code": "AUTRE-OBJET"})
        t = texte(self.contenu())
        self.assertNotIn("AUTRE-ECHEANCE", t)
        self.assertNotIn("AUTRE-OBJET", t)

    def test_details_are_shown_but_never_a_source_text(self):
        self.evenement(details={"operation": "regle_liee", "regle": "regle-fictive-lien", "version": 1,
                                "source": "TEXTE-DE-SOURCE-A-NE-PAS-AFFICHER"})
        t = texte(self.contenu())
        self.assertIn("regle-fictive-lien", t)
        self.assertNotIn("TEXTE-DE-SOURCE-A-NE-PAS-AFFICHER", t)

    def test_events_are_in_chronological_order(self):
        self.evenement(details={"operation": "creee"})
        self.evenement(details={"operation": "faite"})
        self.evenement(details={"operation": "rouverte"})
        t = texte(self.contenu())
        self.assertLess(t.index("| créée |"), t.index("| faite |"))
        self.assertLess(t.index("| faite |"), t.index("| rouverte |"))

    def test_an_event_without_actor_does_not_break_the_dossier(self):
        AuditEvent.objects.create(action=Action.ECHEANCE_CONFORMITE, objet_type=OBJET, objet_id=str(self.echeance.pk),
                                  details={"operation": "creee"})
        self.assertIn("compte inconnu", texte(self.contenu()))

    def test_a_failed_event_and_unusual_details_are_shown_without_breaking_the_dossier(self):
        AuditEvent.objects.create(action=Action.ECHEANCE_CONFORMITE, acteur_id=self.bob.pk, objet_type=OBJET,
                                  objet_id=str(self.echeance.pk), resultat="echec", details=["pas", "un", "dictionnaire"])
        t = texte(self.contenu())
        self.assertIn("résultat : echec", t)
        self.assertNotIn("dictionnaire", t)

    def test_no_event_is_said_in_words(self):
        self.assertIn("Aucun événement", texte(self.contenu()))

    def test_events_beyond_the_limit_keep_the_most_recent_and_the_cut_is_announced(self):
        for i in range(5):
            self.evenement(details={"operation": "creee", "numero": i})
        with mock.patch.object(dossier_preuve, "MAX_EVENEMENTS", 2):
            t = texte(self.contenu())
        self.assertIn("numero=4", t)
        self.assertNotIn("numero=0", t)
        self.assertIn("3 événements plus anciens non listés", t)


class PresentationTests(Base):
    """Lisibilité du PDF réel (défauts vus à l'image) : historique court, blocs de pièces aérés."""

    def evenement(self, details=None, action=Action.ECHEANCE_CONFORMITE):
        return AuditEvent.objects.create(action=action, acteur_id=self.bob.pk, objet_type=OBJET, objet_id=str(self.echeance.pk),
                                         details=details or {"operation": "creee"})

    def test_an_audit_line_reads_like_a_sentence_not_like_a_record(self):
        self.evenement(details={"operation": "regle_liee", "regle": "regle-fictive-lien", "version": 2})
        self.evenement(details={"operation": "piece_ajoutee"})
        t = texte(self.contenu())
        self.assertNotIn("operation=", t)
        self.assertNotIn("(création, modification", t)                  # le long libellé du type d'action
        self.assertIn("| règle liée |", t)
        self.assertIn("| pièce ajoutée |", t)
        self.assertIn("regle=regle-fictive-lien", t)                    # les autres détails restent lisibles
        self.assertIn("version=2", t)

    def test_an_unknown_operation_is_shown_as_it_is_and_other_actions_keep_their_label(self):
        self.evenement(details={"operation": "inconnue-future"})
        self.evenement(action=Action.TELECHARGEMENT_DOCUMENT, details={"type": "dossier_preuve"})
        t = texte(self.contenu())
        self.assertIn("| inconnue-future |", t)
        self.assertIn(Action.TELECHARGEMENT_DOCUMENT.label, t)
        self.assertIn("type=dossier_preuve", t)

    def test_an_audit_line_is_short_enough_to_stay_on_one_line_in_the_usual_case(self):
        self.evenement(details={"operation": "creee"})
        lignes = [ligne for ligne in self.contenu().lignes if "| créée |" in ligne]
        self.assertEqual(len(lignes), 1)
        self.assertLess(len(lignes[0]), 70)

    def test_each_piece_block_is_separated_from_the_previous_one_by_a_blank_line(self):
        self.piece(nom="Première pièce")
        self.piece(nom="Deuxième pièce")
        self.piece(nom="Troisième pièce")
        blocs = list(self.contenu().blocs)
        for titre in ("2. Deuxième pièce", "3. Troisième pièce"):
            i = next(n for n, (_, texte_bloc) in enumerate(blocs) if texte_bloc == titre)
            self.assertEqual(blocs[i - 1], ("espace", ""), titre)
        i = next(n for n, (_, texte_bloc) in enumerate(blocs) if texte_bloc == "1. Première pièce")
        self.assertNotEqual(blocs[i - 1], ("espace", ""))              # pas de vide en trop juste après le titre de section


@ACCEPTER_FICTIVES
class JamaisConformeTests(Base):
    def test_the_word_is_never_an_affirmation_in_any_scenario(self):
        self.piece()
        self.relier()
        AuditEvent.objects.create(action=Action.ECHEANCE_CONFORMITE, acteur_id=self.bob.pk, objet_type=OBJET,
                                  objet_id=str(self.echeance.pk), details={"operation": "faite"})
        scenarios = [self.contenu()]
        RegleConformite.objects.update(statut=RegleConformite.RETIREE)
        scenarios.append(self.contenu())
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(statut="fait", date_realisation=D(2026, 10, 1), regle=None,
                                                                    point_de_depart=None)
        self.echeance.refresh_from_db()
        scenarios.append(self.contenu())
        for contenu in scenarios:
            self.assertIsNone(CONFORME.search(texte(contenu)), CONFORME.search(texte(contenu)))
            self.assertIn(MENTION, texte(contenu))


@ACCEPTER_FICTIVES
class ContenuObjetTests(Base):
    def test_the_content_is_immutable(self):
        contenu = self.contenu()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            contenu.nom_fichier = "x.pdf"
        self.assertIsInstance(contenu.blocs, tuple)

    def test_the_file_name_is_a_safe_slug(self):
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(intitule='Bail "é" /../x\r\nX-Evil: 1')
        self.echeance.refresh_from_db()
        self.assertRegex(self.contenu().nom_fichier, r"^dossier-preuve-[a-z0-9-]+-2026-12-31\.pdf$")

    def test_a_title_made_only_of_symbols_still_gives_a_file_name(self):
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(intitule="日本")
        self.echeance.refresh_from_db()
        self.assertRegex(self.contenu().nom_fichier, r"^dossier-preuve-echeance-2026-12-31\.pdf$")

    def test_user_text_is_kept_as_text_and_unrepresentable_characters_do_not_break_the_document(self):
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(
            intitule="<b>x</b> & <font color='red'>y</font> d'été « ok » œuvre €", notes="日本\x01\x07 fin")
        self.echeance.refresh_from_db()
        contenu = self.contenu()
        self.assertIn("<b>x</b> & <font color='red'>y</font> d'été « ok » œuvre €", texte(contenu))
        self.assertNotRegex(texte(contenu), r"[\x00-\x08]")  # PostgreSQL refuse NUL : on teste les autres caractères de contrôle
        pdf = pdf_lisible(contenu)
        self.assertIn(b"<b>x</b>", pdf)
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))


@ACCEPTER_FICTIVES
class PdfTests(Base):
    def test_the_pdf_is_well_formed_compressed_or_not(self):
        for comprime in (True, False):
            with self.subTest(comprime=comprime):
                pdf = rendre_pdf(self.contenu(), comprime=comprime)
                self.assertTrue(pdf.startswith(b"%PDF"))
                self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))

    def test_the_uncompressed_pdf_really_contains_the_text_and_the_page_footer(self):
        self.relier()
        pdf = pdf_lisible(self.contenu())
        for attendu in (b"DOSSIER DE PREUVE", b"Contr", b"Agence des Tilleuls", b"regle-fictive-lien"):
            with self.subTest(attendu=attendu):
                self.assertIn(attendu, pdf)
        self.assertRegex(pdf, rb"Page 1 / 1 ")
        self.assertIn(b"ne certifie pas", pdf.split(b"Page 1 / 1")[1])  # le pied de page porte lui aussi la mention

    def test_a_long_source_and_fifty_pieces_paginate_correctly(self):
        source = "\n".join(f"Alinéa fictif {i} : " + "texte de source " * 8 for i in range(170))[:20000]
        self.relier(source=source)
        for i in range(50):
            self.piece(nom=f"Pièce numéro {i:02d}", contenu=f"contenu {i}".encode())
        contenu = self.contenu()
        pdf = pdf_lisible(contenu)
        pages = pages_du_pdf(pdf)
        self.assertGreaterEqual(pages, 8)
        numeros = [int(m) for m in re.findall(rb"Page (\d+) / %d " % pages, pdf)]
        self.assertEqual(numeros, list(range(1, pages + 1)))
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))
        for i in (0, 25, 49):
            self.assertIn(f"Pièce numéro {i:02d}", texte(contenu))
        self.assertIn(hashlib.sha256(b"contenu 49").hexdigest(), texte(contenu))
        self.assertIn("Alinéa fictif 0 :", texte(contenu))

    def test_a_pathological_document_is_cut_at_the_line_limit_and_says_so(self):
        self.relier(source="\n".join(f"ligne {i}" for i in range(500)))
        with mock.patch.object(dossier_preuve, "MAX_LIGNES", 100):
            pdf = pdf_lisible(self.contenu())
        self.assertIn(b"tronqu", pdf)
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))

    def test_a_word_longer_than_the_page_is_broken_instead_of_overflowing(self):
        EcheanceConformite.objects.filter(pk=self.echeance.pk).update(intitule="M" * 150)
        self.echeance.refresh_from_db()
        self.assertTrue(pdf_lisible(self.contenu()).rstrip().endswith(b"%%EOF"))


@ACCEPTER_FICTIVES
class TelechargementTests(Base):
    def test_the_download_is_a_pdf_attachment_never_cached_and_audited(self):
        self.client.force_login(self.bob)
        reponse = self.client.get(self.url_du_dossier())
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertRegex(reponse["Content-Disposition"], r'^attachment; filename="dossier-preuve-[a-z0-9-]+-2026-12-31\.pdf"$')
        for directive in ("no-store", "private"):
            self.assertIn(directive, reponse["Cache-Control"])
        self.assertTrue(reponse.content.startswith(b"%PDF"))
        evenement = AuditEvent.objects.get(action=Action.TELECHARGEMENT_DOCUMENT)
        self.assertEqual((evenement.objet_type, evenement.objet_id, evenement.acteur_id, evenement.details),
                         (OBJET, str(self.echeance.pk), self.bob.pk, {"type": "dossier_preuve"}))

    def test_every_role_of_the_agency_can_download_it_read_only_included(self):
        for user in (self.alice, self.bob, self.lea):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.url_du_dossier()).status_code, 200)

    def test_another_agency_and_an_unknown_deadline_get_a_404_and_leave_no_audit_event(self):
        self.client.force_login(self.carol)
        self.assertEqual(self.client.get(self.url_du_dossier()).status_code, 404)
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse("dossier_preuve_echeance", args=[10 ** 9])).status_code, 404)
        self.assertFalse(AuditEvent.objects.filter(action=Action.TELECHARGEMENT_DOCUMENT).exists())

    def test_a_signed_out_visitor_is_sent_to_the_login(self):
        reponse = self.client.get(self.url_du_dossier())
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("accounts_login"), reponse["Location"])
        self.assertFalse(AuditEvent.objects.filter(action=Action.TELECHARGEMENT_DOCUMENT).exists())

    def test_only_get_is_accepted(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.post(self.url_du_dossier()).status_code, 405)

    def test_a_second_download_lists_the_first_one_in_the_history(self):
        self.client.force_login(self.alice)
        self.client.get(self.url_du_dossier())
        with mock.patch("md_conformite.views_preuve.rendre_pdf", side_effect=lambda c: rendre_pdf(c, comprime=False)):
            pdf = self.client.get(self.url_du_dossier()).content
        self.assertIn(b"T\\351l\\351chargement de document", pdf)  # le PDF écrit les accents en octal (WinAnsi)

    def test_the_detail_page_links_to_the_dossier(self):
        self.client.force_login(self.alice)
        page = self.client.get(reverse("detail_echeance_conformite", args=[self.echeance.pk])).content.decode()
        self.assertIn(self.url_du_dossier(), page)
        self.assertIn("Dossier de preuve (PDF)", page)

    def test_missing_and_unreadable_files_do_not_stop_the_download_and_leak_nothing(self):
        manquante = self.piece(nom="Pièce manquante")
        self.piece(nom="Pièce illisible")
        Path(manquante.fichier.path).unlink()
        self.client.force_login(self.alice)
        vrai_open = type(FICHE_DOCUMENT().fichier).open

        def ouvrir(champ, mode="rb"):
            if "illisible" in champ.instance.name:
                raise PermissionError(errno.EACCES, "Permission denied", CHEMIN_DU_SERVEUR)
            return vrai_open(champ, mode)

        with mock.patch("django.db.models.fields.files.FieldFile.open", ouvrir), \
                mock.patch("md_conformite.views_preuve.rendre_pdf", side_effect=lambda c: rendre_pdf(c, comprime=False)):
            reponse = self.client.get(self.url_du_dossier())
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(b"introuvable", reponse.content)
        self.assertIn(b"illisible", reponse.content)
        for fuite in (b"secret-disque", b"Permission denied", str(settings.PRIVATE_MEDIA_ROOT).encode()):
            self.assertNotIn(fuite, reponse.content)
        self.assertTrue(AuditEvent.objects.filter(action=Action.TELECHARGEMENT_DOCUMENT).exists())


@ACCEPTER_FICTIVES
class PannesTests(Base):
    """Pannes injectées : page 500 propre (sans détail), rien d'écrit dans l'audit, et le test refuse de passer à vide."""
    PANNE = "base indisponible /var/interne/secret-disque"
    TABLES = ("md_conformite_echeanceconformite", "md_conformite_regleconformite", "md_GED_fiche_document", "audit_auditevent")

    def setUp(self):
        super().setUp()
        self.relier()
        self.piece()
        self.client.force_login(self.alice)

    def telechargements(self):
        return AuditEvent.objects.filter(action=Action.TELECHARGEMENT_DOCUMENT).count()

    def verifier_page_500_propre(self, reponse):
        self.assertEqual(reponse.status_code, 500)
        page = reponse.content.decode()
        for fuite in ("secret-disque", "base indisponible", "OperationalError", "Traceback", "boom", "reportlab"):
            self.assertNotIn(fuite, page)

    def test_a_database_failure_on_each_table_read_gives_a_clean_500_and_no_audit_event(self):
        for table in self.TABLES:
            with self.subTest(table=table):
                atteintes = []

                def panne(execute, sql, params, many, context, table=table, atteintes=atteintes):
                    if table in sql and sql.lstrip().upper().startswith("SELECT"):
                        atteintes.append(sql)
                        raise OperationalError(self.PANNE)
                    return execute(sql, params, many, context)

                with connection.execute_wrapper(panne):
                    reponse = self.client.get(self.url_du_dossier())
                transaction.set_rollback(False)
                self.assertTrue(atteintes, f"la lecture de {table} n'a pas été atteinte : la panne n'a rien prouvé")
                self.verifier_page_500_propre(reponse)
                self.assertEqual(self.telechargements(), 0)

    def test_a_failure_to_read_the_agency_name_gives_a_clean_500(self):
        with mock.patch("md_conformite.dossier_preuve.organisation_de", side_effect=OperationalError(self.PANNE)):
            reponse = self.client.get(self.url_du_dossier())
        self.verifier_page_500_propre(reponse)
        self.assertEqual(self.telechargements(), 0)

    def test_a_failure_of_the_pdf_renderer_gives_a_clean_logged_500_and_no_audit_event(self):
        with mock.patch("md_conformite.views_preuve.rendre_pdf", side_effect=RuntimeError("boom /var/interne/secret-disque")), \
                self.assertLogs("md_conformite.views_preuve", level="ERROR"):
            reponse = self.client.get(self.url_du_dossier())
        self.verifier_page_500_propre(reponse)
        self.assertEqual(self.telechargements(), 0)

    def test_a_real_failure_inside_reportlab_gives_the_same_clean_500(self):
        with mock.patch("reportlab.pdfgen.canvas.Canvas.drawString", side_effect=ValueError("boom /var/interne/secret-disque")), \
                self.assertLogs("md_conformite.views_preuve", level="ERROR"):
            reponse = self.client.get(self.url_du_dossier())
        self.verifier_page_500_propre(reponse)
        self.assertEqual(self.telechargements(), 0)

    def test_a_failure_to_write_the_audit_event_is_logged_and_does_not_lose_the_document(self):
        def panne(execute, sql, params, many, context):
            if "audit_auditevent" in sql and sql.lstrip().upper().startswith("INSERT"):
                raise OperationalError(self.PANNE)
            return execute(sql, params, many, context)

        with connection.execute_wrapper(panne), self.assertLogs("audit.services", level="ERROR"):
            reponse = self.client.get(self.url_du_dossier())
        transaction.set_rollback(False)
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.content.startswith(b"%PDF"))
