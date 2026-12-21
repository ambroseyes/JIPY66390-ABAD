"""UI-06 : pied de page public et privé, réseaux sociaux configurables depuis `deploy/`.

Étant donné un déploiement, Quand l'exploitant renseigne une variable SOCIAL_*_URL dans env.example, Alors le conteneur de l'application la reçoit ;
vide par défaut : aucun profil affiché. L'assistance n'est proposée qu'à une personne connectée (la page d'aide est privée)."""
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.reseaux_sociaux import RESEAUX
from tests.juridique import cgu_publiee

DEPLOY = Path(settings.BASE_DIR) / "deploy" / "demo"


def pied(html: str) -> str:
    debut = html.index('<footer class="pied-institutionnel">')
    return html[debut:html.index("</footer>", debut)]


class ConfigurationDeploiementTests(SimpleTestCase):
    def test_the_demo_compose_passes_every_social_variable_to_the_app_with_an_empty_default(self):
        compose = (DEPLOY / "docker-compose.yml").read_text()
        for _, variable in RESEAUX:
            with self.subTest(variable):
                self.assertIn(f"{variable}: ${{{variable}:-}}", compose)

    def test_the_env_example_documents_them_empty(self):
        exemple = (DEPLOY / "env.example").read_text()
        for _, variable in RESEAUX:
            with self.subTest(variable):
                self.assertRegex(exemple, rf"(?m)^{variable}=$")


class AssistanceDuPiedTests(TestCase):
    def setUp(self):
        cgu_publiee()

    def test_the_public_footer_offers_no_support_link_that_leads_to_a_login_wall(self):
        html = self.client.get(reverse("accounts_login")).content.decode()
        self.assertNotIn(reverse("aide"), pied(html))

    def test_the_private_footer_offers_the_help_page(self):
        self.client.force_login(User.objects.create_user("aide-pied", "a@example.com", "x"))
        html = self.client.get(reverse("index_annones")).content.decode()
        self.assertIn(f'href="{reverse("aide")}"', pied(html))
