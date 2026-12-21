# Luma 0.1.11

Version complète dérivée de 0.1.10. Correctif Spotify `/v1/search` : `limit=10` (testé sur le NAS avec HTTP 200), trois requêtes conservées et déduplication existante. Présentation des albums en cartes : cinq par défaut, bouton « Afficher plus de résultats » (+5), clic pour sélectionner, écouter et mémoriser. Le menu « Édition » est supprimé. Le choix précédemment mémorisé reste visible même au-delà des cinq premiers.

## Publication GitHub et Dockge

Décompresser l'archive **à la racine** de `siivolabs/luma`, en incluant `.github/workflows/publish.yml`. Pousser sur `main`, attendre la réussite de GitHub Actions et vérifier `ghcr.io/siivolabs/luma:0.1.11`. Dans la stack Dockge existante, **changer uniquement le tag de l'image** vers `0.1.11`, puis Pull/Recreate. Conserver le volume SQLite et les variables Jellyfin et Spotify. Ne pas committer de secrets.

## Vérifications

Syntaxes Python/JavaScript, test simulé de recherche Spotify et de la logique des cartes. Le serveur réel, l'authentification, la lecture Edge et les commandes Jellyfin doivent être vérifiés après déploiement. Conserver l'image 0.1.10 pour retour arrière.
