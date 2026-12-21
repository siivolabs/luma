# Luma 0.1.6

Compagnon local Jellyfin, publication GHCR par GitHub Actions et déploiement Dockge.

## Modifications
- Logo Jellyfin (si disponible), fond de série/épisode via image de série, plein écran.
- Nom/version en pied de page, détails structurés, silhouette de remplacement des acteurs.
- Nettoyage de l'affichage lorsque la lecture est arrêtée (pas lorsqu'elle est en pause).
- Suppression des sélecteurs audio et sous-titres.
- Recherche FMDB sur titre original et titre local, correspondance stricte avec titre/année de production. Accept JSON:API conservé.

## Déploiement
Copier les fichiers à la racine du dépôt GitHub `siivolabs/luma`, conserver le dossier caché `.github/workflows`. Un push sur `main` construit `ghcr.io/siivolabs/luma:0.1.6` et `latest`.
Dans Dockge, utiliser l'image `ghcr.io/siivolabs/luma:0.1.6`, conserver les variables Jellyfin et `FMDB_API_TOKEN`, puis **pull** et recréer le conteneur. Conserver le volume `luma-data`.

## Limites
- L'API FMDB peut ne pas posséder la BO d'un film; aucune association approximative n'est forcée. Les épisodes n'ont pas de recherche de piste spécifique.
- Le logo et les fonds dépendent des images réellement présentes dans Jellyfin.
- Les commandes de lecture et la chaîne FMDB doivent être testées avec le serveur réel.
- Port 8765 sans authentification: LAN uniquement.
