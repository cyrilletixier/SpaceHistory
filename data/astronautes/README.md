# Équipages des vols habités

Source : Jonathan C. McDowell, *Jonathan's Space Report*, liste des voyageurs de l'espace
(« Human Spaceflight »), <https://planet4589.org/space/astro/>.

Fichiers (copies brutes, telles que publiées) :

| Fichier | URL source | Usage dans ce dépôt |
|---|---|---|
| `rides.tsv` | `…/astro/tsv/rides.tsv` | un vol par personne : nom, rôle, employeur. Relié au vol par `HSFID` |
| `missions.tsv` | `…/astro/tsv/missions.tsv` | un vol habité : `Desig` (= `Launch_Tag` du GCAT, ou date `LDate`), `Ship`, `HSFID` |

Le build (`scripts/sitebuild/crew.py`) relie chaque vol du GCAT à son équipage :
d'abord par `Desig` = `Launch_Tag`, à défaut par date de lancement exacte (`LDate` =
`Launch_Date`). Les vols suborbitaux (X-15, Mercure non orbitaux) ne figurent pas dans le
journal orbital du GCAT : ils ne sont pas rattachés.

Les TSV sont mis à jour à la main : relancer le téléchargement ci-dessus, puis
vérifier que le build passe.
