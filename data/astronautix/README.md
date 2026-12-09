# Chronologies Astronautix (1957-2018)

Données brutes issues des pages de chronologie d'Astronautix :
`https://astronautix.com/1/<année>chronology.html` pour 1957 à 1999, puis
`https://astronautix.com/2/<année>chronology.html` pour 2000 à 2018.

Les fichiers gardent le contenu brut de chaque événement, sans interprétation.

## Arborescence

```
data/astronautix/
  <année>/
    <mois>/            01 à 12, d'après le titre de date de la page
    sans-mois/         date sans mois exploitable (année seule, saison, trimestre)
      news-<jour>-<compteur>.raw
  manifest.tsv         une ligne par fichier : source, titre de date, statut, remarques
```

- `<compteur>` numérote les événements d'un même jour (ou d'un même mois, ou d'une même
  année pour `sans-mois`) dans l'ordre de la page, à partir de 1.
- `<jour>` est sans zéro de tête (`news-3-1.raw`). Quand le jour est inconnu, il vaut `00`
  (`news-00-1.raw`).

## Conventions pour les dates incomplètes

| Titre sur la page                  | Dossier         | Nom de fichier        | Statut dans le manifeste |
|------------------------------------|-----------------|-----------------------|--------------------------|
| `1957 January 3`                   | `1957/01/`      | `news-3-<n>.raw`      | ok                       |
| `1957 January 3?` (incertain)      | `1957/01/`      | `news-3-<n>.raw`      | ok (le `?` est retiré)   |
| `1957 January 3-5` (plage)         | `1957/01/`      | `news-3-<n>.raw`      | à vérifier : premier jour retenu |
| `1957 January` (sans jour)         | `1957/01/`      | `news-00-<n>.raw`     | ok                       |
| `1957 Q2`, `Spring 1957`, `Summer 1957`, `During the Year` | `1957/sans-mois/` | `news-00-<n>.raw` | à vérifier : date partielle |
| `1957` seul                        | `1957/sans-mois/` | `news-00-<n>.raw`     | à vérifier : date partielle |

Le titre d'origine est toujours recopié dans `manifest.tsv` (colonne `titre_date`).

## Contenu d'un fichier .raw

- Le contenu est le bloc HTML du `<li>` de l'événement, sans modification.
- Certaines pages écrivent les lignes de lancement (`Launch Site`, `Launch Complex`,
  `Launch Vehicle`, `LV Family`) avant la liste `<ul>` d'un jour, et non dans le `<li>`.
  Elles sont alors placées au début du premier événement de cette liste, avant le
  `<li>` lui-même, une ligne par élément. Ce cas n'est pas une anomalie.
- Un `<li>` jamais refermé dans la source est signalé dans le manifeste : son contenu va
  jusqu'au titre de date suivant.

## Anomalies

`manifest.tsv` colonne `statut` :
- `ok` : date complète, rien à signaler.
- `à vérifier` : la remarque indique le cas (date partielle, plage, titre non reconnu,
  année du titre différente de celle de la page, balise non fermée).
- `orphelin` : texte présent sous un titre de date sans événement ; il n'est pas écrit en
  `.raw` et reste dans la page d'origine.

## Régénérer

```
python3 scripts/astronautix_split.py <dossier_des_pages_html> data/astronautix
```

Le script lit les fichiers `<année>chronology.html` et réécrit `data/astronautix/`.
