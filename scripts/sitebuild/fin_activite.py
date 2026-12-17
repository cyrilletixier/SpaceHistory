"""Date de fin d'activité des charges utiles, avec sa provenance.

Chaque charge utile reçoit une date de fin et l'une de trois provenances :

- `donnee` : date fournie par le GCAT (`DDate` de `satcat.tsv`, fin de phase
  enregistrée) ; pour une charge perdue au lancement (`ftocat.tsv`), la date du
  lancement ;
- `estimation` : pour une charge sans date ni signe de vie, date du lancement
  plus la durée de vie médiane de charges comparables ;
- `aujourd'hui` : la charge est encore en service (satellite actif dans
  `active.tsv`, ou estimation postérieure à la date du build) ; la date affichée
  est celle du build.

Les charges comparables sont tirées des charges utiles dont la fin est une
donnée et qui sont rentrées, posées ou détruites. Elles sont regroupées par
famille d'orbite, classe de masse et décennie de lancement ; on remonte
d'un niveau de regroupement tant qu'il y en a moins de `MIN_COHORT`. Sans
groupe assez peuplé (p. ex. géostationnaire, où le GCAT n'a encore aucune
charge rentrée), il n'y a pas d'estimation : la date reste vide plutôt qu'une
moyenne tirée d'autres orbites.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from collections import Counter

from .gcat import read_gcat_tsv

SOURCE_DATA = "donnee"
SOURCE_ESTIMATE = "estimation"
SOURCE_TODAY = "aujourdhui"
SOURCE_DESIGN = "conception"

# Durée de vie de conception à défaut de donnée ni de charge comparable.
# Seule la géostationnaire en bénéficie : le catalogue n'y compte aucune charge
# rentrée. Valeur de la fiche constructeur Boeing (famille Inmarsat-5, « 15-year
# design life ») : https://www.boeing.com/content/dam/boeing/boeingdotcom/space/boeing_satellites/pdf/Bkgd_SatFam_Inmarsat-5.pdf
DESIGN_LIFE_YEARS = {"GEO": 15}
DESIGN_LIFE_NOTE = "durée de vie de conception de {years} ans (fiche constructeur Boeing, Inmarsat-5)"

# Statuts qui closent une vie : la fin est alors une donnée fiable.
ENDED_FAMILIES = {"rentré", "posé", "détruit"}
# Statuts dont `DDate` date une fin de phase exploitable (arrimage, espace lointain).
PHASE_END_FAMILIES = {"rattaché", "espace lointain"}
# Taille minimale d'un groupe de charges comparables pour en tirer une médiane.
MIN_COHORT = 10

_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_DATE_RE = re.compile(r"^(\d{4})(?:\s+([A-Za-z]{3}))?(?:\s+(\d{1,2}))?")


def parse_day(raw: str) -> tuple[dt.date, str] | None:
    """Date du GCAT → (date de référence, précision).

    Précision `jour`, `mois` ou `année` ; une date vague n'est jamais complétée
    au-delà de ce que dit la source : sans jour, on prend le 15 du mois, sans
    mois, le 1er juillet, et la précision le signale.
    """
    match = _DATE_RE.match((raw or "").strip())
    if not match:
        return None
    year = int(match.group(1))
    month = _MONTHS.get((match.group(2) or "").lower())
    day = int(match.group(3)) if match.group(3) else None
    try:
        if month and day:
            return dt.date(year, month, day), "jour"
        if month:
            return dt.date(year, month, 15), "mois"
    except ValueError:
        return (dt.date(year, month, 1), "mois") if month else None
    return dt.date(year, 7, 1), "année"


def format_day(day: dt.date, precision: str) -> str:
    """Libellé d'une date selon sa précision : `1958-01-04`, `1958-01` ou `1958`."""
    if precision == "jour":
        return day.isoformat()
    if precision == "mois":
        return f"{day.year:04d}-{day.month:02d}"
    return f"{day.year:04d}"


def mass_class(mass: int | None) -> str:
    if mass is None:
        return "masse inconnue"
    if mass < 100:
        return "< 100 kg"
    if mass < 1000:
        return "100 kg – 1 t"
    if mass < 5000:
        return "1 – 5 t"
    return "> 5 t"


def _cohort_keys(payload: dict) -> list[tuple]:
    """Du regroupement le plus fin au plus large pour une charge utile."""
    orbit = payload.get("orbit") or "?"
    decade = (payload["year"] // 10) * 10
    mclass = mass_class(payload.get("mass_corrected"))
    return [
        ("orbit+mass+decade", orbit, mclass, decade),
        ("orbit+decade", orbit, decade),
        ("orbit", orbit),
    ]


def _elapsed_days(start: dt.date, today: dt.date) -> int:
    return max(0, (today - start).days)


def lifetime_cohorts(
    payloads: list[dict],
    active: set[str],
    today: dt.date,
) -> dict[tuple, list[tuple[int, bool]]]:
    """Échantillons de durée de vie, par regroupement : (jours, achevée ?).

    Une charge achevée (rentrée, posée, détruite, avec sa date de fin) apporte
    sa durée réelle. Une charge encore active (`active.tsv`) n'est observée que
    jusqu'à aujourd'hui : elle est **censurée**. Les charges « en orbite » sans
    signe de vie ni date de fin ne sont comptées nulle part : leur issue est
    inconnue, et les compter comme vivantes fausserait la médiane.
    """
    cohorts: dict[tuple, list[tuple[int, bool]]] = {}
    for payload in payloads:
        if payload["failed"] or payload.get("year") is None:
            continue
        start = parse_day(payload.get("launch_date", ""))
        if not start:
            continue
        end = parse_day(payload.get("end_date", ""))
        if payload["status"] in ENDED_FAMILIES and end and end[0] >= start[0]:
            sample = ((end[0] - start[0]).days, True)
        elif payload["jcat"] in active and payload["status"] not in ENDED_FAMILIES:
            sample = (_elapsed_days(start[0], today), False)
        else:
            continue
        for key in _cohort_keys(payload):
            cohorts.setdefault(key, []).append(sample)
    return cohorts


def kaplan_meier_median(sample: list[tuple[int, bool]]) -> int | None:
    """Médiane de survie (Kaplan-Meier), en jours ; None si elle n'est pas atteinte.

    None signifie que plus de la moitié de l'échantillon est encore en vie à la
    fin des observations : aucune durée médiane n'est alors estimable.
    """
    total: Counter = Counter()
    events: Counter = Counter()
    for days, achieved in sample:
        total[days] += 1
        if achieved:
            events[days] += 1
    at_risk = len(sample)
    survival = 1.0
    for days in sorted(total):
        achieved = events.get(days, 0)
        if achieved:
            survival *= 1 - achieved / at_risk
            if survival <= 0.5:
                return days
        at_risk -= total[days]
    return None


def _estimate(
    payload: dict,
    cohorts: dict[tuple, list[tuple[int, bool]]],
    cache: dict,
) -> tuple[int | None, tuple, int, int] | None:
    """Durée de vie médiane (Kaplan-Meier) du regroupement le plus fin assez peuplé.

    Retourne (médiane en jours ou None, regroupement, taille, nombre de charges
    achevées), ou None s'il n'existe aucun regroupement assez peuplé.
    """
    for key in _cohort_keys(payload):
        if key not in cache:
            sample = cohorts.get(key, [])
            achieved = sum(1 for _, done in sample if done)
            if len(sample) < MIN_COHORT or achieved < MIN_COHORT:
                cache[key] = None
            else:
                cache[key] = (kaplan_meier_median(sample), key, len(sample), achieved)
        if cache[key] is not None:
            return cache[key]
    return None


def _describe(median_days: int | None, key: tuple, count: int, achieved: int) -> str:
    if key[0] == "orbit+mass+decade":
        scope = f"{key[1]}, {key[2]}, lancements {key[3]}–{key[3] + 9}"
    elif key[0] == "orbit+decade":
        scope = f"{key[1]}, lancements {key[2]}–{key[2] + 9}"
    else:
        scope = f"orbite {key[1]}"
    sample = f"{count} charge(s) comparables, dont {achieved} achevée(s) ({scope})"
    if median_days is None:
        return f"plus de la moitié des charges comparables sont encore en service ; {sample}"
    return f"durée de vie médiane de {median_days / 365.25:.1f} an(s) ; {sample}"


def read_active_jcats(data_dir: Path) -> set[str]:
    """Identifiants (JCAT) des satellites encore actifs, d'après `active.tsv`."""
    path = data_dir / "active.tsv"
    if not path.exists():
        return set()
    table = read_gcat_tsv(path)
    col = table.col("JCAT")
    if col < 0:
        return set()
    return {table.cell(row, col).strip() for row in table.rows if table.cell(row, col).strip()}


def attach_end_of_activity(
    payloads: list[dict],
    data_dir: Path,
    today: dt.date | None = None,
) -> dict[str, int]:
    """Ajoute à chaque charge utile `end_label`, `end_source` et `end_note`.

    Retourne le nombre de charges par provenance, pour le journal du build.
    """
    today = today or dt.date.today()
    active = read_active_jcats(data_dir)
    cohorts = lifetime_cohorts(payloads, active, today)
    cache: dict = {}
    counts = {SOURCE_DATA: 0, SOURCE_ESTIMATE: 0, SOURCE_DESIGN: 0, SOURCE_TODAY: 0, "aucune": 0}

    for payload in payloads:
        label, source, note = "", "", ""
        start = parse_day(payload.get("launch_date", ""))
        end = parse_day(payload.get("end_date", ""))
        status = payload["status"]
        alive = payload["jcat"] in active and status not in ENDED_FAMILIES

        if payload["failed"] and start:
            label, source = format_day(*start), SOURCE_DATA
            note = "perdue au lancement : date du lancement"
        elif status in ENDED_FAMILIES and end:
            label, source = format_day(*end), SOURCE_DATA
        elif alive:
            label, source = today.isoformat(), SOURCE_TODAY
            note = "satellite actif (active.tsv)"
        elif status in PHASE_END_FAMILIES and end:
            label, source = format_day(*end), SOURCE_DATA
            note = "fin de phase enregistrée par le GCAT"
        elif start and payload.get("year") is not None:
            estimate = _estimate(payload, cohorts, cache)
            if estimate:
                median_days, key, count, achieved = estimate
                description = _describe(median_days, key, count, achieved)
                if median_days is None or start[0] + dt.timedelta(days=median_days) > today:
                    label, source = today.isoformat(), SOURCE_TODAY
                    note = f"encore en vie selon l'estimation ({description})"
                else:
                    guessed = start[0] + dt.timedelta(days=median_days)
                    label, source = format_day(guessed, "mois"), SOURCE_ESTIMATE
                    note = description
            elif payload.get("orbit") in DESIGN_LIFE_YEARS:
                years = DESIGN_LIFE_YEARS[payload["orbit"]]
                guessed = start[0] + dt.timedelta(days=round(years * 365.25))
                note = DESIGN_LIFE_NOTE.format(years=years)
                if guessed > today:
                    label, source = today.isoformat(), SOURCE_TODAY
                    note = "encore en vie selon la " + note
                else:
                    label, source = format_day(guessed, "mois"), SOURCE_DESIGN

        payload["end_label"] = label
        payload["end_source"] = source
        payload["end_note"] = note
        counts[source or "aucune"] += 1

    return counts
