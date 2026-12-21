# Luma 0.1.8

Remplace FMDB par la recherche Spotify (Client Credentials), avec lecteur Spotify Embed et mémorisation du choix. Authentification Jellyfin réservée au JELLYFIN_USER_ID configuré. Les commandes, sessions, casting, informations, logos et arrière-plans sont conservés depuis 0.1.7.

## Déploiement
Copier les fichiers dans GitHub `siivolabs/luma` et publier l'image `ghcr.io/siivolabs/luma:0.1.8` via le workflow GitHub Actions. Dans Dockge conserver le volume **luma-data** et les variables Jellyfin, supprimer FMDB_API_TOKEN, ajouter SPOTIFY_CLIENT_ID et SPOTIFY_CLIENT_SECRET en secrets privés. Garder le proxy HTTPS `https://luma.yanisabounacer.com`. Le compte Jellyfin autorisé est uniquement JELLYFIN_USER_ID.

**Important :** la connexion Jellyfin utilise un cookie Secure et exige HTTPS. La recherche Spotify se fait côté serveur via Client Credentials; le lecteur Spotify Embed gère sa propre lecture dans Edge. Il n'y a pas d'OAuth Spotify utilisateur ni de callback requis pour cette version. Ne pas exposer directement le port 8765 sur Internet; HTTPS seul ne protège pas le port HTTP direct. Configurer le pare-feu/NPM en conséquence. La base SQLite existante reste intacte; les tables FMDB historiques ne sont plus utilisées.

Tests de syntaxe et tests simulés ne prouvent pas l'absence de régression sur Jellyfin réel. Sauvegarder la version 0.1.7 pour retour arrière.
