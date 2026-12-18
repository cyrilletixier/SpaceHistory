# Destinations des charges utiles héliocentriques

Le GCAT (`deepcat.tsv`, champ `Dest`) ne distingue pas les planètes : toute sonde
héliocentrique vaut `HCO`, qu'elle aille vers Mars, Vénus ou Jupiter. Pour le
classement exploration, la cible réelle vient de `data/lookups/destinations.tsv`
(une ligne par nom GCAT, colonne `Name`).

Sources (Wikipédia en anglais, texte sous CC BY-SA) :

| Fichier | Page | Récupérée |
|---|---|---|
| `wikipedia-missions-mars.wiki` | List of missions to Mars | 18 déc. 2026 (wikitext brut) |
| `wikipedia-missions-venus.wiki` | List of missions to Venus | 18 déc. 2026 (wikitext brut) |
| `wikipedia-missions-outer-planets.wiki` | List of missions to the outer planets | 18 déc. 2026 (wikitext brut) |
| — | List of missions to Mercury | consultée en texte (pas de copie brute) |

Les comètes et astéroïdes (Astéroïde, Cérès, Comète) viennent des mêmes pages,
rubriques « asteroid » et « comet ».

Localités : coefficients et Δv repris de l'onglet `regles` du tableur de référence
« Classement des nations : exploration ». Une charge absente de la table garde la
cible du GCAT (`HCO` → Soleil, `Luna` → Lune).
