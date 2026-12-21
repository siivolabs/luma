# Luma 0.1.14 - finitions UI/UX

Backend `app.py` inchangé, identique octet pour octet à la version 0.1.11 fournie.

- Pas d'ouverture de fiche quand la biographie est absente : indication discrète dans la zone de statut.
- Informations réunies dans une surface assombrie unique, synopsis immédiatement visible.
- Placeholder SVG neutre pour les portraits manquants.
- Toucher une zone vide de la surface interactive referme l'exploration et conserve les commandes.
- Aucun changement de luminosité, d'API, d'authentification ou de base de données.

## Déploiement

Publier à la racine de `siivolabs/luma`. Attendre la publication de `ghcr.io/siivolabs/luma:0.1.14` par GitHub Actions. Modifier uniquement le tag de l'image dans Dockge. Garder toutes les variables et le volume SQLite, sauvegarder avant de redéployer. Retour arrière possible avec `0.1.13`.

## Recette

Tester un acteur avec et sans biographie, un acteur sans portrait, informations d'un épisode, toucher une zone vide puis lecture/pause, carrousel horizontal, Spotify, plein écran et déconnexion. Vérifier que les touches dans l'iframe Spotify et sur les commandes ne ferment pas l'exploration.

Visual in this file was generated with Microsoft Copilot.
