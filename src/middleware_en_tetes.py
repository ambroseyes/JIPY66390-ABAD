"""SEC-04 / SEC-05 : Permissions-Policy, CSP en rapport seul, et Cache-Control: no-store sur les pages à jeton ou de session."""
from django.conf import settings

PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=()"
# Inventaire des gabarits : scripts et feuilles de style locaux, polices locales, images locales ou data:, aucun appel réseau tiers.
# 'unsafe-inline' côté style seulement (attributs style= et deux balises <style> des pages d'erreur). Aucune politique bloquante.
CSP_REPORT_ONLY = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                   "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
PAGES_D_ACCES = frozenset({"accounts_login", "accounts_register_index", "accounts_register_particulier", "accounts_register_pro",
                           "accounts_register_entrep", "password_reset", "password_reset_done", "password_reset_confirm",
                           "password_reset_complete", "identites_inscription", "comptes_rejoindre"})


class EnTetesSecuriteMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        reponse = self.get_response(request)
        reponse.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        reponse.headers.setdefault("Content-Security-Policy-Report-Only", CSP_REPORT_ONLY)
        if self._doit_etre_non_mise_en_cache(request, reponse):
            reponse.headers["Cache-Control"] = "no-store, private"
            reponse.headers["Pragma"] = "no-cache"
        return reponse

    @staticmethod
    def _doit_etre_non_mise_en_cache(request, reponse) -> bool:
        if "Cache-Control" in reponse.headers or request.path.startswith(settings.STATIC_URL):
            return False
        if not reponse.headers.get("Content-Type", "").startswith("text/html"):
            return False
        if reponse.headers.get("Content-Disposition", "").startswith("attachment"):
            return False
        correspondance = getattr(request, "resolver_match", None)
        if correspondance is not None and correspondance.url_name in PAGES_D_ACCES:
            return True
        utilisateur = getattr(request, "user", None)
        return bool(utilisateur is not None and utilisateur.is_authenticated)
