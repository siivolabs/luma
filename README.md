# Luma 0.1.10

Base intégrale Luma 0.1.9, avec connexion Spotify OAuth Authorization Code + PKCE, **dans le conteneur Docker**. Les fonctions Jellyfin, Spotify Catalog, lecteur Spotify Embed et mémorisation restent présentes.

## Préparation Spotify Developer

Enregistrer exactement `https://luma.yanisabounacer.com/callback` dans les Redirect URIs de l'application Spotify. Luma doit être accessible en HTTPS sur ce domaine. Le compte Jellyfin `JELLYFIN_USER_ID` est le seul autorisé à ouvrir une session.

## Déploiement

Publier tous les fichiers à la racine de `siivolabs/luma`, workflow `.github/workflows/publish.yml` compris. Vérifier la publication GHCR `ghcr.io/siivolabs/luma:0.1.10`. Dans la stack Dockge **existante**, ne changer que le tag image vers `0.1.10`, conserver le volume `luma-data` existant et les variables Jellyfin et Spotify. Ne jamais placer les secrets dans GitHub.

## Utilisation

Se connecter à Luma avec Jellyfin puis ouvrir l'onglet Musique et cliquer « Se connecter à Spotify ». L'autorisation Spotify redirige Edge vers `/callback`. Le serveur conserve le jeton dans SQLite, associé à la session Jellyfin. La recherche d'albums continue à utiliser Client Credentials côté serveur; le lecteur Spotify Embed est fourni par Spotify et son fonctionnement dépend des cookies/permissions du navigateur. La connexion OAuth ne garantit pas à elle seule la lecture complète dans l'Embed.

## Sécurité et limites

Le conteneur doit être servi via HTTPS, sans exposition directe publique du port 8765. Les jetons OAuth sont stockés dans SQLite sur le volume Docker, sans chiffrement applicatif : restreindre les permissions et sauvegardes du volume. Le bouton Déconnecter efface les jetons de la session; la déconnexion Jellyfin les efface aussi. Les jetons ne sont pas rafraîchis automatiquement dans cette version, une nouvelle autorisation peut être nécessaire après expiration. Les appels Spotify réels et la lecture Edge nécessitent validation sur NAS; tests locaux simulés uniquement. Conserver l'image 0.1.9 pour retour arrière.
