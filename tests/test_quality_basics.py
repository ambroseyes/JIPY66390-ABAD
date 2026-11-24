"""Petits défauts de robustesse relevés par l'audit (R1.6)."""
import contextlib
import io

from django.apps import apps
from django.contrib.auth.models import User
from django.test import TestCase

from md_travaux.forms import DossierTravauxForm
from tests.factories import make

OUR_APPS = {"accounts", "annonces", "md_cptable", "md_etat_lieu", "md_extranet", "md_finance", "md_GED",
            "md_locative", "md_reg", "md_syndic", "md_transaction", "md_travaux"}


class DossierTravauxFormTests(TestCase):
    def _data(self, **override):
        return {"reference_travaux": "R", "designation": "D", "date_deb": "2026-01-01", "date_fin": "2026-02-01",
                "statut": "prevision", **override}

    def test_a_missing_start_date_is_a_validation_error_not_a_crash(self):
        data = self._data()
        del data["date_deb"]
        form = DossierTravauxForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("date_deb", form.errors)

    def test_end_before_start_is_refused(self):
        form = DossierTravauxForm(data=self._data(date_fin="2025-12-01"))
        self.assertFalse(form.is_valid())
        self.assertIn("date_fin", form.errors)

    def test_validation_prints_nothing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            DossierTravauxForm(data=self._data()).is_valid()
        self.assertEqual(out.getvalue(), "")


class ModelStrTests(TestCase):
    def test_str_never_raises(self):
        owner = User.objects.create_user("alice", "alice@agence-a.fr")
        failures, built = [], 0
        for model in apps.get_models():
            if model._meta.app_label not in OUR_APPS:
                continue
            try:
                instance = make(model, owner)
            except Exception:  # noqa: BLE001 - la fabrique ne sait pas tout construire ; on le compte
                continue
            built += 1
            try:
                str(instance)
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{model.__name__}: {type(exc).__name__}: {exc}")
        self.assertGreater(built, 20, "trop peu de modèles construits pour que le test ait un sens")
        self.assertEqual(failures, [])
