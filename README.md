# SpaceHistory

Exploration et classements sur l'histoire spatiale, à partir d'une source unique :
le **General Catalog of Artificial Space Objects (GCAT)** de Jonathan McDowell.

Site publié : **<https://cyrilletixier.github.io/SpaceHistory/>**

Le dépôt remplit trois rôles :

1. **entrepôt de données brutes** — `data/gcat/` contient les fichiers TSV du GCAT, tels que publiés,
   resynchronisés automatiquement chaque semaine ;
2. **code de calcul** — `scripts/build_site.py` (et ses modules `scripts/sitebuild/`) agrège les TSV et produit les classements ;
3. **site statique pré-calculé** (GitHub Pages) — un simple tas de fichiers HTML servis par le CDN
   de GitHub, sans serveur applicatif.

## Principe : tout est pré-calculé au build

Le navigateur n'agrège plus rien. `scripts/build_site.py` lit `data/gcat/launchlog.tsv`,
regroupe les objets par `Launch_Tag`, calcule les classements et écrit des pages **finies**
dans `_site/`. Le seul calcul côté client est le filtrage des deux explorateurs, qui
travaillent sur des JSON allégés : une entrée par lancement (20 champs au lieu de 20 colonnes
brutes) et une entrée par charge utile.

Conséquences directes :

- une visite ne télécharge plus les 5,3 Mo du journal brut (ni les 19,3 Mo de `satcat.tsv`) ;
- chaque classement a une **URL propre**, un `<title>` et une description — donc indexable et citable ;
- le header et le footer existent une seule fois, dans `templates/layout.html` ;
- l'artefact publié ne contient que du HTML, du CSS, du JS et des JSON dérivés.

## Le site

| Page | Contenu |
|---|---|
| `index.html` | présentation, état de la base, repères, méthode |
| `launches.html` | explorateur : toutes les tentatives orbitales depuis 1957, filtrables par vol habité |
| `charges-utiles.html` | onglet « Charges utiles » de la section Data : catalogue des charges utiles, filtrable par vol (`?vol=`), par statut et par équipage |
| `donnees/index.html` | section **Data** : index des annuaires |
| `donnees/pays.html` | tous les pays de l'engin porteur (`LVState`), ordre alphabétique |
| `donnees/organisations.html` | toutes les agences et opérateurs (`Agency`) |
| `donnees/familles.html` | toutes les familles de lanceurs (`LV_Family`, via `lv.tsv`) |
| `donnees/lanceurs.html` | toutes les versions de lanceurs (`LV_Type`) |
| `classements/index.html` | section **Classements** : index des classements |
| `classements/lanceurs.html` | top 100 des lanceurs par lancements réussis (puis taux de réussite) |
| `classements/{pays,agences,familles,sites,decennies,annees}.html` | anciennes URL, redirigées |
| `lanceurs/fusee-<slug>.html` | page d'un lanceur : caractéristiques dérivées et liste de ses tirs |
| `agences/agence-<slug>.html` | page d'une agence : caractéristiques dérivées et tableau de ses lanceurs |
| `sites/site-<slug>.html` | page d'un site : caractéristiques dérivées et liste de ses tirs |
| `pays/pays-<slug>.html` | page d'un pays : caractéristiques dérivées et liste de ses tirs |
| `familles/famille-<slug>.html` | page d'une famille : caractéristiques dérivées et tableau de ses variantes |
| `objets.html` | objets mis en orbite par décennie et par propriétaire |
| `sitemap.xml`, `robots.txt` | générés au build |

### Construire le site en local

```bash
python3 -m pip install -r requirements.txt
python3 scripts/build_site.py --data data/gcat --out _site
python3 -m http.server -d _site 8000   # http://localhost:8000
```

Le build échoue explicitement si `data/gcat/launchlog.tsv` est absent.

### Publication (GitHub Pages)

`.github/workflows/pages.yml` construit l'artefact puis le déploie :

- **URL** : <https://cyrilletixier.github.io/SpaceHistory/>
- **déclencheurs** : push sur `main`, fin du workflow *Update GCAT data* (déclencheur
  `workflow_run` — indispensable car un commit poussé avec le `GITHUB_TOKEN` ne déclenche
  pas les workflows `push`), et lancement manuel ;
- **étapes** : `setup-python` → `pip install -r requirements.txt` → `build_site.py`
  → `upload-pages-artifact` → `deploy-pages` ;
- **contenu publié** : `_site/` uniquement. Ni `data/gcat/`, ni `scripts/`, ni `.github/`,
  ni `.git` ;
- **activation** : `actions/configure-pages` avec `enablement: true` crée le site en mode
  *GitHub Actions* s'il n'existe pas encore.

> Si le job de déploiement échoue avec « Pages site is not configured to use GitHub
> Actions », il faut basculer une fois le réglage :
> **Settings → Pages → *Source* : GitHub Actions**, puis relancer le workflow.

## Les données

`data/gcat/` = copie **non transformée** des 11 fichiers publiés sur
<https://planet4589.org/space/gcat/tsv/> (8 catalogues, 3 tables de référence).

| Fichier | Origine | Contenu | Utilisé par |
|---|---|---|---|
| `launchlog.tsv` | `derived/` | journal des lancements orbitaux, une ligne par **objet** lancé | tout le site |
| `active.tsv` | `derived/` | satellites actuellement actifs | `objets.html` |
| `currentcat.tsv` | `derived/` | objets actuellement en orbite, débris compris | — (à venir) |
| `geotab.tsv` | `derived/` | journal des satellites géostationnaires | — (à venir) |
| `satcat.tsv` | `cat/` | catalogue complet de tous les objets spatiaux | **masse, orbite et statut actuel** des charges utiles, **marqueur d'équipage** |
| `psatcat.tsv` | `cat/` | catalogue des charges utiles (programme, catégorie, commentaire) | **nom d'usage** des charges utiles |
| `ftocat.tsv` | `cat/` | catalogue des échecs de mise en orbite | charges utiles perdues |
| `deepcat.tsv` | `cat/` | catalogue de l'espace lointain | — (à venir) |
| `sites.tsv` | `tables/` | **référence** : code de site → nom, coordonnées | libellés des sites |
| `orgs.tsv` | `tables/` | **référence** : code d'organisation ou d'État → nom | libellés des agences, des pays, des propriétaires |
| `lp.tsv` | `tables/` | **référence** : code de pas de tir → nom et site de rattachement | — (à venir) |
| `MANIFEST.json` | généré | URL, taille, nombre de lignes, SHA-256 et date de récupération de chaque fichier | date de synchro affichée |

Format commun : un bloc de commentaires préfixé `#`, puis une ligne d'en-tête tabulée,
puis les données. Les champs sont complétés par des espaces ; les dates sont au format
`YYYY Mon DD HHMM:SS` (non ISO, parfois vagues).

## Resynchronisation hebdomadaire

`.github/workflows/update-gcat.yml` exécute `scripts/fetch_gcat.py` :

- **cron** chaque lundi à 05:17 UTC, plus déclenchement manuel (onglet *Actions* →
  *Update GCAT data* → *Run workflow*) ;
- téléchargement des 11 fichiers (8 catalogues + 3 tables de référence), comparaison par
  SHA-256, écriture **uniquement si le contenu a changé** ;
- `MANIFEST.json` n'est réécrit que si les données ont réellement bougé ;
- commit `data: GCAT refresh AAAA-MM-JJ` par le bot — puis reconstruction et republication
  du site via `workflow_run`.

Script sans dépendance externe (stdlib Python ≥ 3.9) :

```bash
python3 scripts/fetch_gcat.py --out data/gcat        # récupère / met à jour
python3 scripts/fetch_gcat.py --out data/gcat --check # vérifie sans écrire
python3 scripts/fetch_gcat.py --out data/gcat --only tables  # tables de référence seules
```

## Méthodologie des classements

- **Lancement** = tentative de lancement **orbital** (les échecs sont conservés, le
  suborbital est exclu — GCAT le publie séparément).
- **Unité de compte** : `launchlog.tsv` contient une ligne par *objet* lancé (colonne
  `Piece`). Le nombre de lancements = nombre de `Launch_Tag` distincts ; le build agrège
  et conserve le nombre d'objets dans une colonne séparée.
- **Statut** : dérivé du code `Launch_Code` (`OS` = succès orbital, `OF` = échec orbital,
  `DS` = départ vers l'espace lointain), comparé **par préfixe** car le GCAT suffixe
  parfois le code (`OF40`, `OS89`). L'échec prime sur les autres pièces d'un même tir.
  Les codes `NS`, `NF` et `XS` ne sont pas des issues orbitales : ils restent
  « indéterminé » (26 lancements sur 7 460) plutôt que d'être rangés d'autorité.
  ⚠️ `LVState` et `SatState` ne sont **pas** des codes d'issue mais des codes de **pays** —
  piège de vocabulaire du GCAT.
- **Taux de réussite** : calculé sur les seules issues connues, les statuts indéterminés
  étant exclus du dénominateur.
- **Dates** : jamais normalisées de force ; une date vague reste vague (`1962-??`).
- **Libellés** : les codes de sites, d'organisations et d'États sont traduits par les
  **tables de référence du GCAT elles-mêmes** (`sites.tsv`, `orgs.tsv`), jamais par une
  liste écrite à la main. Le code brut reste accessible en infobulle, dans le JSON et dans
  le journal du build. Aucune entité n'est fusionnée : URSS, Russie et Ukraine restent
  distinctes, comme les codes d'agence du catalogue.
- **Pays** : les classements « agences » et « pays » ne portent pas sur le même champ —
  `Agency` (opérateur du lancement, 136 codes) et `LVState` (pays de l'engin porteur,
  20 codes). Ce ne sont donc pas deux vues du même palmarès.

### Charges utiles, masse en orbite et destination

L'explorateur des lancements porte des colonnes calculées au build à partir de
`satcat.tsv` (et de `ftocat.tsv` pour les charges perdues) :

- **Charge utile** = ligne de catalogue dont le champ `Type` commence par `P` (le GCAT
  distingue les étages `R`, les débris `D`, les composants…). Chaque charge utile est
  rattachée à son vol par `Launch_Tag`.
- **Masse en orbite** = somme du champ `Mass` (kg) des charges utiles **cataloguées en
  orbite** pour ce vol, après correction de la masse orbitale des premiers vaisseaux
  habités (voir *Correction des vaisseaux habités précoces*). Le `0` que le GCAT écrit
  quand la masse est inconnue (plus de 32 000 objets) est traité comme une absence, pas
  comme un zéro : ces charges utiles sont écartées de la somme, et le nombre de masses
  réellement additionnées est visible au survol. Un vol sans aucune masse connue affiche
  « — ». Une charge perdue lors d'un échec n'entre pas dans la somme (elle n'a pas été mise
  en orbite) : elle apparaît en revanche sur la page des charges utiles, avec le statut
  « échec ».
- **Destination** = famille d'orbite déduite de `OpOrbit` : `LLEO`/`LEO` → **LEO**,
  `MEO`, `GEO`/`GSO`, `HEO`, `LLO`/`LMO`/`LSO` → **Lunaire**, `EEO`/`HCO` →
  **Interplanétaire**. Le qualificatif après la barre oblique (`LLEO/I`, `GEO/T`) précise
  l'orbite sans en changer la famille. Un code inconnu n'est pas traduit : il s'affiche tel
  quel et le journal du build le signale, comme pour les codes d'agence.
- **Objets / charges utiles** : les deux colonnes sont fusionnées en une seule,
  cliquable — objets du tir, puis charges utiles après la barre oblique. Un clic renvoie
  vers `charges-utiles.html?vol=<Launch_Tag>`, dont le bandeau affiche combien d'objets
  du tir (étages, débris) ne sont pas des charges utiles listées. Les noms restent dans
  `launches.json` (champ `n`) pour que la recherche de l'explorateur continue de fonctionner.
- **Statut d'une charge utile** = état **actuel**, lu dans le champ `Status` de
  `satcat.tsv`, et non déduit de la table d'origine : figurer dans `satcat.tsv` veut
  seulement dire « a été mis en orbite » (Sputnik 1 y est, avec `R` : rentré le
  4 janvier 1958). Ce champ nomme l'événement qui clôt la phase en cours de l'objet, et
  `DDate` en donne la date (vide tant que la phase dure). Les codes sont regroupés selon la
  documentation du GCAT (*phases.html*) : `O`, `OX`, `AO`, `N`, `NA`, `LEASE` → **en
  orbite** ; `R`, `AR`, `D`, `AS`, `S` → **rentré** ; `L`, `AL`, `LF`, `TX`, `DEP` → **posé** ;
  `DSO`, `DSA`, `EO`, `EAO`, `EN` → **espace lointain** ; `DK`, `GRP`, `ATT`, `TFR`,
  `EVA DP`, `EVA RP` → **rattaché** à un autre objet ; `E`, `C`, `F`, `AF` → **détruit** ;
  les charges de `ftocat.tsv` restent en **échec**. Le suffixe `?` ne change pas la famille.
  Un code non rangé s'affiche tel quel et le journal du build le signale. Le code brut et
  `DDate` restent au survol ; la table code → statut est écrite une seule fois dans
  `charges-utiles.json` (champ `statuts`).
- **Noms** : le nom principal reste le `Name` du GCAT, tiré de l'opérateur (`1-y ISZ`).
  Dessous s'affichent les autres noms du catalogue quand ils diffèrent : `PLName` (nom
  constructeur, `PS-1`) et le `Name` de `psatcat.tsv` (nom d'usage, `First Sputnik`,
  crochets de nom non officiel retirés). La jointure se fait par `JCAT`, jamais par le nom ;
  la recherche de la page porte sur tous ces noms.

### Vols habités

Le caractère habité d'un vol n'est **pas** déduit du nom de la mission : les libellés du
GCAT sont hétérogènes et une même famille de véhicule couvre des vols habités et des vols
de test sans personne à bord. Il vient d'un attribut du catalogue, le champ `Type` des
charges utiles, qui encode trois choses sur ses premiers caractères :

| Position | Valeur | Signification |
|---|---|---|
| 1re lettre | `P` | classe d'objet : charge utile (`R` = étage, `D` = débris…) |
| **2e caractère** | **`H`** | **le vol emportait un équipage** |
| 4e caractère | `H` | le véhicule est *habitable*, quel que soit le vol |

Seul le 2e caractère répond à la question posée ; le 4e décrit le matériel. Les cas de
contrôle du catalogue séparent nettement les deux :

| Vol | `Type` | Équipage | Lecture |
|---|---|---|---|
| Shenzhou 1 à 4 | `PP-H` | non | véhicule habitable, vol de test |
| Crew Dragon Demo-1 | `PP-H-V-` | non | idem |
| Apollo 6 | `PP-H` | non | idem (premier vol de la Saturn V avec un CSM) |
| Buran OK-1K | `P` | non | ni l'un ni l'autre marqueur |
| Shenzhou 5 | `PH-H` | **oui** | premier vol habité chinois |
| Soyouz TM-2 | `PH H V` | **oui** | |
| Apollo 7 | `PH-H` | **oui** | |

La règle retenue lit donc le 2e caractère. Sur le millésime courant du catalogue elle
désigne **360 vols**, ce qui recoupe le décompte des vols habités établi indépendamment — un
total qui serait très différent si la règle visait le véhicule ou les noms de mission.

Deux précautions d'agrégation :

- **Par vol, pas par objet** : une mission navette compte pour un lancement, pas pour ses
  sept astronautes ni pour ses trois pièces. Un vol est habité dès qu'**une** de ses charges
  utiles porte le marqueur.
- **Échecs compris** : le marqueur est lu dans `satcat.tsv` *et* dans `ftocat.tsv`, car un
  vol habité qui échoue reste un vol habité (Soyouz MS-10, navette Challenger). Ces lignes
  ne pèsent pas sur la masse en orbite, mais comptent pour l'équipage.

`.github/workflows/check-build.yml` verrouille le résultat : le total doit rester dans la
fourchette 340–400, et sept vols de référence (Apollo 6 et 7, Buran, Shenzhou 1 et 5, Crew
Dragon Demo-1, Shenzhou 12) doivent être marqués dans le bon sens. Un déplacement de
l'encodage rendrait ces contrôles rouges plutôt que de vider silencieusement le filtre.

### Pages de lanceur

Chaque valeur distincte de `LV_Type` — le lanceur, tel que le GCAT le nomme — a sa page de
détail, `lanceurs/fusee-<slug>.html`, rendue au build par `scripts/sitebuild/launchers.py` :

- **regroupement à l'identique** : ni fusion de familles, ni recomposition de versions —
  `Soyouz-U` et `Soyouz-FG` restent deux pages, comme URSS et Russie restent deux États dans
  les classements. Le GCAT ne publie **pas** de table de libellés pour les lanceurs : le nom
  affiché est celui du champ, sans traduction, et le code (identique) est rappelé en
  infobulle. Rien n'est donc inventé ;
- **slug** : nom en minuscules, accents retirés, tout caractère hors `a-z0-9` servant de
  séparateur (`Soyouz 2.1a` → `soyouz-21a`). Aucun slug n'est écrit à la main : il est
  recalculé à chaque build. Une collision entre deux libellés est résolue par un suffixe
  numérique et signalée en `::warning::` dans le journal, pour qu'une page n'en écrase pas
  une autre en silence ;
- **caractéristiques dérivées des tirs**, avec les règles déjà appliquées ailleurs :
  premier et dernier vol (dates du GCAT, vagues comprises — jamais complétées), répartition
  succès / échecs / indéterminés, nombre de vols habités (2e caractère de `Type` = `H`,
  agrégé par vol), destination la plus fréquente (familles d'orbite, la plus proche gagnant
  à égalité) et site le plus utilisé — comptés **sur les vols**, pas sur les objets, pour
  qu'une mission à sept charges utiles ne pèse pas sept fois ;
- **taux de réussite** : succès / (succès + échecs), les statuts indéterminés (`NS`, `NF`,
  `XS`) restant hors du dénominateur, comme dans les classements ;
- **masse maximale** : la plus lourde somme de masses **connues** mise en orbite par un seul
  tir de ce lanceur. Une masse inconnue reste une absence : elle ne peut pas gagner ce
  maximum et ne le tire pas vers zéro.

Les noms de lanceur de l'explorateur des lancements et du classement
`classements/lanceurs.html` renvoient vers ces pages ; `launches.json` porte pour cela le
champ `lvs` (slug du lanceur) à côté de `lv` (libellé).

### Pages d'agence

Chaque code d'agence du GCAT — le champ `Agency` de `launchlog.tsv`, 136 codes sur le
millésime courant — a sa page de détail, `agences/agence-<slug>.html`, rendue au build par
`scripts/sitebuild/agencies.py` :

- **regroupement par code, pas par libellé** : aucune entité n'est fusionnée, donc l'URSS et
  la Russie restent deux pages, comme elles restent deux lignes dans
  `classements/agences.html` ;
- **libellé** : le nom affiché est la traduction du code par `orgs.tsv` (`Translator.org`),
  jamais un nom écrit à la main. Le code brut et le nom complet du catalogue restent dans
  l'infobulle de l'en-tête ; un code absent de la table de référence s'affiche tel quel et le
  journal du build le signale en `::warning::` ;
- **slug** : même règle que pour les lanceurs — minuscules, accents retirés, tout caractère
  hors `a-z0-9` servant de séparateur (`Centre national d'études spatiales` →
  `centre-national-d-etudes-spatiales`, `NASA/USAF` → `nasa-usaf`). Deux codes qui se
  réduiraient au même slug reçoivent un suffixe numérique, et chaque collision est signalée
  en `::warning::` : une page ne doit jamais en écraser une autre en silence ;
- **synthèse** : tentatives, taux de réussite (succès / (succès + échecs), les codes `NS`,
  `NF` et `XS` restant hors du dénominateur), objets lancés et **masse lancée** — somme des
  masses **connues** des charges utiles mises en orbite par ses tirs. Le `0` de remplissage
  du GCAT reste une absence : une agence dont aucune masse n'est connue affiche « — », et la
  note dit sur combien de vols la somme porte ;
- **caractéristiques** : premier et dernier lancement (dates du GCAT, vagues comprises — jamais
  complétées), répartition succès / échecs / indéterminés, lanceur, site et destination les
  plus fréquents — comptés **sur les vols**, pas sur les objets, pour qu'une mission à sept
  charges utiles ne pèse pas sept fois ;
- **tableau des lanceurs** : un regroupement par `LV_Type` à l'identique, repris des pages de
  lanceur (mêmes slugs, donc mêmes tirs comptés), avec tentatives, succès, échecs, taux,
  objets et premier / dernier vol. Chaque nom mène à la page du lanceur. **Le tableau inclut maintenant une colonne "Pays" montrant le pays de chaque lanceur.**

Le classement `classements/agences.html` et la colonne « Agence » de l'explorateur renvoient
vers ces pages ; `launches.json` porte pour cela le champ `ags` (slug de l'agence) à côté de
`a` (libellé) et `ac` (code GCAT). Une ligne de classement qui agrège plusieurs codes n'a pas
de page unique : elle reste du texte simple plutôt qu'un lien vers l'une d'elles.

`.github/workflows/check-build.yml` verrouille l'ensemble : le dossier `_site/agences`
doit exister avec au moins 50 pages, chaque `ags` du JSON doit désigner une page rendue, et
les pages doivent réellement porter leurs cartes de synthèse et l'infobulle du code `Agency`.

### Pages de site

Chaque code de site du GCAT — le champ `Launch_Site` de `launchlog.tsv` — a sa page de
détail, `sites/site-<slug>.html`, rendue au build par `scripts/sitebuild/sites.py` :

- **regroupement par code** : le regroupement se fait sur le **code** de site, pas sur son
  libellé. Deux codes qui partagent un même nom (ex. Plesetsk : `GIK-1`, `GNIIP`, `GNIIP1`,
  `GIK-5`…) restent des pages distinctes, comme ils restent des lignes distinctes dans
  `classements/sites.html` ;
- **libellé** : le nom affiché est la traduction du code par `sites.tsv` (`Translator.site`),
  jamais un nom écrit à la main. Le code brut et le nom complet du catalogue restent dans
  l'infobulle de l'en-tête ; un code absent de la table de référence s'affiche tel quel et le
  journal du build le signale en `::warning::` ;
- **slug** : calculé à partir du libellé traduit (plus lisible) — minuscules, accents retirés,
  tout caractère hors `a-z0-9` servant de séparateur. Deux codes qui se réduiraient au même
  slug reçoivent un suffixe numérique, et chaque collision est signalée en `::warning::` ;
- **synthèse** : tentatives, taux de réussite, objets lancés, **masse lancée** (somme des
  masses connues) ;
- **caractéristiques** : premier et dernier tir, répartition succès / échecs / indéterminés,
  lanceur, agence et destination les plus fréquents — comptés **sur les vols** ;
- **liste complète des tirs** : du plus récent au plus ancien, avec liens vers les pages de
  détail du lanceur, de l'agence, du pays et de la famille.

Le classement `classements/sites.html` et la colonne « Site » de l'explorateur renvoient
vers ces pages ; `launches.json` porte pour cela le champ `ss` (slug du site) à côté de
`s` (libellé) et `sc` (code GCAT).

### Pages de pays

Chaque code de pays du GCAT — le champ `LVState` de `launchlog.tsv` — a sa page de
détail, `pays/pays-<slug>.html`, rendue au build par `scripts/sitebuild/countries.py` :

- **regroupement par code** : aucune entité n'est fusionnée, donc l'URSS (`SU`), la Russie
  (`RU`) et l'Ukraine (`UA`) restent des pages distinctes, comme elles restent des lignes
  distinctes dans `classements/pays.html` ;
- **libellé** : le nom affiché est la traduction du code par `orgs.tsv` (`Translator.state`),
  jamais un nom écrit à la main. Le code brut et le nom complet du catalogue restent dans
  l'infobulle ;
- **slug** : calculé à partir du libellé traduit — même règle que pour les sites ;
- **synthèse** : tentatives, taux de réussite, objets lancés, **masse lancée** ;
- **caractéristiques** : premier et dernier lancement, répartition succès / échecs /
  indéterminés, site, lanceur et agence les plus fréquents — comptés **sur les vols** ;
- **liste complète des tirs** : avec liens vers les pages de détail du lanceur, du site,
  de l'agence et de la famille.

Le classement `classements/pays.html` et la colonne « Pays » de l'explorateur renvoient
vers ces pages ; `launches.json` porte pour cela le champ `cs` (slug du pays) à côté de
`c` (libellé) et du code GCAT.

### Pages de famille de lanceur

Chaque valeur distincte de `LV_Family` du GCAT — la famille de lanceur, telle que le GCAT
la nomme — a sa page de détail, `familles/famille-<slug>.html`, rendue au build par
`scripts/sitebuild/families.py` :

- **regroupement à l'identique** : aucune famille n'est recomposée à la main. Par convention
  GCAT, « Ariane » couvre Ariane 1 à 4, et « Ariane5 » couvre Ariane 5 et 6 ;
- **slug** : calculé à partir du nom de famille — minuscules, accents retirés, tout
  caractère hors `a-z0-9` servant de séparateur ;
- **synthèse** : tentatives, taux de réussite, objets lancés, **masse lancée** ;
- **caractéristiques** : premier et dernier vol, répartition succès / échecs /
  indéterminés, agence, site et destination les plus fréquents — comptés **sur les vols** ;
- **tableau des variantes** : regroupement par `LV_Type` (les variantes de cette famille),
  avec tentatives, succès, échecs, taux, objets et premier / dernier vol. Chaque variante
  mène à sa page de lanceur (`lanceurs/fusee-<slug>.html`) ;
- **liste complète des tirs** : avec liens vers les pages de détail de la variante, du site,
  de l'agence et du pays.

Le classement `classements/familles.html` renvoie vers ces pages.

### Règles de slug (identiques pour toutes les entités)

- **base** : libellé traduit (sites, pays, agences) ou nom brut (lanceurs, familles) ;
- **normalisation** : NFKD (retrait des accents), minuscules ;
- **séparateurs** : tout caractère hors `a-z0-9` devient un tiret ; tirets multiples
  compressés ; tirets de début/fin supprimés ;
- **collisions** : résolues par suffixe numérique (`-2`, `-3`…) ; chaque collision est
  signalée dans le journal du build (`::warning::`).

### Calcul des taux

- **Dénominateur** = succès + échecs uniquement. Les statuts indéterminés (`NS`, `NF`, `XS`)
  sont exclus.
- **Taux** = 100 × succès / (succès + échecs). Affiché avec une décimale (`xx,x %`).
- Si aucun tir n'a d'issue connue → « — ».

### Gestion des masses

- **Masse inconnue (0 dans le GCAT)** = absence, pas zéro. La somme ne porte que sur les
  masses **connues**.
- Une entité (lanceur, agence, site, pays, famille) sans aucune masse connue affiche « — ».
- Le nombre de vols ayant contribué à la somme est indiqué en note (`masse_known_launches`).

### Correction des vaisseaux habités précoces

Pour les 22 premiers vaisseaux habités, le champ `Mass` du GCAT ne donne pas la masse du
vaisseau **placé en orbite**. La table `ORBITAL_MASS_CORRECTIONS`
(`scripts/sitebuild/payloads.py`) lui substitue la valeur publiée par la NASA (NSSDCA),
fiche par fiche :

| Véhicule | Vols couverts | Masse orbitale retenue |
|---|---|---|
| Vostok | Vostok 1 à 6 | 4 725 kg (Vostok 1), 4 730 kg (Vostok 2 à 6) |
| Voskhod | Voskhod 1 et 2 | 5 320 kg, 5 682 kg |
| Mercury | Mercury 6 à 9 | 1 355 kg |
| Gemini | Gemini 3 à 12 | de 3 228 à 3 812 kg selon le vol |

Règles de la correction :

- **correspondance exacte** sur le champ `Name` de `satcat.tsv` : ni recherche floue, ni nom
  recomposé — la même exigence que pour les libellés, qui ne sont jamais réécrits à la main ;
- **une entrée par vol** : Vostok 1 et Vostok 2 sont deux lignes distinctes, comme URSS et
  Russie restent deux États ; aucune entrée ne regroupe plusieurs missions ;
- **deux masses conservées** : `mass_gcat` (la valeur du catalogue) et `mass_corrected`
  (la valeur retenue). C'est la seconde qui alimente la colonne « Masse » du catalogue des
  charges utiles *et* la masse en orbite de l'explorateur, donc les sommes par vol, par
  décennie et par année ;
- **la source est dans la table**, à côté de la masse (`NASA NSSDCA 1961-012A`…) : une
  correction non sourcée n'a pas sa place ici ;
- **une masse inconnue reste une absence** : la correction rectifie une valeur existante,
  elle ne remplit jamais un trou.

Le journal du build verrouille l'application de la table :

```
masses corrigées : 22 charge(s) utile(s)
```

Il signale en plus deux anomalies possibles — une entrée de la table qui ne rencontre
**aucune** charge utile du catalogue (nom renommé côté GCAT : la correction ne s'applique
plus à rien) et un vol habité dont le nom évoque `vostok|voskhod|mercury|gemini` sans
correction associée (un vol précoce oublié). Les deux sortent en `::warning::` plutôt que
de rester silencieuses.

Vérification locale :

```bash
python3 scripts/build_site.py --data data/gcat --out _site
python3 - <<'PY'
import json
from pathlib import Path

payloads = json.loads(
    Path("_site/data/charges-utiles.json").read_text(encoding="utf-8")
)["payloads"]
print({item["n"]: item["m"] for item in payloads if item["n"] == "Vostok 1"})
PY
# attendu : {'Vostok 1': 4725}
```

Les règles détaillées, la couverture des tables de référence et les sources alternatives
(Space-Track, CelesTrak, UNOOSA…) sont documentées dans [`SOURCES.md`](SOURCES.md).

## Structure du dépôt

```
.
├── templates/                  # sources des pages (Jinja2)
│   ├── layout.html             # header, footer, canonical, sitemap
│   ├── home.html               # page projet
│   ├── launches.html           # explorateur des lancements
│   ├── charges-utiles.html     # catalogue des charges utiles
│   ├── fusee.html              # page de détail d'un lanceur
│   ├── agence.html             # page de détail d'une agence
│   ├── site.html               # page de détail d'un site
│   ├── pays.html               # page de détail d'un pays
│   ├── famille.html            # page de détail d'une famille
│   ├── objets.html             # vue objets
│   ├── rankings_index.html     # index des classements
│   └── rankings.html           # gabarit d'une page de classement
├── assets/
│   ├── css/style.css           # thème sombre inspiré de Rocket Lab
│   ├── js/explorer.js          # filtres de l'explorateur (lit data/launches.json)
│   └── js/charges-utiles.js    # filtres du catalogue (lit data/charges-utiles.json)
├── scripts/
│   ├── fetch_gcat.py           # récupération des TSV (stdlib)
│   ├── build_site.py           # point d'entrée du build : orchestration + rendu → _site/
│   ├── sitebuild/              # modules du build (chacun < 300 lignes)
│   │   ├── constants.py        # chemins, familles d'orbites, définition des classements
│   │   ├── gcat.py             # lecture des TSV, traduction des codes, dates
│   │   ├── launches.py         # lancements : issue, code représentatif
│   │   ├── launchers.py        # pages de lanceur : slug, regroupement par LV_Type,
│   │   │                       # caractéristiques dérivées
│   │   ├── agencies.py         # pages d'agence : slug, regroupement par code Agency,
│   │   │                       # caractéristiques dérivées et tableau des lanceurs
│   │   ├── sites.py            # pages de site : slug, regroupement par Launch_Site,
│   │   │                       # caractéristiques dérivées
│   │   ├── countries.py        # pages de pays : slug, regroupement par LVState,
│   │   │                       # caractéristiques dérivées
│   │   ├── families.py         # pages de famille : slug, regroupement par LV_Family,
│   │   │                       # caractéristiques dérivées et tableau des variantes
│   │   ├── payloads.py         # charges utiles : masse (corrections NSSDCA), statut, noms,
│   │   │                       # destination, vol habité
│   │   ├── stats.py            # agrégations, classements, faits marquants
│   │   ├── rendering.py        # formatage, gabarits, écriture des JSON
│   │   └── reports.py          # journal du build (orbites, statuts, masses corrigées,
│   │                           # vols habités, codes)
│   ├── diagnose_gcat.py        # rapport de vocabulaire sur les données brutes
│   └── diagnose_codes.py       # inventaire des codes à traduire
├── data/gcat/                  # données brutes GCAT + MANIFEST.json
├── _site/                      # sortie du build, non versionnée
├── requirements.txt            # Jinja2 (build uniquement)
└── .github/workflows/
    ├── update-gcat.yml         # récupération hebdomadaire des données
    ├── pages.yml               # build + publication sur GitHub Pages
    ├── check-build.yml         # build de contrôle sur chaque PR
    └── diagnose-gcat.yml       # rapports de vocabulaire, publiés sur une branche dédiée
```

## Licences

- **Données** : © Jonathan McDowell, *General Catalog of Artificial Space Objects*,
  licence **CC BY 4.0**. Toute réutilisation doit créditer :
  > McDowell, J., 2020: General Catalog of Artificial Space Objects,
  > <https://planet4589.org/space/gcat>
- **Code** du dépôt : libre d'usage et de modification dans le cadre de ce projet.

<!-- Test build trigger for country/family verification -->