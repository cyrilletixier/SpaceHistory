"""Équipage des vols habités : noms, rôles et employeurs, par vol (`Launch_Tag`).

Source : `data/astronautes/` (McDowell, « Human Spaceflight »), voir le README de ce
dossier. `missions.tsv` décrit chaque vol habité (`Desig`, `LDate`, `HSFID`) ;
`rides.tsv` donne une ligne par personne à bord, reliée au vol par `HSFID`.

Le lien vers le GCAT se fait :

1. par `Desig` = `Launch_Tag` du journal orbital ;
2. à défaut, par date de lancement exacte (`LDate` = `Launch_Date`), quand elle
   ne désigne qu'un seul vol.

Les vols suborbitaux (X-15, vols Mercure non orbitaux) n'ont pas de ligne dans le
journal orbital : ils ne sont pas rattachés.

Limite : l'équipage est rattaché au **vol**, pas à une charge utile. Sur un vol
qui emporte aussi des satellites, la fiche de chaque charge affiche l'équipage du
vol, et le dit.

Le marqueur `H` de `Type` (GCAT) ne couvre pas tous les vols habités : Artemis II
(`2026-069`) n'a pas de `H`, mais ses astronautes figurent dans `rides.tsv`. Ce
module ne change pas le drapeau « vol habité » des classements et des compteurs ;
il ne sert qu'à afficher l'équipage sur les fiches de charge utile.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .constants import REPO_ROOT
from .gcat import read_gcat_tsv

# Données d'équipage, à côté des autres référentiels : data/astronautes/.
CREW_DIR = REPO_ROOT / "data" / "astronautes"
# Suffixes de nom qui font partie du nom de la personne (« Alan Shepard, Jr. »).
NAME_SUFFIXES = {"Jr.", "Jr", "Sr.", "Sr", "II", "III", "IV"}


def _read_table(path: Path, header_prefix: str) -> tuple[list[str], list[list[str]]]:
    """Lit un TSV du site McDowell : en-tête préfixé par `header_prefix` (sans `#`)."""
    header: list[str] = []
    rows: list[list[str]] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith(header_prefix):
            header = [cell.strip() for cell in line.lstrip("#").split("\t")]
        elif not line.strip() or line.startswith("#"):
            continue
        elif header:
            rows.append([cell.strip() for cell in line.split("\t")])
    return header, rows


def person_name(raw: str) -> str:
    """Nom court d'une personne : « G. Reid Wiseman, Capt. USN, NASA » → « G. Reid Wiseman »."""
    parts = [part.strip() for part in raw.replace("*", "").split(",")]
    if len(parts) > 1 and parts[1] in NAME_SUFFIXES:
        return f"{parts[0]}, {parts[1]}"
    return parts[0]


def read_crew(launch_tags: dict[str, str], folder: Path = CREW_DIR) -> tuple[dict[str, list[dict]], Counter]:
    """Équipage par `Launch_Tag` du GCAT, et décompte du journal.

    `launch_tags` : `Launch_Tag` → date de lancement (`Launch_Date`), du journal orbital.
    """
    report: Counter = Counter()
    rides_path, missions_path = folder / "rides.tsv", folder / "missions.tsv"
    if not (rides_path.exists() and missions_path.exists()):
        return {}, report

    ride_head, rides = _read_table(rides_path, "#No")
    mission_head, missions = _read_table(missions_path, "#HSFID")
    col = {name: index for index, name in enumerate(ride_head)}
    mcol = {name: index for index, name in enumerate(mission_head)}

    by_hsfid: dict[str, list[dict]] = {}
    for row in rides:
        by_hsfid.setdefault(row[col["HSFID"]], []).append({
            "name": person_name(row[col["Name"]]),
            "role": row[col["Role"]],
            "employer": row[col["Employer"]],
            "mission": row[col["Mission"]],
        })

    tag_by_date: dict[str, set[str]] = {}
    for tag, date in launch_tags.items():
        tag_by_date.setdefault(date, set()).add(tag)

    crew_by_tag: dict[str, list[dict]] = {}
    for row in missions:
        hsfid = row[mcol["HSFID"]]
        desig = row[mcol["Desig"]]
        if desig in launch_tags:
            tag = desig
        else:
            candidates = tag_by_date.get(row[mcol["LDate"]], set())
            if len(candidates) != 1:
                report["vol habité non rattaché au journal orbital"] += 1
                continue
            tag = next(iter(candidates))
            report["vol habité rattaché par date de lancement"] += 1
        members = by_hsfid.get(hsfid, [])
        if members:
            crew_by_tag.setdefault(tag, []).extend(members)
            report["vol habité rattaché"] += 1
    return crew_by_tag, report


def attach_crew(payloads: list[dict], data_dir: Path) -> Counter:
    """Ajoute `crew` (liste de personnes du vol) à chaque charge utile, vide si aucun.

    Retourne le décompte du journal, avec le nombre de charges utiles qui ont un équipage.
    """
    launch_tags = {}
    orbital = data_dir / "launchlog.tsv"
    if orbital.exists():
        table = read_gcat_tsv(orbital)
        tag_at, date_at = table.col("Launch_Tag"), table.col("Launch_Date")
        for row in table.rows:
            launch_tags.setdefault(table.cell(row, tag_at).strip(), table.cell(row, date_at).strip())

    crew_by_tag, report = read_crew(launch_tags)
    for payload in payloads:
        payload["crew"] = crew_by_tag.get(payload["launch"], [])
    report["charges utiles avec équipage"] = sum(1 for p in payloads if p["crew"])
    return report
