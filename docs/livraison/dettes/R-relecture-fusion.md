# Dettes issues de la relecture de l'état fusionné (ff6236d..5dca8e8)

Trois relectures indépendantes en lecture seule (sécurité, Django, qualité). Aucun constat critique. Un constat HAUT corrigé (double création de bail à l'entrée d'un locataire : verrou de ligne + revérification, test `test_a_stale_entry_never_creates_a_second_lease_when_a_concurrent_request_already_did`). Restent, non corrigés, par ordre de priorité :

| Id | Statut | Constat | Piste |
|----|--------|---------|-------|
| D-R-01 | DONE (preuve : `tests.test_l3_portail.RelationVivanteTests`, 7 tests verts ; `tests.test_l3_cycle_bail` vert) | Accès externe (locataire/propriétaire) non revérifié après émission : un colocataire sorti, un bail sorti/archivé ou réaffecté laisse le lien actif jusqu'à expiration ; `renouveler_lien` ne borne pas la validité (`md_locative/portail.py`). | Refiltrer sur la relation vivante dans `contenu` et `documents_visibles` ; révoquer à la sortie/archivage ; borner `validite`. |
| D-R-02 | TODO | État des lieux : `renseigner`, `ajouter_piece`, `ajouter_photo` lisent l'état sans verrou ; une écriture peut passer après `valider` (`md_etat_lieu/service.py`). | `atomic` + `select_for_update` sur l'EDL. |
| D-R-03 | TODO | Énumération d'adresses : message « déjà utilisée » visible, inscription par e-mail non limitée en débit ; e-mail Microsoft non vérifié testé pour la fusion. | Message identique + e-mail d'information ; `limiter("inscription")` ; tester l'existence seulement si l'e-mail est vérifié. |
| D-R-04 | TODO | Sortie du locataire : les échéances postérieures à la sortie restent dues dans la rentabilité, les relances et le portail. | Décision métier (exclure, annuler, avertir). |
| D-R-05 | DONE (preuve : `tests.test_l3_portail.LienRenouveleEtDebitTests`, 3 tests verts) | Lien du portail renouvelé affiché via `messages` (page non protégée) ; écriture de `derniere_utilisation_le` à chaque requête ; pas de limitation de débit sur le portail. | Afficher dans la réponse protégée ; écrire au plus une fois par minute ; `limiter("portail")`. |
| D-R-06 | TODO | Export relevé : bail ou période invalides répondent 503 « réessayez » au lieu de 400/404 (`views_finance.py::_releve_ou_refus`). | Séparer validation et panne. |
| D-R-07 | TODO | `lever_reserve_etat_lieux` compare un message d'erreur et peut lever une 500 si la réserve disparaît ; photo lue en mémoire avant contrôle de taille ; chaîne « brouillon » en dur. | Sous-classe d'exception, contrôle `fichier.size`, constante du modèle. |
| D-R-08 | TODO | Trois `post()` d'inscription quasi identiques ; URL du portail écrite en dur (`/XXL-IMMO/...`) deux fois. | Classe de base ; `reverse`. |
| D-R-09 | TODO | Suppression d'un bail : message trompeur pour les nouvelles relations protégées (historique, EDL, accès, entrée). | Pré-contrôle explicite. |
| D-R-10 | TODO | Limitation de débit en cache local si Redis absent (compteur par processus) ; absence de CSP ; flux d'authentification expirés jamais purgés ; `urllib` suit les redirections. | Imposer un cache partagé en production ; CSP ; purge ; opener sans redirection. |
| D-R-11 | TODO | Rentabilité chargée en Python (pas d'agrégat SQL), période non bornée, liste de baux non paginée. | `aggregate` conditionnel, borne de période. |
