"""Tableau par année d'une fiche de lanceur ou de famille.

Au lieu de lister tous les tirs, la fiche n'affiche qu'une ligne par année :
tirs, succès, échecs, taux et points. Chaque année mène à l'explorateur des
lancements, filtré sur cette année et ce lanceur (ou cette famille) :
`launches.html?lanceur=<slug>&annee=<année>` ou `launches.html?famille=<slug>&annee=<année>`.

Les points sont la somme des points de chaque lancement de l'année, les mêmes
que ceux du classement global : la somme des lignes donne le total du classement.
Un lancement sans année n'entre dans aucune ligne ; son nombre est renvoyé à part.
"""

from __future__ import annotations

from collections import Counter


def yearly_rows(group: list[dict], param: str, slug: str) -> dict:
    """Lignes par année, de la plus récente à la plus ancienne.

    `param` est le paramètre d'URL de l'explorateur (`lanceur` ou `famille`) et
    `slug` la valeur à lui transmettre. Retourne `{"rows", "undated"}`.
    """
    by_year: dict[int, list[dict]] = {}
    undated = 0
    for item in group:
        year = item.get("year")
        if not year:
            undated += 1
            continue
        by_year.setdefault(year, []).append(item)

    rows = []
    for year in sorted(by_year, reverse=True):
        items = by_year[year]
        statuses = Counter(item["status"] for item in items)
        successes = statuses.get("succès", 0)
        failures = statuses.get("échec", 0)
        known = successes + failures
        rows.append({
            "year": year,
            "attempts": len(items),
            "successes": successes,
            "failures": failures,
            "unknown": statuses.get("inconnu", 0),
            "rate": (100 * successes / known) if known else None,
            "points": round(sum(item.get("points") or 0.0 for item in items), 2),
            "url": f"launches.html?{param}={slug}&annee={year}" if slug else "",
        })
    return {"rows": rows, "undated": undated}
