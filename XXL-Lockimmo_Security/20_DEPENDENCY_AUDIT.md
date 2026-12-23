# 20 — Audit des dépendances (SEC-16)

## Inventaire
| Source | Constat |
|---|---|
| `pyproject.toml` / `uv.lock` | 13 dépendances directes ; groupe dev : coverage, moto, playwright, ruff |
| `requirements.txt` | identique à l'export du verrou (vérifié hors ligne) |
| `requirements-dev.txt` | diffère du verrou : `playwright==1.66.1` et `greenlet==3.5.6` absents |
| `Dockerfile` | `python:3.12-slim-bookworm` (étiquette), `pip install` sans hachages |
| `docs/ux/verification/navigateurs/package.json` | playwright 1.62.1 (≠ 1.66.1), axe-core `^4`, pas de verrou |
| CI | job `dependencies` : pip-audit sur les deux fichiers (existant, inchangé) |

## Outils
pip-audit, osv-scanner, bandit, semgrep, trivy, syft : absents ; pas de réseau. **Aucune analyse de vulnérabilités connues faite ici** (SEC16-01, NOT VERIFIED). `npm audit` non exécuté (pas de verrou). ruff (règles S) propre sur mes fichiers.

## SBOM
`XXL-Lockimmo_Security/sbom/sbom_production.cdx.json` (CycloneDX 1.5, production, via uv, hors ligne).

## Constats
- SEC16-02 (Faible, non corrigé) : dérive de `requirements-dev.txt` ; la régénérer ajouterait playwright à la CI : décision.
- SEC16-03 (Faible, NOT VERIFIED) : `authlib` sans import dans le code applicatif ; les tests importent `joserfc`, transitive d'authlib. Ne pas retirer sans confirmation.
- SEC16-04 (Faible, documenté) : image de base et actions `@v4` non épinglées par digest/SHA.
- Aucune mise à jour effectuée : aucune version corrigée établie sans base de vulnérabilités.
