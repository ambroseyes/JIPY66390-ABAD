"""Le flux d'une pièce est TOUJOURS fermé par le dossier de preuve : lecture réussie, plafond dépassé, lecture interrompue.

Sans cela, un fichier lu en échec ou au-delà du plafond laisserait un descripteur ouvert à chaque génération de dossier.
On utilise un faux fichier qui garde la trace de sa fermeture : aucun accès disque.
"""
import errno
import hashlib
from unittest import mock

from django.test import SimpleTestCase

from md_conformite import dossier_preuve
from md_conformite.dossier_preuve import BLOC_LECTURE, calculer_taille_et_empreinte

CONTENU = b"abc"
SHA_ABC = hashlib.sha256(CONTENU).hexdigest()


class FluxEspion:
    """Un flux en mémoire qui retient s'il a été fermé et peut tomber en panne à la lecture."""

    def __init__(self, blocs, panne=None):
        self.blocs, self.panne, self.ferme, self.lectures = list(blocs), panne, False, 0

    def read(self, _taille):
        self.lectures += 1
        if self.panne is not None and self.lectures == 2:
            raise self.panne
        return self.blocs.pop(0) if self.blocs else b""

    def close(self):
        self.ferme = True


class FichierEspion:
    def __init__(self, flux=None, erreur_ouverture=None):
        self.flux, self.erreur_ouverture, self.ouvertures = flux, erreur_ouverture, 0

    def open(self, _mode):
        self.ouvertures += 1
        if self.erreur_ouverture is not None:
            raise self.erreur_ouverture
        return self.flux


class FermetureDuFluxTests(SimpleTestCase):
    def lire(self, flux, plafond=None):
        plafond = dossier_preuve.MAX_OCTETS_PAR_PIECE if plafond is None else plafond
        with mock.patch.object(dossier_preuve, "MAX_OCTETS_PAR_PIECE", plafond):
            return calculer_taille_et_empreinte(FichierEspion(flux))

    def test_the_stream_is_closed_after_a_successful_read(self):
        flux = FluxEspion([CONTENU])
        lecture = self.lire(flux)
        self.assertEqual((lecture.taille, lecture.empreinte), (len(CONTENU), SHA_ABC))
        self.assertTrue(flux.ferme)

    def test_the_stream_is_closed_for_an_empty_file(self):
        flux = FluxEspion([])
        lecture = self.lire(flux)
        self.assertEqual(lecture.taille, 0)
        self.assertTrue(flux.ferme)

    def test_the_stream_is_closed_when_the_size_cap_is_exceeded(self):
        flux = FluxEspion([b"x" * BLOC_LECTURE, b"y" * BLOC_LECTURE])
        lecture = self.lire(flux, plafond=BLOC_LECTURE)
        self.assertIn("trop volumineux", lecture.motif)
        self.assertTrue(flux.ferme)

    def test_the_boundary_exactly_at_the_cap_is_read_and_closed(self):
        flux = FluxEspion([b"x" * BLOC_LECTURE])
        lecture = self.lire(flux, plafond=BLOC_LECTURE)
        self.assertEqual(lecture.taille, BLOC_LECTURE)
        self.assertTrue(flux.ferme)

    def test_the_stream_is_closed_when_the_read_is_interrupted_by_an_io_error(self):
        flux = FluxEspion([b"x" * BLOC_LECTURE, b"y"], panne=OSError(errno.EIO, "Input/output error"))
        lecture = self.lire(flux)
        self.assertIn("illisible", lecture.motif)
        self.assertTrue(flux.ferme)

    def test_the_stream_is_closed_when_the_read_is_interrupted_by_a_value_error(self):
        flux = FluxEspion([b"x" * BLOC_LECTURE, b"y"], panne=ValueError("flux fermé par ailleurs"))
        lecture = self.lire(flux)
        self.assertIn("illisible", lecture.motif)
        self.assertTrue(flux.ferme)

    def test_no_stream_exists_when_the_open_itself_fails_and_nothing_is_raised(self):
        for erreur in (FileNotFoundError(errno.ENOENT, "absent"), PermissionError(errno.EACCES, "refusé"), ValueError("aucun fichier")):
            with self.subTest(erreur=type(erreur).__name__):
                fichier = FichierEspion(erreur_ouverture=erreur)
                lecture = calculer_taille_et_empreinte(fichier)
                self.assertTrue(lecture.motif)
                self.assertEqual(fichier.ouvertures, 1)

    def test_the_reason_never_repeats_the_system_message(self):
        flux = FluxEspion([b"x", b"y"], panne=OSError(errno.EIO, "secret-systeme /var/interne"))
        lecture = self.lire(flux)
        self.assertNotIn("secret-systeme", lecture.motif)
        self.assertNotIn("/var/interne", lecture.motif)
