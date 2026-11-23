"""Contexte de template propre à chaque requête.

Une classe de vue Django est instanciée à chaque requête, mais un attribut de classe
`context = dict()` serait partagé entre toutes les requêtes (donc entre utilisateurs).
Cette propriété renvoie un dictionnaire créé pour l'instance en cours.
"""

request_context = property(lambda self: self.__dict__.setdefault("_request_context", {}))
