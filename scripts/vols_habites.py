#!/usr/bin/env python3
"""Classement des nations : vols habités, d'après la feuille de calcul suivante.

Source : « Classement des nations : vol habité - Materiel »
https://docs.google.com/spreadsheets/d/14-HBLoGZ0yMEonZlzUBsNGi5CyTSMjcBQqkCzt5BLBs/edit
Onglet source : DATA (lignes 3 à 593 de la feuille, une ligne par véhicule et par vol).
Entrée manuelle : data/manuel/vols-habites.tsv (importée telle quelle, voir data/manuel/README.md).

Règles reprises de la feuille (onglet DATA et Flow) :
- points d'un vol = points de destination (P) x coef. équipage (Q) x coef. durée (R)
  x coef. mort (S) x coef. volume (T) x coef. masse (U) ;
- décote : au-delà d'un an, les points sont multipliés par 0,95 par année supplémentaire,
  à partir de la date de référence 24/08/2020 (onglet Flow, A1 et A2) ;
- deux classements par nation, sur tous les vols (avec ou sans équipage) :
  - **annuel** : points décotés, par année du vol ;
  - **olympiade** : points bruts (sans décote), par bloc de 4 ans (1961-1964, 1965-1968, …).

Usage :
    python3 scripts/vols_habites.py --out build/vols-habites
"""
from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TSV = ROOT / "data" / "manuel" / "vols-habites.tsv"

# Onglet Flow de la feuille : date de référence et facteur de décote annuel.
DATE_REFERENCE = datetime(2020, 8, 24)
FACTEUR_DECOTE = 0.95

# Organisation (colonne « organisation ») -> nation. Les SSP deviennent URSS avant 1992.
DATE_FIN_URSS = datetime(1992, 1, 1)
ORG_NATION = {
    "NASA": "États-Unis", "SpaceX": "États-Unis", "Orbital Science": "États-Unis",
    "Scaled Composite": "États-Unis", "Bigelow": "États-Unis",
    "Japon": "Japon", "Chine": "Chine", "Canada": "Canada", "ESA": "ESA",
}


def lire_nombre(texte: str) -> float | None:
    """Nombre au format français (virgule décimale). Vide -> None."""
    texte = (texte or "").strip().replace(" ", "")
    if not texte:
        return None
    return float(texte.replace(",", "."))


def lire_date(texte: str) -> datetime | None:
    """Date de la feuille : « j/m/aaaa [hh:mm[:ss]] », parfois suivie de « : », ou numéro de série Excel."""
    texte = (texte or "").strip().rstrip(":").strip()
    if not texte:
        return None
    if "/" not in texte:  # numéro de série Excel, ex. « 26113,76944 »
        return datetime(1899, 12, 30) + timedelta(days=float(texte.replace(",", ".")))
    morceaux = texte.split(" ")
    jour, mois, annee = (int(x) for x in morceaux[0].split("/"))
    heure, minute = 0, 0
    if len(morceaux) > 1:
        temps = morceaux[1].rstrip(":").split(":")
        heure, minute = int(temps[0]), int(temps[1]) if len(temps) > 1 else 0
    return datetime(annee, mois, jour, heure, minute)


def nation_de(organisation: str, date: datetime | None) -> str:
    if organisation == "SSP":
        return "URSS" if date and date < DATE_FIN_URSS else "Russie"
    if organisation == "Russie":
        return "Russie"
    return ORG_NATION.get(organisation, organisation or "inconnue")


def periode_de(annee: int) -> str:
    debut = 1961 + (annee - 1961) // 4 * 4
    return f"{debut}-{debut + 3}"


def charger(tsv: Path) -> list[dict]:
    vols: list[dict] = []
    ignorees: list[str] = []
    with tsv.open(encoding="utf-8") as fh:
        for ligne in csv.DictReader(fh, delimiter="\t"):
            debut = lire_date(ligne["debut"])
            fin = lire_date(ligne["fin"]) or debut
            if fin is None:
                ignorees.append(ligne["ligne_feuille"])  # ligne sans date, p. ex. un bloc d'annotation
                continue
            coefs = [lire_nombre(ligne[c]) for c in
                     ("pts_destination", "coef_equipage", "coef_duree", "coef_mort", "coef_volume", "coef_masse")]
            points = math.prod(coefs)
            annees = (DATE_REFERENCE - fin).total_seconds() / 86400 / 365.25
            decote = points if annees < 1 else points * FACTEUR_DECOTE ** (annees - 1)
            vols.append({
                "ligne": ligne["ligne_feuille"], "mission": ligne["mission"], "vaisseau": ligne["vaisseau"],
                "organisation": ligne["organisation"], "nation": nation_de(ligne["organisation"], fin),
                "date": fin, "annee": fin.year if fin else None,
                "equipage": lire_nombre(ligne["equipage"]) or 0,
                "points": points, "points_decotes": decote,
                "points_feuille": lire_nombre(ligne["points_feuille"]),
                "decote_feuille": lire_nombre(ligne["decote_feuille"]),
            })
    if ignorees:
        print(f"{len(ignorees)} lignes sans date ignorées (feuille : {', '.join(ignorees)})")
    return vols


def controler(vols: list[dict]) -> tuple[float, float]:
    """Écart maximal avec les points et la décote saisis dans la feuille."""
    ecart_points = max((abs(v["points"] - v["points_feuille"]) for v in vols if v["points_feuille"] is not None), default=0.0)
    ecart_decote = max((abs(v["points_decotes"] - v["decote_feuille"]) for v in vols if v["decote_feuille"] is not None), default=0.0)
    return ecart_points, ecart_decote


def classer(vols: list[dict]) -> list[tuple[str, str, int, str, float, int]]:
    """Lignes (vue, période, rang, nation, points, vols), triées par vue puis période.

    - vue « annee » : points décotés, regroupés par année du vol ;
    - vue « olympiade » : points bruts, regroupés par bloc de 4 ans (sans décote).
    """
    lignes = []
    for vue, cle, valeur in (
        ("annee", lambda v: str(v["annee"]), "points_decotes"),
        ("olympiade", lambda v: periode_de(v["annee"]), "points"),
    ):
        cumul: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
        for v in vols:
            if v["annee"] is None:
                continue
            cellule = cumul[cle(v)][v["nation"]]
            cellule[0] += v[valeur]
            cellule[1] += 1
        for periode in sorted(cumul):
            nations = sorted(cumul[periode].items(), key=lambda t: -t[1][0])
            for rang, (nation, (points, nb)) in enumerate(nations, 1):
                lignes.append((vue, periode, rang, nation, round(points, 2), nb))
    return lignes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tsv", type=Path, default=DEFAULT_TSV)
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "vols-habites")
    args = parser.parse_args()

    vols = charger(args.tsv)
    ecart_points, ecart_decote = controler(vols)
    print(f"{len(vols)} lignes lues ; écart max points = {ecart_points:.2e}, écart max décote = {ecart_decote:.4f}")

    lignes = classer(vols)
    args.out.mkdir(parents=True, exist_ok=True)
    chemin = args.out / "classement-nations-vols-habites.csv"
    with chemin.open("w", encoding="utf-8", newline="") as fh:
        ecrivain = csv.writer(fh, delimiter=";")
        ecrivain.writerow(["vue", "periode", "rang", "nation", "points", "vols"])
        for vue, periode, rang, nation, points, nb in lignes:
            ecrivain.writerow([vue, periode, rang, nation, str(points).replace(".", ","), nb])
    print(f"écrit : {chemin}")


if __name__ == "__main__":
    main()
