-- Droits du rôle d'exécution de l'application sur PostgreSQL (docs/ops/POSTGRESQL.md).
--
-- Deux rôles : le PROPRIÉTAIRE migre le schéma (Django `migrate`) ; le rôle d'EXÉCUTION sert l'application et
-- n'a, sur la piste d'audit, que SELECT et INSERT. Même si quelqu'un supprimait les déclencheurs d'ajout seul,
-- ce rôle ne pourrait toujours ni modifier ni effacer un événement.
--
-- À exécuter en propriétaire de la base, APRÈS chaque `migrate` (les tables créées par une migration ne sont pas
-- accessibles automatiquement au rôle d'exécution) :
--
--   psql "$URL_PROPRIETAIRE" -v ON_ERROR_STOP=1 -v app_role=abad_run -v db=abad -f scripts/postgresql_roles.sql
--
-- Le rôle d'exécution doit exister (CREATE ROLE ... LOGIN PASSWORD ...) ; son mot de passe ne figure jamais ici.

GRANT CONNECT ON DATABASE :"db" TO :"app_role";
GRANT USAGE ON SCHEMA public TO :"app_role";
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO :"app_role";
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO :"app_role";

-- Piste d'audit en ajout seul : on retire ce que l'application n'a pas à faire.
REVOKE UPDATE, DELETE, TRUNCATE ON audit_auditevent FROM :"app_role";
