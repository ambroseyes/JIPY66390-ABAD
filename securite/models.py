"""Second facteur TOTP (RFC 6238) : un appareil par compte et ses codes de secours. Aucun secret en clair en base."""
from django.conf import settings
from django.db import models


class AppareilTotp(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="appareil_totp")
    secret_chiffre = models.TextField(editable=False)      # chiffré (Fernet) : jamais le secret en clair, jamais journalisé
    confirme = models.BooleanField(default=False)          # faux tant que le premier code valide n'a pas été saisi
    dernier_pas = models.BigIntegerField(null=True, blank=True, editable=False)   # anti-rejeu : un pas de 30 s ne sert qu'une fois
    cree_le = models.DateTimeField(auto_now_add=True)
    confirme_le = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"TOTP de l'utilisateur {self.user_id} ({'confirmé' if self.confirme else 'en attente'})"


class CodeSecours(models.Model):
    """Code de secours à usage unique, stocké sous forme d'empreinte à clé (HMAC) : le code lui-même n'est montré qu'une fois."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="codes_secours_mfa")
    empreinte = models.CharField(max_length=64, unique=True, editable=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    utilise_le = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Code de secours {self.pk} ({'utilisé' if self.utilise_le else 'disponible'})"


class CompteurEchecs(models.Model):
    """Plafond d'essais en base (survit au redémarrage, partagé entre processus) : une ligne par (nom de plafond, compte)."""
    nom = models.CharField(max_length=20)
    user_id = models.PositiveBigIntegerField()
    nombre = models.PositiveIntegerField(default=0)
    expire_le = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["nom", "user_id"], name="securite_un_compteur_par_plafond_et_compte")]
