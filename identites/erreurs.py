"""Erreurs de fédération : un code stable (journal), un message lisible en français (utilisateur). Jamais de jeton ni de détail technique dedans."""


class ErreurFederation(Exception):  # noqa: N818 - nom du domaine, porté par tout le code d'identité
    MESSAGES = {
        "fournisseur_indisponible": "Le service de connexion n'a pas répondu. Réessayez dans un instant ou utilisez votre mot de passe.",
        "acces_refuse": "Vous avez annulé la connexion ou le fournisseur l'a refusée. Aucun changement n'a été fait.",
        "etat_invalide": "Cette tentative de connexion est invalide ou a expiré. Recommencez depuis la page de connexion.",
        "rejeu": "Cette tentative de connexion a déjà été utilisée. Recommencez depuis la page de connexion.",
        "jeton_invalide": "La réponse du fournisseur n'a pas pu être vérifiée. Aucune connexion n'a été ouverte.",
        "email_absent": "Le fournisseur n'a pas transmis d'adresse e-mail exploitable. Utilisez une autre méthode de connexion.",
        "compte_inactif": "Ce compte est désactivé. Contactez le gérant de votre agence.",
        "inscription_fermee": "La création de compte n'est pas ouverte pour le moment.",
        "reponse_incomplete": "La réponse du fournisseur est incomplète. Recommencez depuis la page de connexion.",
        "session_differente": "Cette connexion a été démarrée depuis un autre navigateur. Recommencez depuis la page de connexion.",
        "autre_identite": "Ce n'est pas la méthode liée à votre compte : la vérification est refusée.",
    }

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

    @property
    def message(self) -> str:
        return self.MESSAGES.get(self.code, self.MESSAGES["jeton_invalide"])
