# Luma 0.1.7

Compagnon Jellyfin local. Version centrée sur la fiabilité musicale des **films**.

## Nouveautés
- Films : recherche des productions FMDB via titres original/localisé et variantes de ponctuation, confirmation IMDb, puis TMDB; secours titre normalisé + année **seulement en l'absence d'identifiants externes**.
- Albums récupérés via `filter[production]`, pagination, éditions officielles classées avant concerts et compilations. Seules les pistes de l'édition choisie sont chargées; autres éditions à la demande.
- Requêtes FMDB espacées d'au moins 220 ms, plafonds prudents de 240/min et 4000/h dans ce processus, prise en compte de `Retry-After` HTTP 429, 3 tentatives au maximum. Les quotas sont partagés au niveau du compte FMDB: éviter plusieurs instances et les requêtes manuelles simultanées.
- Cache SQLite : albums et pistes pendant 30 jours, repli sur cache précédent en cas d'erreur réseau. Ancien cache 0.1.6 non réutilisé pour la recherche de production.
- Présentation : logo du film/série si disponible, titre texte de l'épisode, pas d'affiche ni de miniature; conservation du plein écran, du casting, des commandes et de l'effacement à l'arrêt.
- Recherche musicale des épisodes **non incluse** dans cette version.

## Déploiement
Copier les fichiers à la racine de `siivolabs/luma` (y compris `.github/workflows/publish.yml`) puis pousser sur `main`. GitHub Actions publie `ghcr.io/siivolabs/luma:0.1.7` et `latest`.

Dans Dockge, utiliser l'image `ghcr.io/siivolabs/luma:0.1.7`, conserver les variables Jellyfin et `FMDB_API_TOKEN` dans l'environnement privé, **pull** puis recréer le conteneur. Conserver le volume `luma-data` pour le cache.

## Validation
`python -m unittest discover -s tests -v` (avec les dépendances installées) et `node --check` sur le JS extrait d'index.html.

## Limites
- API FMDB en bêta; les filtres, les champs et les quotas peuvent changer. Le classement des albums est heuristique et non une garantie d'officialité.
- Identification validée en réel sur Spider-Man, Interstellar et Inception lors des tests manuels précédents; **cette version 0.1.7 n'a pas encore été testée contre ton serveur**.
- L'application n'a pas d'authentification; exposer le port 8765 sur le LAN uniquement.
