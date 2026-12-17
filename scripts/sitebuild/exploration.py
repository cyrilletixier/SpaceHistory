"""Classement exploration : points par pays pour les missions lunaires et héliocentriques.

Source : `deepcat.tsv` (catalogue de l'espace lointain du GCAT), une ligne par
objet. Seules les charges utiles (`Type` commençant par `P`) dont la destination
est connue comptent comme missions. Le modèle reprend le tableur « Classement des
nations : exploration » (onglets `regles` et `Préparation`) :

- chaque **activité** a un coefficient (`regles`, colonne Coef) : lancement `St` 1,
  injection `I` 2, mission d'un an en orbite `O` 2, continuation en orbite
  héliocentrique `Oc` 0,3 ;
- une **durée** se compte en semaines dans l'année (`durée mission` : nombre de
  semaines × coef mission) ;
- chaque **localité** a un coefficient calculé par la formule du tableur :
  `(1 + puits gravitationnel) × (Δv² / 10⁷ + √(UA + 1))`, arrondi au dixième,
  la Terre étant divisée par 2 ;
- la **masse** multiplie les points par `log10(kg)` (« points = ln10(kg) ») ;
- la **réussite** multiplie : `échec science` 0,8, sinon 1 ;
- un **bonus date** s'ajoute pour les événements (injection : 10).

Points d'une ligne = (base × coef localité × log10(masse) + bonus) × réussite,
où base = semaines × coef pour une durée, coef pour un événement. Chaque point
compte dans l'année où il se produit, comme dans le tableur (`Missions`, colonnes
par olympiade).

Hypothèses et limites (à relire, elles ne figurent pas dans le tableur) :

- **Destinations** : GCAT ne distingue pas les planètes dans `deepcat.tsv`. Seules
  deux cibles sont donc reconnues : `Luna` → Lune, `HCO` (orbite héliocentrique)
  → Soleil. Une sonde martienne ou vénusienne tombe donc dans « Soleil » : c'est
  une approximation, signalée dans le journal du build.
- **Activité** : une seule règle par mission. Première année à destination : `O`
  (une année en orbite). Années suivantes : `Oc` (continuation). Le lancement
  compte `St` en Terre. Pas d'atterrissage, de survol ni de retour : `deepcat.tsv`
  ne les décrit pas, donc aucun bonus d'atterrissage n'est attribué.
- **Fin de mission** : date de `DDate` si connue, sinon fin des données (31 déc.
  de l'année la plus récente du journal GCAT).
- **Masse** : `DryMass`, à défaut `Mass`. Sans masse connue, le facteur `log10` vaut
  1 (et le journal le signale) : une masse inconnue n'est jamais comptée comme zéro.
- **Réussite** : statut `L` (perdu) → 0,8 ; les autres statuts → 1.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from .gcat import Translator, parse_date, read_gcat_tsv
from .periods import periods_of

# Référentiel du tableur (onglet `regles`) : Δv en m/s, UA, puits gravitationnel.
LOCALITY = {
    "Terre": {"dv": 7000, "ua": 0.0, "well": 0.5, "earth": True},
    "Lune": {"dv": 10260, "ua": 0.0, "well": 0.3},
    "Soleil": {"dv": 10210, "ua": 1.0, "well": 0.5},
}

# Activités retenues (onglet `regles`, colonnes Code / Coef / bonus date).
ACTIVITY = {
    "St": {"coef": 1.0, "bonus": 0},
    "I": {"coef": 2.0, "bonus": 10},
    "O": {"coef": 2.0, "bonus": 0},
    "Oc": {"coef": 0.3, "bonus": 0},
}

# Destination GCAT → localité du tableur.
DESTINATION = {"Luna": "Lune", "HCO": "Soleil"}

# Coefficient de réussite (onglet `regles`, colonne Success).
SUCCESS_LOST = 0.8

def locality_coef(name: str) -> float:
    """Coefficient d'une localité, comme le tableur : ROUND((1+puits)×(Δv²/10⁷+√(UA+1)), 1)."""
    body = LOCALITY[name]
    raw = (1 + body["well"]) * (body["dv"] ** 2 / 10_000_000 + math.sqrt(body["ua"] + 1))
    value = round(raw, 1)
    if body.get("earth"):
        value = round(0.5 * value, 2)
    return value


def _date_parts(raw: str, default_month: int, default_day: int) -> date | None:
    """Date (jour exact) d'une date GCAT ; une composante absente prend la valeur par défaut."""
    year, _label, key = parse_date(raw)
    if year is None:
        return None
    month = int(key[4:6]) or default_month
    day = int(key[6:8]) or default_day
    try:
        return date(year, month, day)
    except ValueError:
        return date(year, month, 1)


def _mass_factor(row_mass: str, row_dry: str) -> tuple[float, bool]:
    """Facteur log10(kg) et indicateur « masse connue »."""
    for raw in (row_dry, row_mass):
        try:
            kilos = float(raw.replace(",", "."))
        except ValueError:
            continue
        if kilos > 1:
            return math.log10(kilos), True
    return 1.0, False


def _weeks_in_year(start: date, end: date, year: int) -> float:
    """Semaines d'activité recouvrant `year`, entre `start` et `end` incluses."""
    first = max(start, date(year, 1, 1))
    last = min(end, date(year, 12, 31))
    if last < first:
        return 0.0
    return ((last - first).days + 1) / 7


def read_missions(data_dir: Path, translator: Translator) -> tuple[list[dict], Counter]:
    """Missions (une par charge utile dont la destination est reconnue) et décompte des exclusions."""
    dataset = read_gcat_tsv(data_dir / "deepcat.tsv")
    col = dataset.col
    c_piece, c_type = col("Piece"), col("Type")
    c_name, c_ldate, c_ddate = col("Name"), col("LDate"), col("DDate")
    c_dest, c_state, c_status = col("Dest"), col("State"), col("Status")
    c_mass, c_dry = col("Mass"), col("DryMass")

    # Fin des données : 31 décembre de l'année du dernier lancement du catalogue,
    # utilisée quand une charge utile n'a pas de date de fin.
    latest_year = max(
        (parse_date(dataset.cell(row, c_ldate))[0] or 0) for row in dataset.rows
    )
    data_end = date(latest_year, 12, 31)

    missions: list[dict] = []
    skipped: Counter = Counter()
    for row in dataset.rows:
        cell = dataset.cell
        if not cell(row, c_type).strip().startswith("P"):
            continue
        target = DESTINATION.get(cell(row, c_dest).strip())
        if target is None:
            skipped["destination non reconnue"] += 1
            continue
        start = _date_parts(cell(row, c_ldate), 1, 1)
        if start is None:
            skipped["date de lancement inconnue"] += 1
            continue
        end = _date_parts(cell(row, c_ddate), 12, 31)
        if end is None or end < start:
            end = data_end
        mass_factor, mass_known = _mass_factor(cell(row, c_mass), cell(row, c_dry))
        state = cell(row, c_state).strip()
        missions.append({
            "piece": cell(row, c_piece).strip(),
            "name": cell(row, c_name).strip() or cell(row, c_piece).strip(),
            "state": state,
            "country": translator.pays_label(state) or state,
            "target": target,
            "start": start,
            "end": end,
            "mass_factor": mass_factor,
            "mass_known": mass_known,
            "success": SUCCESS_LOST if cell(row, c_status).strip() == "L" else 1.0,
        })
        if not mass_known:
            skipped["masse inconnue (facteur 1)"] += 1
    return missions, skipped


def mission_entries(mission: dict) -> list[dict]:
    """Lignes de points d'une mission, une par activité et par année : `{year, points, code}`."""
    entries: list[dict] = []
    earth = locality_coef("Terre")
    target = locality_coef(mission["target"])
    mass, success = mission["mass_factor"], mission["success"]
    start, end = mission["start"], mission["end"]
    launch_year = start.year

    def add(year: int, code: str, coef_loc: float, weeks: float = 1.0) -> None:
        # Un événement compte 1 fois son coefficient ; une durée compte ses
        # semaines dans l'année × son coefficient.
        activity = ACTIVITY[code]
        points = (activity["coef"] * weeks * coef_loc * mass + activity["bonus"]) * success
        entries.append({"year": year, "code": code, "points": points})

    add(launch_year, "St", earth)
    add(launch_year, "I", target)
    for year in range(start.year, end.year + 1):
        weeks = _weeks_in_year(start, end, year)
        if weeks <= 0:
            continue
        code = "O" if year == start.year else "Oc"
        add(year, code, target, weeks=weeks)
    return entries


def build_exploration(data_dir: Path, translator: Translator) -> tuple[dict, Counter]:
    """Points par pays et par année, et les exclusions du journal."""
    missions, skipped = read_missions(data_dir, translator)
    nations: dict[str, dict] = {}
    yearly_rows: list[dict] = []
    for mission in missions:
        entries = mission_entries(mission)
        nation = nations.setdefault(mission["state"], {
            "code": mission["state"],
            "name": mission["country"],
            "missions": [],
            "points": 0.0,
            "entries": [],
        })
        nation["missions"].append(mission)
        for entry in entries:
            nation["points"] += entry["points"]
            nation["entries"].append(entry)
            yearly_rows.append({
                "year": entry["year"],
                "state": mission["state"],
                "points": entry["points"],
                "mission": mission["name"],
            })
    return {"nations": nations, "yearly": yearly_rows, "missions": len(missions)}, skipped


# Carte d'accueil de la page Classements (voir templates/rankings_index.html).
EXPLORATION_CARD = {
    "slug": "exploration",
    "nav": "Exploration",
    "title": "Classement exploration des nations",
    "sub": "Les nations classées par leurs points d'exploration lunaire et "
           "héliocentrique : lancement, injection, années en orbite, selon la masse "
           "et la localité de chaque mission.",
}


def ranking_rows(
    entries: list[dict], names: dict[str, str], slugs: dict[str, str]
) -> list[dict]:
    """Lignes d'un classement : points par pays, du plus au moins, à égalité par nom."""
    totals: dict[str, float] = defaultdict(float)
    missions: dict[str, set] = defaultdict(set)
    for item in entries:
        totals[item["state"]] += item["points"]
        missions[item["state"]].add(item["mission"])
    total_points = sum(totals.values())
    ordered = sorted(totals, key=lambda code: (-totals[code], names.get(code, code).lower()))
    rows = []
    for rank, code in enumerate(ordered, start=1):
        rows.append({
            "rank": rank,
            "code": code,
            "name": names.get(code, code),
            "slug": slugs.get(code, ""),
            "missions": len(missions[code]),
            "points": totals[code],
            "share": (100 * totals[code] / total_points) if total_points else 0.0,
        })
    return rows


def build_exploration_rankings(data_dir: Path, translator: Translator) -> tuple[dict, Counter]:
    """Classement global et par olympiade, prêts pour le gabarit."""
    model, skipped = build_exploration(data_dir, translator)
    names = {code: nation["name"] for code, nation in model["nations"].items()}
    slugs = {code: translator.country_slug(code) for code in names}
    flat = [
        {"year": row["year"], "state": row["state"], "points": row["points"], "mission": row["mission"]}
        for row in model["yearly"]
    ]
    # Les périodes reprennent `periods_of`, comme les autres classements : une
    # ligne compte dans l'année (et donc l'olympiade) où elle se produit.
    olympiads = []
    for period in periods_of([dict(item, year=item["year"]) for item in flat], "olympiade"):
        olympiads.append({
            "label": period["label"],
            "rows": ranking_rows(period["launches"], names, slugs)[:10],
        })
    return {
        "global": ranking_rows(flat, names, slugs),
        "olympiads": olympiads,
        "missions": model["missions"],
        "nations": len(model["nations"]),
    }, skipped
