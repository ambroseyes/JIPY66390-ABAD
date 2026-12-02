"""Socle commun des tests du moteur d'autonomie : registres isolés, agences, utilisateurs, horloge fixe."""
import datetime

from django.contrib.auth.models import User
from django.test import TestCase

from core import autonomie, declencheurs, evenements
from core.autonomie import ActionDef, Niveau, Risque, enregistrer_action
from core.models import Membre, Organisation, Role

MAINTENANT = datetime.datetime(2026, 12, 1, 9, 0, tzinfo=datetime.timezone.utc)


def utilisateur(nom, role, agence):
    user = User.objects.create_user(nom, f"{nom}@x.fr")
    Membre.objects.filter(user=user).update(role=role, organisation=agence)
    return user


class BaseAutonomie(TestCase):
    maintenant = MAINTENANT

    def setUp(self):
        self.addCleanup(autonomie.reinitialiser_actions, autonomie.actions_actuelles())
        self.addCleanup(declencheurs.reinitialiser_declencheurs, declencheurs.declencheurs_actuels())
        self.addCleanup(evenements.reinitialiser_abonnes, evenements.abonnes_actuels())
        autonomie.reinitialiser_actions({})
        declencheurs.reinitialiser_declencheurs({})
        evenements.reinitialiser_abonnes({})
        self.agence = Organisation.objects.create(nom="Agence A")
        self.autre_agence = Organisation.objects.create(nom="Agence B")
        self.gerant = utilisateur("gerant", Role.GERANT, self.agence)
        self.collab = utilisateur("collab", Role.COLLABORATEUR, self.agence)
        self.lecteur = utilisateur("lecteur", Role.LECTURE_SEULE, self.agence)
        self.etranger = utilisateur("etranger", Role.GERANT, self.autre_agence)
        self.appels = []

    def action(self, code="demo.agir", *, risque=None, niveau=Niveau.SEMI_AUTOMATIQUE, handler="defaut", verifier=None, **champs):
        if handler == "defaut":
            handler = lambda tache: self.appels.append(tache.pk)  # noqa: E731 - gestionnaire de test minimal
        definition = ActionDef(code=code, libelle=code, risque=risque or Risque(), niveau_defaut=niveau, handler=handler,
                               verifier=verifier, **champs)
        enregistrer_action(definition)
        return definition
