# Luma 0.1.12 - UI/UX

Refonte visuelle et tactile de Luma. `app.py` est repris **octet pour octet** de la version 0.1.11 fournie. Aucune migration SQLite ni changement des endpoints. L'interface est dans `index.html` : Movie First, barre de commandes Jellyfin, casting/biographies, sélection Spotify + iframe native, informations avec synopsis visible, réglages, plein écran, déconnexion.

## Déploiement

1. Sauvegarder la stack Dockge et les données persistantes (`luma-data`) avant tout essai.
2. Publier les fichiers à la racine du dépôt `siivolabs/luma`, en conservant `.github/workflows/publish.yml`.
3. Vérifier que GitHub Actions a publié `ghcr.io/siivolabs/luma:0.1.12`.
4. Dans Dockge, changer **uniquement** le tag de l'image de `0.1.11` à `0.1.12`, puis Pull/Recreate. Garder toutes les variables et le volume existants.
5. Tester avec un film en cours de lecture sur Edge, puis revenir au tag `0.1.11` si un problème apparaît.

## Recette indispensable

- Connexion Jellyfin autorisée et refus d'un autre utilisateur.
- Session Edge sélectionnée, image et logo Jellyfin, Movie First, commandes pause/reprise, recul/avance, volume, seek.
- Casting réel, portrait conservé dans la fiche déployée, retour en un toucher.
- Informations avec synopsis direct, y compris sur films à description longue.
- Spotify : connexion OAuth, recherche des albums, choix mémorisé, iframe native, retour à la sélection, déconnexion.
- Redémarrage Docker : choix Spotify et session préservés selon le comportement de 0.1.11.
- Plein écran et tactile 1920x1080.

**Limites de validation :** tests de syntaxe et de structure hors ligne possibles ; les comportements Jellyfin/Spotify réels doivent être validés sur l'installation. Le lecteur iframe conserve ses limitations natives. Les synopsis très longs peuvent défiler *dans leur zone*, sans défilement de page.

Visual in this file was generated with Microsoft Copilot.
