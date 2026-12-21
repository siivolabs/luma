# Luma 0.1.13 - corrections UI/UX

Backend `app.py` **strictement identique** à la 0.1.11/0.1.12 fournie. Aucune migration ni modification des API.

- Lecture/pause : bouton unique envoyant `Play` ou `Pause` selon `PlayState.IsPaused`, sans `Toggle`.
- Volume : moins, muet et plus directement dans le dock. Le client Jellyfin Web peut ne pas exécuter certaines commandes même lorsque le serveur accepte la requête.
- Casting : carrousel à défilement natif continu, sans sauts par groupes; portrait et biographie contenus dans une même carte de hauteur fixe. Les biographies très longues sont limitées visuellement à l'espace disponible.
- Logo : largeur et hauteur maximales réduites, marge augmentée.
- Musique : icône absente hors des films, fermeture automatique de la rubrique lors du passage à un épisode.
- Changement de film/arrêt : remise à zéro des états visuels.
- Aucune modification des niveaux de luminance ou de saturation.

## Déploiement

Publier à la racine de `siivolabs/luma`, attendre GitHub Actions et utiliser `ghcr.io/siivolabs/luma:0.1.13` dans Dockge. Conserver les variables et le volume SQLite; sauvegarder avant de recréer le conteneur. Retour arrière possible avec `0.1.12`.

## Vérification en conditions réelles

Tester lecture/pause, volume ±/muet, seek, connexion Spotify, sélection et iframe, casting long, défilement tactile, épisode, fin de lecture, logo. Un message « Commande envoyée » confirme seulement l'acceptation HTTP, pas l'exécution côté client Jellyfin.

Visual in this file was generated with Microsoft Copilot.
