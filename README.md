# Luma 0.1.9

Correctif ciblé sur Luma 0.1.8 : l'authentification utilisateur Jellyfin utilise désormais `Authorization: MediaBrowser ...` au lieu de `X-Emby-Authorization`. Le format a été validé sur le Jellyfin de Yanis par un test manuel HTTP 200. Aucune autre logique métier n'est modifiée : Spotify, choix d'album, commandes, casting, logos, séries et stockage SQLite sont conservés.

## Publication GitHub

Décompresser cette archive **à la racine** du dépôt `siivolabs/luma`, en conservant `.github/workflows/publish.yml`. Commit/push sur `main` puis vérifier l'action `Publish Luma Docker image` et l'image `ghcr.io/siivolabs/luma:0.1.9`.

## Dockge

Dans la stack **existante**, ne remplacer que le tag de l'image par `ghcr.io/siivolabs/luma:0.1.9`, puis Pull/Recreate. **Ne pas supprimer ni renommer le volume de données existant** ; conserver les variables Jellyfin et Spotify privées. Le `docker-compose.yml` fourni est un exemple complet : le nom effectif du volume dans une stack Dockge existante peut différer, donc conserver son compose actuel et changer seulement le tag.

Adresse HTTPS : `https://luma.yanisabounacer.com`. Le cookie de session est `Secure` et requiert HTTPS. Le callback Spotify n'est pas utilisé dans cette version (recherche par Client Credentials et lecteur Embed).

## Vérifications et limites

Syntaxe Python et JavaScript, routes et test simulé de connexion. Le test réel de la connexion a été effectué par Yanis directement contre Jellyfin, pas dans le conteneur 0.1.9. La non-régression complète nécessite un essai sur NAS (connexion, session, commandes, casting, recherche Spotify, lecture Edge). Garder l'image 0.1.8 disponible pour rollback.
