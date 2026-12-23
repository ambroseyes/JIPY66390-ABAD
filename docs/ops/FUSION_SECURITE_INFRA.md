# Note de résolution : fusion de la branche infra (`worktree-agent-a75e84aca03214e26`) avec la branche secrets (`worktree-agent-a7799ca563deb438d`)

Fusion NON exécutée (simulation `merge-tree` seulement, par le chef). Conflits annoncés et résolution proposée :

| Fichier | Conflit | Résolution |
|---|---|---|
| `src/settings.py`, ligne `ALLOWED_HOSTS` | infra : `hotes_autorises(os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1' if DEBUG else ''), DEBUG)` ; secrets : bloc `if DEBUG: … else: controles_demarrage…` | Garder le bloc **secrets** (clé, base, hôtes). En `DEBUG`, garder la liste simple ; en production, `controles_demarrage.hotes_autorises(...)`. Conserver de l'infra l'import `from src.reglages_reseau import hsts_depuis_env` (la fonction `hotes_autorises` de `reglages_reseau` devient alors inutilisée : soit la supprimer, soit faire appeler la sienne par l'autre ; les deux règles sont identiques : vide, `*` et `.*` refusés). Conserver aussi le bloc HSTS et les réglages de cookies de l'infra. |
| `scripts/ci.sh` étape 5 | secrets ajoute `DJANGO_SQLITE_PATH="$TMP/production.sqlite3"` ; infra met `DJANGO_HSTS_SECONDS=31536000` | Les deux : la ligne `DJANGO_ALLOWED_HOSTS=exemple.test DJANGO_SQLITE_PATH="$TMP/production.sqlite3" \` (identique des deux côtés) **et** `DJANGO_HSTS_SECONDS=31536000 …`. |
| `tests/test_ci_contract.py`, dictionnaire `PRODUCTION` | secrets ajoute `DJANGO_SQLITE_PATH` (même ligne) ; infra : HSTS `31536000` | Garder les deux ; l'ajout de `DJANGO_SQLITE_PATH` est identique. Garder aussi la variante `\bsecrets\.` du test du workflow (secrets). |
| `tests/test_production_settings.py` | secrets : `PROD` avec `secrets.token_urlsafe(60)` et base ; infra : HSTS `31536000` dans le cas « opted » | Pas de chevauchement attendu ; garder les deux. |
| `.github/workflows/ci.yml` | les deux ajoutent un job | Garder les deux jobs. Vérifier que le test `test_both_workflow_jobs_install_the_development_requirements` compte toujours 2 occurrences, et que `tests/test_ci_securite.py::test_only_the_typing_job_may_fail_without_blocking` reste vrai. |

## Après fusion : un seul scanner
Les deux scanners coexistent (`scripts/analyse_secrets.py` infra, `scripts/balayage_secrets.py` secrets). Pour n'en garder qu'un (celui de la branche secrets) :
1. Dans `scripts/ci_securite.sh`, fonction `analyser_secrets` : remplacer le corps par `"$PYTHON" scripts/balayage_secrets.py --tree`.
2. Supprimer `scripts/analyse_secrets.py`, `scripts/secrets_factices.txt` et les classes `DetectionDeSecretsTests` et `DetectionDesAffectationsTests` de `tests/test_ci_securite.py` (et le test `test_the_repository_itself_is_clean`) ; les tests de `tests/test_balayage_secrets.py` les remplacent.
3. Motifs que le scanner secrets doit couvrir (qualités du mien) : noms préfixés (`DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `API_TOKEN`), valeurs nues (`PASSWORD: x`, `DB_PASSWORD=x`, `export X_PASSWORD=x` dans `.sh`), valeurs courtes ou à caractères spéciaux, filtre « factice » sur la valeur seulement (mots entiers), fichiers non UTF-8 ou lourds analysés, **liste des fichiers non analysés**, fichier illisible = échec (code 2), `tests/` analysé avec liste blanche par empreinte, clés Google `AIza`, JWT, `ASIA`, PAT GitHub fins `github_pat_`.

## Après fusion : vérifications
`DJANGO_DEBUG=true python manage.py test tests.test_infra_securite tests.test_ci_securite tests.test_ci_contract tests.test_production_settings tests.test_demarrage_secrets_production` puis `sh scripts/ci_securite.sh`. Mes environnements de production de test portent un `DJANGO_SQLITE_PATH` temporaire et une clé aléatoire : ils doivent passer avec ET sans `controles_demarrage` (seul le premier cas est prouvé ici).
