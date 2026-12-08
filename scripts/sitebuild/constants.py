"""Constantes du build : chemins, expressions régulières, familles d'orbites, classements."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path


# scripts/sitebuild/constants.py → racine du dépôt (trois niveaux au-dessus).
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
# Libellés lisibles des codes de pays (LVState), écrits à la main.
PAYS_LOOKUP = REPO_ROOT / "data" / "lookups" / "pays.tsv"
SITE_URL = "https://cyrilletixier.github.io/SpaceHistory"

IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_.\-]*$")
DATE_RE = re.compile(
    r"^(\d{4})(?:\s+([A-Za-z]{3}))?(?:\s+(\d{1,2}))?(?:\s+(\d{2})(\d{2}):(\d{2}))?"
)
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

# Valeurs de remplissage du GCAT : elles ne désignent aucun lieu, aucune
# organisation, aucun État ; on ne les traduit donc pas.
UNKNOWN_CODES = {"", "-", "?", "*", "UNK", "X"}

# Familles d'orbite affichées dans la colonne « Destination ». La clé est le
# code `OpOrbit` du GCAT, qualificatif retiré : `LLEO/I` → `LLEO`, `GEO/T` →
# `GEO`. Le qualificatif (inclinaison, héliosynchrone, polaire…) précise
# l'orbite, il n'en change pas la famille.
#
# Un code absent de cette table n'est pas traduit : il s'affiche tel quel et le
# journal du build le signale. Aucune orbite n'est donc rangée d'office dans une
# famille, comme aucun code d'agence n'est inventé.
ORBIT_FAMILIES = {
    "LLEO": "LEO",
    "LEO": "LEO",
    "MEO": "MEO",
    "GEO": "GEO",
    "GSO": "GEO",
    "HEO": "HEO",
    "EEO": "Interplanétaire",
    "HCO": "Interplanétaire",
    "LLO": "Lunaire",
    "LMO": "Lunaire",
    "LSO": "Lunaire",
}

# Ordre d'affichage quand un vol dépose ses charges utiles sur plusieurs
# orbites : du plus proche de la Terre au plus lointain.
ORBIT_ORDER = ["LEO", "MEO", "GEO", "HEO", "Lunaire", "Interplanétaire"]

# Marqueur d'équipage du champ `Type` d'une charge utile. Ce champ encode
# plusieurs attributs sur ses premiers caractères :
#
#   1re lettre   : classe d'objet — `P` charge utile, `R` étage, `D` débris ;
#   2e caractère : `H` si **le vol emportait un équipage**, `P` sinon ;
#   4e caractère : `H` si **le véhicule est habitable**, quel que soit le vol.
#
# Les deux `H` ne disent pas la même chose, et seul le second caractère répond
# à la question « vol habité ? ». Les cas de contrôle du catalogue le montrent :
#
#   Shenzhou 1 à 4    `PP-H`      véhicule habitable, vol sans personne
#   Crew Dragon DM-1  `PP-H-V-`   idem
#   Shenzhou 5        `PH-H`      vol habité
#   Soyouz TM-2       `PH H V`    vol habité
#   Buran OK-1K       `P`         ni l'un ni l'autre (lancé sans équipage)
#   Apollo 6 / 7      `PP-H` / `PH-H`  le couple non habité / habité
#
# Se fier au 4e caractère produirait donc la liste fausse des véhicules
# habitables jamais habités ; se fier au nom de la charge utile raterait les
# mêmes vols. La règle retenue désigne 360 vols sur le millésime courant, ce qui
# recoupe le décompte des vols habités établi indépendamment.
CREW_MARK = "H"
CREW_MARK_INDEX = 1

# Fourchette de contrôle des vols habités. Elle n'impose rien au rendu : elle
# sert au journal du build à signaler un changement d'encodage côté GCAT, qui
# viderait sinon le filtre « habité » sans bruit.
CREWED_RANGE = (300, 420)

# Colonnes de libellés des tables de référence (sites.tsv et orgs.tsv ont le
# même jeu de colonnes).
SHORT_COLUMNS = ("ShortName", "ShortEName")
LONG_COLUMNS = ("Name", "EName", "UName")

# Section « Data » : annuaires complets, triés par ordre alphabétique, de
# chaque entité du catalogue. Chaque nom mène à sa page de détail. Ces pages
# sont rendues dans `donnees/<slug>.html` avec le gabarit des classements.
# L'onglet « Charges utiles » pointe vers l'explorateur `charges-utiles.html`.
DATA_PAGES = [
    {
        "slug": "pays",
        "nav": "Pays",
        "title": "Pays lanceurs",
        "sub": "Tous les pays de l'engin porteur (champ LVState du GCAT), avec leurs "
               "tentatives orbitales. Les États restent ceux du catalogue : URSS, "
               "Russie et Ukraine sont des lignes distinctes.",
        "name_label": "Pays",
        "order": "name",
        "show_period": True,
        "slug_func": "country",
        "source_hint": "Le pays est celui de l'engin lanceur (<code>LVState</code>), pas "
                       "celui du propriétaire du satellite (<code>SatState</code>). Les "
                       "noms d'États viennent de <code>orgs.tsv</code> ; le code brut "
                       "s'affiche au survol.",
    },
    {
        "slug": "organisations",
        "nav": "Organisations",
        "title": "Organisations de lancement",
        "sub": "Toutes les agences et opérateurs de lancement (champ Agency du GCAT), "
               "sans fusion des entités historiques.",
        "name_label": "Organisation",
        "order": "name",
        "show_period": True,
        "show_detail_line": True,
        "slug_func": "agency",
        "source_hint": "Les noms d'organisations viennent de <code>orgs.tsv</code>, la "
                       "table de référence du GCAT. Beaucoup d'agences n'ont qu'un "
                       "sigle : le nom développé donné par le catalogue s'affiche "
                       "sous le sigle, et le code brut au survol.",
    },
    {
        "slug": "familles",
        "nav": "Familles de lanceurs",
        "title": "Familles de lanceurs",
        "sub": "Toutes les familles de lanceurs (champ LV_Family du GCAT), classées "
               "par total de points, la somme de leurs lancements. Chacune mène au "
               "tableau de ses variantes (LV_Type).",
        "name_label": "Famille",
        "order": "points",
        "show_points": True,
        "show_period": True,
        "slug_func": "family",
        "source_hint": "Les familles viennent du champ <code>LV_Family</code> du GCAT. "
                       "Par convention, « Ariane » couvre Ariane 1 à 4, et « Ariane5 » "
                       "couvre Ariane 5 et 6. Aucune fusion n'est faite à la main.",
    },
    {
        "slug": "lanceurs",
        "nav": "Lanceurs",
        "title": "Lanceurs",
        "sub": "Toutes les versions de lanceurs (champ LV_Type du GCAT) ayant tenté "
               "au moins un lancement orbital, avec leur page de détail.",
        "name_label": "Lanceur",
        "order": "name",
        "show_period": True,
        "slug_func": "launcher",
    },
]

# Onglets de la section « Data », dans l'ordre d'affichage : (clé, libellé, chemin).
DATA_TABS = [
    *[(page["slug"], page["nav"], f"donnees/{page['slug']}.html") for page in DATA_PAGES],
    ("charges-utiles", "Charges utiles", "charges-utiles.html"),
]

# Section « Classements » : un seul classement pour l'instant.
RANKINGS = [
    {
        "slug": "lanceurs",
        "nav": "Lanceurs",
        "title": "Classement des lanceurs",
        "sub": "Les 100 versions de lanceurs (LV_Type) classées par leur total de "
               "points : décollage et mise en orbite, selon la poussée, la masse de "
               "charge utile, la destination et l'issue de chaque tir.",
        "name_label": "Lanceur",
        "order": "points",
        "show_points": True,
        "show_period": True,
        "show_rank": True,
        "limit": 100,
        "slug_func": "launcher",
    },
    {
        "slug": "familles",
        "nav": "Familles",
        "title": "Classement des familles de lanceurs",
        "sub": "Les familles de lanceurs (LV_Family) classées par leur total de points : "
               "somme des points de tous leurs tirs, selon la poussée, la masse de charge "
               "utile, la destination et l'issue de chaque tir.",
        "name_label": "Famille",
        "order": "points",
        "show_points": True,
        "show_rank": True,
        "slug_func": "family",
    },
]

# Anciennes pages de classement retirées : elles redirigent vers leur
# remplaçant pour ne pas casser les liens existants.
LEGACY_REDIRECTS = {
    "classements/pays.html": "donnees/pays.html",
    "classements/agences.html": "donnees/organisations.html",
    "classements/sites.html": "classements/index.html",
    "classements/decennies.html": "classements/index.html",
    "classements/annees.html": "classements/index.html",
}


ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"


def family_slug(name: str) -> str:
    """Slug d'URL d'un nom de famille : minuscules, séparateurs → tirets.

    Les accents sont retirés (NFKD) et tout caractère hors `a-z0-9` sert de
    séparateur : `R-7 (Sputnik)` → `r-7-sputnik`.
    """
    folded = unicodedata.normalize("NFKD", (name or "").strip())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    slug: list[str] = []
    for char in folded.lower():
        if char in ALPHABET:
            slug.append(char)
        elif slug and slug[-1] != "-":
            slug.append("-")
    return "".join(slug).strip("-")