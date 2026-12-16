# XXL-LOCKIMMO — Guide de validation et d'intégration

Exploitant déclaré : XXL-WebTechnologies SAS (France). Modèle : abonnement SaaS. Clientèle : B2B et B2C. Version de rédaction : 1.0, 5 décembre 2026.

## Statut du dossier
Les cinq documents contiennent des clauses originales proposées, non des informations fictives sur la société. Ce sont des projets contractuels avancés, pas des documents validés ni publiables en l'état. L'identité et la forme juridique ont été communiquées par le demandeur ; l'immatriculation n'a pas été confirmée. Les obligations de sécurité, réversibilité et traitement énoncées constituent des engagements à vérifier avant adoption, non des attestations de fonctionnalités déjà déployées. Les mentions [À COMPLÉTER], [À VÉRIFIER] et les notes rédactionnelles doivent être résolues ou retirées après validation. Faire relire par un juriste français et le référent RGPD. Vérifier les droits sur le nom XXL-LOCKIMMO ; aucun lien avec une société homonyme n'est établi.

## 1. Pièces et décisions manquantes
- Justificatif RNE/Kbis : dénomination, SIREN, RCS, ville, siège, capital, SIRET, TVA si applicable et identité du directeur de publication.
- Coordonnées de contact : téléphone, adresse postale, e-mail général, support, rétractation, réclamations, confidentialité, incidents ; domaine officiel.
- Médiateur de la consommation référencé : adhésion effective, nom, adresse et URL. Ne pas attribuer un médiateur au hasard.
- Fiches tarifaires : prix, taxes, devise, périodicité, engagement, reconduction, préavis, essai, paiement, escompte B2B, délai de fourniture, assistance, compatibilité, limites et SLA éventuels. La rédaction propose le taux légal supplétif de pénalités B2B et les 40 euros réglementaires ; faire valider les modalités commerciales.
- Garantie légale : intégrer le texte réglementaire de l'annexe D.211-4 dans un véritable encadré, avec les durées réelles de chaque offre. Si un service ponctuel distinct est vendu, vérifier l'application de D.211-3. Le résumé dans les CGV n'est pas un substitut au modèle obligatoire.
- Hébergeur, adresse, téléphone, pays et centres de données, sauvegardes, prestataires effectifs et lieux d'accès, éventuels transferts hors EEE, mécanismes juridiques et analyses de transfert.
- Cartographie RGPD et durées de conservation, mesures de sécurité effectivement déployées, inventaire cookies/stockage local, décisions automatisées éventuelles, contact DPO si désigné et évaluation de la nécessité d'en désigner un.
- Réversibilité : liste précise des catégories exportables, données internes exclues et motifs légitimes, formats, interfaces, assistance, délais, frais de sortie autorisés et purge ; vérifier le champ d'application du chapitre VI du Data Act, qui peut couvrir les SaaS.
- Profils sociaux officiels : uniquement après validation. Ils ne conditionnent pas à eux seuls la validité des contrats.

## 2. Exigences d'intégration
Les routes ci-dessous sont proposées, non constatées dans le code : /legal/terms, /legal/sales, /legal/notice, /legal/privacy, /legal/dpa. Adapter à l'architecture existante. Rendre les mentions légales, CGU, CGV et confidentialité accessibles avant inscription et depuis le pied de page. Rendre le DPA disponible avant engagement et dans l'espace contractuel des Clients concernés. Les annexes de sécurité détaillées peuvent être communiquées de manière contrôlée sans exposer des informations sensibles sur l'infrastructure.

- Versionner les documents, dates de publication/effet et empreintes de contenu ; conserver les versions acceptées et l'identité de la personne habilitée. Ne pas modifier en place un document contractuel publié.
- Inscription : acceptation explicite des CGU, information distincte de la politique de confidentialité. Ne pas utiliser l'acceptation de cette politique comme consentement global. Prévoir les choix marketing et traceurs séparément et décochés par défaut lorsque le consentement est requis.
- Commande : permettre de vérifier et corriger la commande ; présenter le prix total et les échéances ; bouton indiquant clairement l'obligation de paiement ; acceptation explicite des CGV et DPA selon le rôle réel ; confirmation par e-mail ou autre support durable avec conditions acceptées et formulaire de rétractation.
- Rétractation : fonctionnalité facilement accessible pendant le délai légal, identification de la commande, confirmation explicite, accusé sur support durable horodaté avec le contenu. Pour un démarrage immédiat demandé par un consommateur, recueillir séparément la demande expresse et afficher les effets du prorata légal. Ne pas assimiler un abonnement continu à un service intégralement exécuté lors de l'activation.
- Résiliation : chemin identifiable, gratuit, récapitulatif et confirmation ; notification de réception et date de fin. Automatiser les rappels de reconduction selon L.215-1 lorsque applicable. Ne pas confondre résiliation et rétractation.
- Conformité numérique : canal de réclamation, suivi des défauts, mises à jour nécessaires, réparation/réduction/résolution et remboursement selon le régime applicable.
- Données : droits, export, contrôle des accès, procédures de suppression et sauvegarde, registre des sous-traitants, circuit d'alerte de violation et conservation des preuves. Les contrôles doivent être appliqués côté serveur.
- Cookies : inventorier chaque traceur et bloquer les non exemptés jusqu'au consentement ; refus aussi simple que l'acceptation, retrait possible.
- Contrôler les champs [À COMPLÉTER] et les notes de rédaction dans le pipeline de publication. Le déploiement public et les ventes B2C doivent être bloqués tant que les prérequis obligatoires ne sont pas validés.

## 3. Sources officielles de vérification
Consultées pour la rédaction du 5 décembre 2026 ; contrôler leur version en vigueur à la date d'entrée en vigueur du dossier.

- Mentions obligatoires : https://entreprendre.service-public.gouv.fr/vosdroits/F37351
- Commerce électronique et résiliation : https://entreprendre.service-public.gouv.fr/vosdroits/F23455
- CGV B2B/B2C : https://entreprendre.service-public.gouv.fr/vosdroits/F33527
- Médiation : https://entreprendre.service-public.gouv.fr/vosdroits/F33338
- Rétractation (L.221-18 à L.221-28) : https://www.legifrance.gouv.fr/affichCode.do?cidTexte=LEGITEXT000006069565&idSectionTA=LEGISCTA000032226844
- Fonctionnalité de rétractation depuis le 19 juin 2026 (L.221-21) : https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000053310520
- Garantie services numériques : https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000044132946
- Encadré légal D.211-4 : https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000045981112
- Modèle exact de l'encadré : https://www.legifrance.gouv.fr/loda/article_lc/LEGIARTI000045981322/2026-07-07
- Reconduction L.215-1 : https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046194176/2026-05-04
- Résiliation L.215-1-1 : https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046190107/2025-03-22
- Retards B2B : https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000038414392/2026-07-01 et https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000043197457
- RGPD : https://eur-lex.europa.eu/eli/reg/2016/679/oj/fra
- DPA article 28 : https://www.cnil.fr/fr/reglement-europeen-protection-donnees/chapitre4
- Qualification des acteurs : https://www.cnil.fr/fr/rgpd-comment-bien-identifier-son-role
- Information des personnes : https://www.cnil.fr/fr/conformite-rgpd-information-des-personnes-et-transparence
- Transferts : https://www.cnil.fr/fr/les-outils-de-la-conformite/transferer-des-donnees-hors-de-lue
- Cookies : https://www.cnil.fr/fr/cookies-et-autres-traceurs/regles/cookies/FAQ
- Prospection : https://www.cnil.fr/fr/la-prospection-commerciale-par-courrier-electronique-sms-mms-et-automate-dappel
- Conservation commerciale : https://www.cnil.fr/fr/questions-reponses-sur-les-referentiels-relatifs-la-gestion-des-activites-commerciales-et-des
- Data Act : https://eur-lex.europa.eu/legal-content/FR/ALL/?uri=CELEX%3A32023R2854
- Vérification de l'entreprise : https://annuaire-entreprises.data.gouv.fr/
