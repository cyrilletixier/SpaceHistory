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

- **Destinations** : `deepcat.tsv` ne distingue pas les planètes (`HCO` vaut pour
  Vénus, Mars ou Jupiter). La cible réelle vient donc de `data/lookups/destinations.tsv`,
  qui reprend les listes Wikipédia de missions (copies dans `data/destinations/`),
  nom par nom (colonne `Name`). Une charge absente de cette table garde la cible
  du GCAT : `Luna` → Lune, `HCO` → Soleil. Le journal du build compte les charges
  sans destination précise.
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
from .constants import REPO_ROOT
from .periods import periods_of

# Référentiel du tableur (onglet `regles`, Localité) : Δv en m/s, UA, puits gravitationnel.
LOCALITY = {
    "Terre": {"dv": 7000, "ua": 0.0, "well": 0.5, "earth": True},
    "Lune": {"dv": 10260, "ua": 0.0, "well": 0.3},
    "Soleil": {"dv": 10210, "ua": 1.0, "well": 0.5},
    "Mercure": {"dv": 18860, "ua": 1.39, "well": 0.3},
    "Vénus": {"dv": 10850, "ua": 1.72, "well": 1.0},
    "Mars": {"dv": 11270, "ua": 3.04, "well": 0.33},
    "Phobos": {"dv": 11370, "ua": 3.04, "well": 0.0},
    "Astéroïde": {"dv": 11000, "ua": 4.0, "well": 0.0},
    "Cérès": {"dv": 12000, "ua": 4.0, "well": 0.2},
    "Comète": {"dv": 11000, "ua": 4.0, "well": 0.0},
    "Jupiter": {"dv": 13570, "ua": 10.4, "well": 2.5},
    "Saturne": {"dv": 14710, "ua": 19.08, "well": 2.0},
    "Uranus": {"dv": 15490, "ua": 38.36, "well": 1.5},
    "Neptune": {"dv": 15600, "ua": 72.14, "well": 1.5},
    "Pluton": {"dv": 16000, "ua": 78.88, "well": 0.5},
}

# Activités retenues (onglet `regles`, colonnes Code / Coef / bonus date).
ACTIVITY = {
    "St": {"coef": 1.0, "bonus": 0},
    "I": {"coef": 2.0, "bonus": 10},
    "O": {"coef": 2.0, "bonus": 0},
    "Oc": {"coef": 0.3, "bonus": 0},
}

# Destination GCAT → localité du tableur, quand la table des destinations ne
# précise pas la cible (voir `load_destinations`).
DESTINATION = {"Luna": "Lune", "HCO": "Soleil"}

DESTINATIONS_FILE = REPO_ROOT / "data" / "lookups" / "destinations.tsv"


def load_destinations() -> dict[str, str]:
    """Cible réelle par nom GCAT (`Name`), lue dans `data/lookups/destinations.tsv`.

    Les lignes commençant par `#` sont des commentaires. Une localité absente de
    `LOCALITY` est ignorée et signalée par le journal, pas inventée.
    """
    path = DESTINATIONS_FILE
    if not path.exists():
        return {}
    targets: dict[str, str] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        lines = [line for line in handle if line.strip() and not line.startswith("#")]
    for line in lines[1:]:  # ligne d'en-tête : Name, Localite, Source
        name, _, rest = line.rstrip("\r\n").partition("\t")
        locality = rest.split("\t")[0].strip()
        if locality in LOCALITY and name.strip():
            targets[name.strip()] = locality
    return targets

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
    c_satcat = col("Satcat")
    precise = load_destinations()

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
        name = cell(row, c_name).strip() or cell(row, c_piece).strip()
        target = precise.get(cell(row, c_name).strip())
        if target is None:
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
            "name": name,
            "satcat": cell(row, c_satcat).strip(),
            "state": state,
            "country": translator.pays_label(state) or state,
            "target": target,
            "target_precise": cell(row, c_name).strip() in precise,
            "start": start,
            "end": end,
            "mass_factor": mass_factor,
            "mass_known": mass_known,
            "success": SUCCESS_LOST if cell(row, c_status).strip() == "L" else 1.0,
        })
        if not mass_known:
            skipped["masse inconnue (facteur 1)"] += 1
    return missions, skipped


# Libellés des activités, tels qu'ils apparaissent sur les fiches de charge utile.
ACTIVITY_LABEL = {
    "St": "Lancement",
    "I": "Injection vers la cible",
    "O": "Mission en orbite (première année)",
    "Oc": "Mission en orbite (année suivante)",
}


# Ordre d'affichage des activités à même date : lancement, puis injection.
ACTIVITY_ORDER = {"St": 0, "I": 1, "O": 2, "Oc": 3}


def _fr(value: float) -> str:
    """Nombre à la française, pour le détail d'un calcul : 4,45 ; 15 ; 1,0 pour une activité."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


def mission_entries(mission: dict) -> list[dict]:
    """Lignes de points d'une mission, une par activité et par année.

    Chaque ligne : `year`, `code`, `points`, puis `label` (libellé de l'activité),
    `date` (jour ou intervalle, au format ISO), `day` (jour de tri), `detail`
    (le calcul, tel qu'affiché sur la fiche de la charge utile).
    """
    entries: list[dict] = []
    earth = locality_coef("Terre")
    target = locality_coef(mission["target"])
    mass, success = mission["mass_factor"], mission["success"]
    start, end = mission["start"], mission["end"]
    launch_year = start.year
    success_note = "" if success == 1 else f" × réussite {_fr(success)}"

    def add(year: int, code: str, coef_loc: float, day: date, date_label: str,
            weeks: float | None = None) -> None:
        # Un événement compte 1 fois son coefficient ; une durée compte ses
        # semaines dans l'année × son coefficient.
        activity = ACTIVITY[code]
        points = (activity["coef"] * (weeks or 1.0) * coef_loc * mass + activity["bonus"]) * success
        factors = [_fr(activity["coef"])]
        if weeks is not None:
            factors.append(f"{_fr(weeks)} sem.")
        factors += [f"localité {_fr(coef_loc)}", f"log10(masse) {_fr(mass)}"]
        detail = " × ".join(factors)
        if activity["bonus"]:
            detail += f" + bonus {activity['bonus']}"
        detail += success_note
        entries.append({
            "year": year, "code": code, "points": points,
            "label": ACTIVITY_LABEL[code], "date": date_label, "day": day,
            "detail": detail,
        })

    add(launch_year, "St", earth, start, start.isoformat())
    add(launch_year, "I", target, start, start.isoformat())
    for year in range(start.year, end.year + 1):
        weeks = _weeks_in_year(start, end, year)
        if weeks <= 0:
            continue
        code = "O" if year == start.year else "Oc"
        first = max(start, date(year, 1, 1))
        last = min(end, date(year, 12, 31))
        add(year, code, target, first, f"{first.isoformat()} → {last.isoformat()}", weeks=weeks)
    return entries


def build_exploration(data_dir: Path, translator: Translator) -> tuple[dict, Counter]:
    """Points par pays et par année, points par charge utile, et les exclusions du journal."""
    missions, skipped = read_missions(data_dir, translator)
    nations: dict[str, dict] = {}
    yearly_rows: list[dict] = []
    # Points par charge utile, clé = numéro SATCAT (la page `cu-S<numéro>`) :
    # une mission deepcat ne porte que ce lien, pas le code JCAT du satcat.
    by_satcat: dict[str, dict] = {}
    for mission in missions:
        entries = mission_entries(mission)
        if mission["satcat"]:
            payload = by_satcat.setdefault(mission["satcat"], {
                "points": 0.0, "years": defaultdict(float), "target": mission["target"],
                "target_precise": mission["target_precise"], "entries": [],
            })
            for entry in entries:
                payload["points"] += entry["points"]
                payload["years"][entry["year"]] += entry["points"]
                payload["entries"].append(entry)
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
    precise = sum(1 for m in missions if m["target_precise"])
    return {
        "nations": nations,
        "yearly": yearly_rows,
        "missions": len(missions),
        "by_satcat": by_satcat,
        "precise_targets": precise,
        "gcat_targets": len(missions) - precise,
    }, skipped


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


def attach_exploration(payloads: list[dict], by_satcat: dict[str, dict]) -> int:
    """Ajoute à chaque charge utile ses points d'exploration (`exploration`, ou None).

    Le lien est le numéro SATCAT : `S00938` (JCAT de satcat.tsv) ↔ `00938`
    (deepcat.tsv). Les codes `F…` de ftocat.tsv ne sont pas comparables (numérotation
    propre, qui recouperait d'autres objets) : une charge perdue n'a donc pas de
    points ici. Une charge sans mission d'exploration n'a pas de champ.
    Retourne leur nombre.
    """
    count = 0
    for payload in payloads:
        jcat = payload.get("jcat") or ""
        found = by_satcat.get(jcat[1:]) if jcat.startswith("S") else None
        payload["exploration"] = None
        if found and found["points"] > 0:
            payload["exploration"] = {
                "points": found["points"],
                "target": found["target"],
                "target_precise": found["target_precise"],
                "years": sorted(found["years"].items()),
                # Les événements qui comptent pour les points, du plus ancien au
                # plus récent : c'est la liste affichée sur la fiche.
                "events": sorted(found["entries"], key=lambda e: (e["day"], ACTIVITY_ORDER[e["code"]])),
            }
            count += 1
    return count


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
        "by_satcat": model["by_satcat"],
        "precise_targets": model["precise_targets"],
        "gcat_targets": model["gcat_targets"],
    }, skipped
