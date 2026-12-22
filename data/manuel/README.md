# Saisies manuelles

Données saisies à la main, hors GCAT. Elles sont versionnées ici pour pouvoir être
réimportées et retraitées à l'identique (pas de correction ponctuelle de donnée : on
modifie la saisie, puis on relance le calcul).

## `vols-habites.tsv`

Source : feuille « Classement des nations : vol habité - Materiel »
<https://docs.google.com/spreadsheets/d/14-HBLoGZ0yMEonZlzUBsNGi5CyTSMjcBQqkCzt5BLBs/edit>,
onglet **DATA**, lignes 3 à 593 (une ligne par véhicule et par vol ; `ligne_feuille` donne le
numéro de ligne d'origine).

| Colonne | Sens |
|---|---|
| `mission`, `debut`, `fin`, `vaisseau`, `organisation`, `destination` | saisies de la feuille (`destination` : S, O, OL, L, M) |
| `equipage`, `masse_t`, `volume_m3`, `mort` | saisies de la feuille (`mort` : 1, ou -1 si des personnes sont mortes) |
| `pts_destination`, `coef_equipage`, `coef_duree`, `coef_mort`, `coef_volume`, `coef_masse` | coefficients de la feuille, colonnes P à U (valeurs, pas formules) |
| `points_feuille`, `decote_feuille` | résultats de la feuille, servent uniquement de contrôle |

Le produit des six coefficients donne `points_feuille` (écart max < 1e-6 sur les 591 lignes).
Les coefficients de durée, de masse et d'équipage n'ont pas tous la même forme dans la feuille
(log10 sur certaines lignes, ln sur d'autres) : c'est pourquoi on importe les coefficients
tels quels plutôt que de les recalculer à partir de `equipage`, `masse_t` et `volume_m3`.

Les lignes de propulsion automatique (Progress, Cygnus, ATV, HTV, Dragon cargo) figurent aussi,
avec `equipage` = 0. Elles sont comptées : le classement porte sur le matériel de vol.

Pour corriger une valeur : modifier la ligne du TSV, puis relancer
`python3 scripts/vols_habites.py`. Ne pas patcher le CSV de sortie.

Calcul et règles : `scripts/vols_habites.py`.
