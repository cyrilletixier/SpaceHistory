"""Classements par période : par année civile, et par olympiade (blocs de 4 ans).

Un lancement compte dans la période de sa date de lancement (`year`). Les
points, les tentatives et les taux se calculent avec les mêmes fonctions que
le classement global (`stats.aggregate`) : seule la population change.

Les blocs olympiques partent de 1957 (premier lancement orbital) :
1957-1960, 1961-1964, … Un lancement sans année n'entre dans aucune période.
"""

from __future__ import annotations

OLYMPIAD_START = 1957
OLYMPIAD_LENGTH = 4

# Vues proposées sur chaque classement, dans l'ordre des onglets.
VIEWS = (
    ("global", "Global", ""),
    ("annee", "Par année", "-annee"),
    ("olympiade", "Par olympiade", "-olympiade"),
)


def olympiad_of(year: int) -> tuple[int, int]:
    """Première et dernière année du bloc de 4 ans contenant `year`."""
    start = OLYMPIAD_START + OLYMPIAD_LENGTH * ((year - OLYMPIAD_START) // OLYMPIAD_LENGTH)
    return start, start + OLYMPIAD_LENGTH - 1


def periods_of(launches: list[dict], view: str) -> list[dict]:
    """Regroupe les lancements par année ou par olympiade, du plus ancien au plus récent.

    Retourne une liste de `{"key", "label", "launches"}`. Une période sans
    lancement n'apparaît pas.
    """
    groups: dict[int, dict] = {}
    for item in launches:
        year = item.get("year")
        if not year:
            continue
        if view == "annee":
            key, label = year, str(year)
        else:
            start, end = olympiad_of(year)
            key, label = start, f"{start}–{end}"
        group = groups.setdefault(key, {"key": str(key), "label": label, "launches": []})
        group["launches"].append(item)
    return [groups[key] for key in sorted(groups)]
