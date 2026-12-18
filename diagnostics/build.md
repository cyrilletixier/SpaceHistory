# Journal du build

Exécution de `scripts/build_site.py` sur les données du dépôt.

```
pays des charges utiles : 28787 sur 28787 (proprietaires.tsv, à défaut le champ State)
points d'exploration : 263 charge(s) utile(s)
équipage : charges utiles avec équipage — 504
équipage : vol habité non rattaché au journal orbital — 61
équipage : vol habité rattaché — 369
fin d'activité des charges utiles : 9695 donnée(s), 1940 estimation(s), 766 conception, 16385 aujourd'hui, 1 sans date
points : destination déduite du lanceur — 174 lancement(s)
points : issue inconnue, non notés — 26 lancement(s)
points : masse de charge utile inconnue — 593 lancement(s)
points : poussée absente de lv.tsv — 276 lancement(s)
::warning::codes OpOrbit sans destination — - (5)
::warning::slug de lanceur en collision — Antares 230+ → antares-230-2 (collision sur « antares-230 »)
::warning::slug de lanceur en collision — Ariane 5ECA+ → ariane-5eca-2 (collision sur « ariane-5eca »)
::warning::slug de lanceur en collision — Ariane 5G+ → ariane-5g-2 (collision sur « ariane-5g »)
::warning::slug de lanceur en collision — Minotaur IV+ → minotaur-iv-2 (collision sur « minotaur-iv »)
::warning::slug d'agence en collision — KVR [KVR?] → kvr-2 (collision sur « kvr »)
::warning::slug d'agence en collision — Rocket Lab [RLABU] → rocket-lab-2 (collision sur « rocket-lab »)
::warning::slug d'agence en collision — SeaLaunch [SEALP] → sealaunch-2 (collision sur « sealaunch »)
::warning::slug d'agence en collision — ULA [ULAL] → ula-2 (collision sur « ula »)
::warning::slug d'agence en collision — USAF SSD [AFSSD2] → usaf-ssd-2 (collision sur « usaf-ssd »)
::warning::agence(s) sans libellé dans orgs.tsv, affichée(s) sous leur code — RVSN, UNKS, CALT, SAST, GSFC, SAMSO, ISRO, KVR, VVKO, MDSSC
statuts : succès 6947, échec 508, inconnu 26
pages de lanceur : 446
pages d'agence : 137
codes Launch_Code : 25 valeurs distinctes — OS=30682, OF=937, DS=446, OF40=117, OS89=73, OS95=52, OS75=46, OS85=19, NS=13, XS=11, OF50=6, OF25=6, OS80=6, OS66=3, OF45=3, OF44=2, OF20=2, OS65=2, NF=2, DS75=2, OF70=1, OS60=1, OS90=1, OF60=1, OF30=1
codes LVState : 20 valeurs distinctes — US=21135, SU=4029, CN=2438, RU=2114, F=1296, IN=593, J=336, NZ=292, I-ESA=68, KR=54, IR=24, IL=13, I=12, KP=9, D=7, I-ELDO=5, CYM=4, UK=3, BR=2, AU=1
destinations (28787 charges utiles) : LEO=25220, GEO=1356, SO=529, MEO=482, ATM=399, HEO=334, Interplanétaire=136, CLO=127, GTO=88, VHEO=67, DSO=37, TA=7
orbites hors familles connues (8) : SO=529, ATM=399, CLO=127, GTO=88, VHEO=67, DSO=37, TA=7, -=5
statuts des charges utiles : en orbite=19019, rentré=6740, posé=1075, échec=935, rattaché=630, espace lointain=328, détruit=59, REL=1
codes Status hors familles connues (1) : REL=1
masses corrigées : 0 charge(s) utile(s)
::warning::corrections de masse sans charge utile correspondante (22/22) : Gemini 10, Gemini 11, Gemini 12, Gemini 3, Gemini 4, Gemini 5, Gemini 6A, Gemini 7 — nom renommé dans satcat.tsv ? clé à corriger ?
vols habités précoces sans correction de masse (18) : Gemini III, Gemini IV, Gemini IX-A, Gemini V, Gemini VI-A, Gemini VII, Gemini VIII, Gemini X
vols habités : 364 — 1960s=35, 1970s=34, 1980s=60, 1990s=85, 2000s=58, 2010s=48, 2020s=44
vols habités en échec : 4 — 1975-F02, 1983-F02, 1986-F01, 2018-F01
libellés sites : 712 entrées ; non résolus : aucun
libellés organisations : 4092 entrées ; non résolus : 6 code(s) — 10ADS=22, 3SLS=16, 2SLS=10, 4SLS=6, 21AT=6, 19SOG=1
::warning::slug de site en collision — Baykonur [NIIP-5] → baykonur-2 (collision sur « baykonur »)
::warning::slug de site en collision — Canaveral [SPFLA] → canaveral-2 (collision sur « canaveral »)
::warning::slug de site en collision — Kapustin Yar [GTsP-4] → kapustin-yar-2 (collision sur « kapustin-yar »)
::warning::slug de site en collision — Kodiak [PSCA] → kodiak-2 (collision sur « kodiak »)
::warning::slug de site en collision — Plesetsk [GNIIP] → plesetsk-2 (collision sur « plesetsk »)
::warning::slug de site en collision — Plesetsk [GNIIPV] → plesetsk-3 (collision sur « plesetsk »)
::warning::slug de site en collision — Plesetsk [NIIP-53] → plesetsk-4 (collision sur « plesetsk »)
::warning::slug de site en collision — Sriharikota [SHAR] → sriharikota-2 (collision sur « sriharikota »)
::warning::slug de site en collision — Taiyuan [TYSC?] → taiyuan-2 (collision sur « taiyuan »)
::warning::slug de site en collision — Tonghae [TONGH] → tonghae-2 (collision sur « tonghae »)
::warning::slug de site en collision — Vandenberg [VS] → vandenberg-2 (collision sur « vandenberg »)
::warning::slug de site en collision — Vandenberg [VSFB] → vandenberg-3 (collision sur « vandenberg »)
::warning::slug de site en collision — Vandenberg [VSFBS] → vandenberg-4 (collision sur « vandenberg »)
::warning::slug de site en collision — Wallops I [WIMB] → wallops-i-2 (collision sur « wallops-i »)
pages de site : 76
pages de pays : 20
pages de famille : 95
pages de charge utile : 28787
classement exploration : destination non reconnue — 92 charge(s) utile(s)
classement exploration : masse inconnue (facteur 1) — 10 charge(s) utile(s)
classement exploration : destination précisée (destinations.tsv) pour 112 mission(s), destination GCAT par défaut pour 267
libellés pays (10 premiers) :
  Allemagne — Bundesrepublik Deutschland [D]
  Australie — Commonwealth of Australia [AU]
  Brésil — Republica Federativa do Brasil [BR]
  Chine — Zhonghua Renmin Gongheguo [CN]
  Corée du Nord — Corée · Choson Minjujuui Inmin Konghwaguk [KP]
  Corée du Sud — Corée · Daehan Min'guk [KR]
  ELDO — Europe, organisation intergouvernementale · Conseil Europeen Construction de Lanceurs d'Engins Spatiaux [I-ELDO]
  ESA — Europe, organisation intergouvernementale · European Space Agency [I-ESA]
  France — Republique Francaise [F]
  Inde — Republic of India [IN]
libellés organisations (10 premiers) :
  10ADS — sans nom long [10ADS]
  2SLS / USAF SMC — 2SLS / US Air Force Space and Missile Center [2SLS/AFSMC]
  3SLS / USAF SMC — 3SLS / US Air Force Space and Missile Center [3SLS/AFSMC]
  4SLS / USAF SMC — 4SLS / US Air Force Space and Missile Center [4SLS/AFSMC]
  ABL Space Sys — ABL Space Systems [ABLSS]
  ABMA — U.S. Army Ballistic Missile Agency [ABMA]
  ADD — Agency for Defense Development (Daejon) [ADD]
  AEB — Agencia Espacial Brasileira [AEB]
  AFSC — US Air Force Systems Command, Los Angeles AFS [AFSC]
  Arianespace — Arianespace, Inc. [AE]
libellés familles (10 premiers) :
  R-7 — sans nom long []
  Falcon9 — sans nom long []
  DF5 — sans nom long []
  Proton — sans nom long []
  Thor — sans nom long []
  R-14 — sans nom long []
  Atlas — sans nom long []
  SRB — sans nom long []
  Titan — sans nom long []
  R-36 — sans nom long []
classements par période : 4 page(s)
7481 lancements, 32435 objets, 29578 page(s) dont 446 page(s) de lanceur et 137 page(s) d'agence, 76 page(s) de site, 20 page(s) de pays, 95 page(s) de famille
_site/ : 269624 Ko ; explorateur : 2682 Ko ; charges utiles : 7775 Ko
```

## Poids des sorties

```
366M	_site
2.7M	_site/data/launches.json
4.0K	_site/classements/agences.html
4.0K	_site/classements/annees.html
4.0K	_site/classements/decennies.html
32K	_site/classements/exploration.html
656K	_site/classements/familles-annee.html
236K	_site/classements/familles-olympiade.html
60K	_site/classements/familles.html
4.0K	_site/classements/index.html
1.4M	_site/classements/lanceurs-annee.html
620K	_site/classements/lanceurs-olympiade.html
68K	_site/classements/lanceurs.html
4.0K	_site/classements/pays.html
4.0K	_site/classements/sites.html
60K	_site/donnees/familles.html
8.0K	_site/donnees/index.html
236K	_site/donnees/lanceurs.html
100K	_site/donnees/organisations.html
16K	_site/donnees/pays.html
24K	_site/assets/css
8.0K	_site/assets/img
48K	_site/assets/js
```

## Quelques lignes des pages Data et Classements

### `donnees/organisations.html`

```
 
 
 
 10ADS 
 
 22 
 0,3 % 
 22 
 0 
 100,0 % 
 26 
 1967–1979 
 
 
 
 2SLS / USAF SMC 
 2SLS / US Air Force Space and Missile Center 
 
 10 
 0,1 % 
 10 
 0 
 100,0 % 
 12 
 1999–2005 
 
 
 
 3SLS / USAF SMC 
 3SLS / US Air Force Space and Missile Center 
 
 16 
 0,2 % 
 13 
 3 
 81,2 % 
 17 
 1996–2005 
 
 
```

### `donnees/pays.html`

```
 
 
 
 Allemagne 
 
 2 
 0,0 % 
 1 
 1 
 50,0 % 
 7 
 2025–2026 
 
 
 
 Australie 
 
 1 
 0,0 % 
 0 
 1 
 0,0 % 
 1 
 2025–2025 
 
 
 
 Brésil 
 
 2 
 0,0 % 
 0 
 2 
 0,0 % 
 2 
 1997–1999 
 
 
 
 Chine 
```

### `classements/lanceurs.html`

```
 
 
 1 
 Falcon 9 
 
 710 
 9,5 % 
 708 
 2 
 99,7 % 
 4327,99 16 541 
 2010–2026 
 
 
 2 
 Soyuz-U 
 
 633 
 8,5 % 
 614 
 19 
 97,0 % 
 3077,89 901 
 1973–2004 
 
 
 3 
 Kosmos 11K65M 
 
 445 
 5,9 % 
 423 
 22 
 95,1 % 
 1705,01 1 480 
 1967–2010 
 
 
 4 
 Molniya 8K78M 
```

