# Architecture de SpaceHistory

Document de référence de l'architecture du dépôt. Chaque élément est décrit une fois, dans la
section qui correspond à son rôle.

## Vue d'ensemble

- `data/gcat/` : données brutes du GCAT, copiées telles que publiées (source unique).
- `data/lookups/` : tables de correspondance (pays, propriétaires, destinations).
- `data/manuel/` : saisies manuelles, versionnées pour être réimportées (voir `data/manuel/README.md`).
- `scripts/build_site.py` et `scripts/sitebuild/` : calcul et génération du site pré-calculé.
- `scripts/vols_habites.py` : classement des nations sur les vols habités, à partir de `data/manuel/`.

## Principes

- Tout est recalculé à partir des données brutes et des saisies : aucune correction ponctuelle.
- Une saisie modifiée à la main doit pouvoir être exportée et réimportée.

## Éléments

### Vols habités (`scripts/vols_habites.py`)

- Entrée : `data/manuel/vols-habites.tsv` (import de la feuille de calcul, onglet DATA).
- Calcul : points = produit des six coefficients ; décote de 0,95 par année au-delà d'un an,
  depuis le 24/08/2020 (onglet Flow de la feuille). La décote ne s'applique qu'au classement annuel.
- Sorties : `build/vols-habites/classement-nations-vols-habites.csv`, avec deux vues :
  `annee` (points décotés, par année) et `olympiade` (points bruts, par bloc de 4 ans).
- Tous les vols entrent au classement, avec ou sans équipage (c'est un classement du matériel de vol).
- Contrôles : écarts avec `points_feuille` et `decote_feuille`, affichés à chaque exécution.
- Non branché sur le site pour l'instant.
