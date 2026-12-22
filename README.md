# Plateforme marketing

Outil personnel de Sam pour gérer ses dossiers marketing : un socle commun (clients, sites, comptes publicitaires, projets, rapports, tâches) et des modules qu'on active par client. Il s'utilise dans Claude et ChatGPT par l'intermédiaire d'un serveur MCP.

| Partie | État |
| --- | --- |
| Socle commun et outils MCP de base | En place |
| Connecteurs GA4 et Search Console | En place ; attend la connexion Google de Sam pour lire de vraies données |
| Module SEO (audit, mots-clés) | À venir |
| Module Campagnes (Google Ads, Meta) | À venir |
| Connexion OAuth et mise en ligne sur Cloud Run | À venir |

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

## Sécurité

Le serveur n'a pas encore de connexion. Il ne doit pas être mis en ligne avant l'ajout de la connexion Google (OAuth) de Sam. Aucun identifiant ne va dans le dépôt : en production, ils viennent du gestionnaire de secrets de Google Cloud.
