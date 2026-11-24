"""scripts/healthcheck.py (HEALTHCHECK du conteneur) : son `except` large est éprouvé, pas seulement commenté."""
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "healthcheck.py"


class _Server:
    """Petit serveur local qui répond ce qu'on lui dit et note l'en-tête Host reçu."""

    def __init__(self, status):
        seen = self.seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.headers.get("Host"))
                self.send_response(status)
                self.end_headers()

            def log_message(self, *args):  # silence
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


def run_check(port, allowed_hosts="exemple.fr"):
    env = {"PATH": os.environ.get("PATH", ""), "PORT": str(port), "DJANGO_ALLOWED_HOSTS": allowed_hosts}
    return subprocess.run([sys.executable, str(SCRIPT)], env=env, capture_output=True, text=True, timeout=30)  # noqa: S603 - arguments internes fixes, sans shell


class HealthcheckScriptTests(unittest.TestCase):
    def test_a_healthy_application_gives_exit_code_0(self):
        with _Server(200) as server:
            self.assertEqual(run_check(server.port).returncode, 0)

    def test_an_unhealthy_answer_gives_exit_code_1(self):
        for status in (500, 503, 404, 301):
            with self.subTest(status=status), _Server(status) as server:
                done = run_check(server.port)
                self.assertEqual(done.returncode, 1)
                # Un plantage non géré donnerait aussi le code 1 : seule l'absence de trace prouve que l'erreur est traitée.
                self.assertNotIn("Traceback", done.stderr)

    def test_nothing_listening_gives_exit_code_1_without_a_traceback(self):
        with _Server(200) as server:
            free_port = server.port
        done = run_check(free_port)  # le serveur est arrêté : le port est fermé
        self.assertEqual(done.returncode, 1)
        self.assertNotIn("Traceback", done.stderr)

    def test_the_host_header_is_the_first_allowed_host(self):
        for allowed, expected in (("exemple.fr,autre.fr", "exemple.fr"), (".exemple.fr", "exemple.fr"),
                                  ("*", "localhost"), ("", "localhost")):
            with self.subTest(allowed=allowed), _Server(200) as server:
                run_check(server.port, allowed)
                self.assertEqual(server.seen, [expected])


class HealthcheckInputValidationTests(unittest.TestCase):
    def test_a_malformed_port_never_sends_a_request(self):
        """PORT sert à construire l'URL : une valeur qui change le chemin ou la requête ne doit rien envoyer du tout."""
        with _Server(200) as server:
            for suffix in ("/../x", "?x=1", "#fragment", " 0", "abc"):
                with self.subTest(port_suffix=suffix):
                    done = run_check(f"{server.port}{suffix}")
                    self.assertEqual(done.returncode, 1)
                    self.assertNotIn("Traceback", done.stderr)
            self.assertEqual(server.seen, [], "une requête est partie malgré un PORT invalide")

    def test_out_of_range_or_empty_ports_are_refused(self):
        for port in ("", "0", "-1", "65536", "99999999"):
            with self.subTest(port=port):
                done = run_check(port)
                self.assertEqual(done.returncode, 1)
                self.assertNotIn("Traceback", done.stderr)
