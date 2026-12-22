# Plateforme marketing

Outil personnel de Sam pour gérer ses dossiers marketing : un socle commun (clients, sites, comptes publicitaires, projets, rapports, tâches) et des modules qu'on active par client. Il s'utilise dans Claude et ChatGPT par l'intermédiaire d'un serveur MCP.

| Partie | État |
| --- | --- |
| Socle commun et outils MCP de base | En place |
| Connecteurs GA4 et Search Console | En place ; attend la connexion Google de Sam pour lire de vraies données |
| Module SEO (audit, mots-clés) | À venir |
| Module Campagnes (Google Ads, Meta) | À venir |
| Connexion sécurisée (OAuth déléguée à Google) | En place |
| Mise en ligne sur Cloud Run | À faire par Sam (guide) |

## Outils MCP disponibles

| Outil | Rôle |
| --- | --- |
| `lister_clients` | Clients actifs, modules et sites |
| `fiche_client` | Sites, comptes pub, projets et tâches ouvertes d'un client |
| `creer_client`, `ajouter_site`, `creer_projet` | Créer les fiches |
| `ajouter_tache`, `lister_taches`, `changer_statut_tache` | Tâches, triées par priorité : urgent, gain rapide, chantier, finition |
| `configurer_site_google` | Relie un site à sa propriété GA4 et à sa propriété Search Console |
| `trafic_site` | Trafic GA4 par canal : sessions, utilisateurs, engagement, conversions, revenus |
| `recherche_organique` | Search Console : clics, impressions, CTR et position, par requête, page, pays ou appareil |

## Développer en local

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
plateforme-donnees-depart   # crée Fierpapa et Freelance dans plateforme.db
plateforme-serveur          # serveur MCP sur http://127.0.0.1:8080/mcp
```

La base est SQLite en local. En production, `PLATEFORME_URL_BASE_DONNEES` pointe vers PostgreSQL chez Neon (`postgresql+psycopg://...`).

## Connexion Google

GA4 et Search Console refusent les comptes de service : l'outil lit les données avec la connexion Google de Sam (OAuth, application « Outil marketing de Sam » publiée dans le projet `outil-marketing-sam`). Il lui faut trois réglages, fournis par le gestionnaire de secrets en production : `PLATEFORME_GOOGLE_CLIENT_ID`, `PLATEFORME_GOOGLE_CLIENT_SECRET` et `PLATEFORME_GOOGLE_JETON_ACTUALISATION`. Sans eux, les outils GA4 et Search Console répondent que la connexion n'est pas encore configurée.

## Connexion sécurisée

Le serveur est son propre serveur d'autorisation OAuth pour Claude et ChatGPT (inscription dynamique, PKCE) et délègue la connexion à Google. Seul le compte de `PLATEFORME_COURRIEL_AUTORISE` est accepté. La même connexion fournit le jeton Google qui sert à lire GA4 et Search Console ; il est gardé chiffré dans la base. Les codes et jetons de l'outil ne sont stockés que sous forme d'empreinte.

Sans `PLATEFORME_URL_PUBLIQUE`, il n'y a pas de connexion : le serveur refuse alors de démarrer ailleurs que sur 127.0.0.1.

## Production (Cloud Run)

| Variable | Valeur | Source |
| --- | --- | --- |
| `PLATEFORME_HOTE` | `0.0.0.0` | Dockerfile |
| `PLATEFORME_URL_PUBLIQUE` | `https://plateforme-marketing-283812433611.northamerica-northeast1.run.app` | Variable |
| `PLATEFORME_COURRIEL_AUTORISE` | Le courriel Google de Sam | Variable |
| `PLATEFORME_GOOGLE_CLIENT_ID` | ID du client OAuth « outil-marketing-web » | Variable |
| `PLATEFORME_GOOGLE_CLIENT_SECRET` | Secret du client OAuth | Secret Manager `google-client-secret` |
| `PLATEFORME_URL_BASE_DONNEES` | Chaîne de connexion Neon | Secret Manager `url-base-donnees` |

Aucun identifiant ne va dans le dépôt.
