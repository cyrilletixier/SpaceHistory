"""Page de données par charge utile : une page par objet du catalogue.

Chaque charge utile (`satcat.tsv`, ou `ftocat.tsv` pour les échecs) reçoit sa
page, adressée par son code `JCAT` (unique dans le GCAT, alphanumérique) :
`charges/cu-s00002.html`. La page regroupe ce qui est connu de la charge :
lanceur, vol, masse, destination, statut, propriétaire, et la liste de ses
événements.

Les événements ne sont pas écrits dans le gabarit : chacun vient d'une règle
du registre `EVENT_RULES`. Une règle lit les données d'une charge (et du
lancement qui la porte) et renvoie zéro, un ou plusieurs événements. Ajouter
un type d'événement revient à ajouter une règle ; le gabarit ne change pas.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Callable, Iterable

from .fin_activite import format_day, parse_day
from .links import payload_slug
from .payloads import orbital_mass_override

# Provenance d'une date de fin d'activité, en français lisible.
EVENT_SOURCE_LABEL = {
    "donnee": "GCAT",
    "estimation": "estimation",
    "conception": "constructeur",
    "aujourdhui": "en service",
}

EventRule = Callable[[dict, dict | None], list[dict]]


def _dated(raw: str) -> tuple[dt.date | None, str]:
    """Date brute du GCAT → (jour pour le tri, libellé ISO selon la précision)."""
    parsed = parse_day(raw)
    if parsed is None:
        return None, (raw or "").strip()
    day, precision = parsed
    return day, format_day(day, precision)


def _iso_day(label: str) -> dt.date | None:
    """Jour de tri d'une date déjà au format ISO (`1958-01-04`, `1958-01`, `1958`)."""
    for pattern in ("%Y-%m-%d", "%Y-%m", "%Y"):
        try:
            return dt.datetime.strptime(label, pattern).date()
        except ValueError:
            continue
    return None


def _launch_event(payload: dict, launch: dict | None) -> list[dict]:
    day, label = _dated(payload.get("launch_date", ""))
    if not label:
        return []
    if payload["failed"]:
        return [{
            "day": day, "date": label, "label": "Échec au lancement",
            "source": "GCAT", "note": "charge perdue au lancement (ftocat.tsv)",
        }]
    return [{
        "day": day, "date": label, "label": "Lancement",
        "source": "GCAT", "note": f"date de lancement du vol {payload['launch']}",
    }]


def _phase_end_event(payload: dict, launch: dict | None) -> list[dict]:
    if payload["failed"]:
        return []
    day, label = _dated(payload.get("end_date", ""))
    if not label:
        return []
    status = payload.get("status") or "fin de phase"
    return [{
        "day": day, "date": label, "label": f"Fin de phase : {status}",
        "source": "GCAT", "note": f"champ DDate, code Status {payload.get('status_code') or '—'}",
    }]


def _end_of_activity_event(payload: dict, launch: dict | None) -> list[dict]:
    label = payload.get("end_label", "")
    if not label:
        return []
    # `end_label` est déjà au format ISO (voir fin_activite.format_day) :
    # le relire comme une date GCAT la ramènerait à l'année seule.
    day = _iso_day(label)
    source = payload.get("end_source", "")
    return [{
        "day": day, "date": label, "label": "Fin d'activité",
        "source": EVENT_SOURCE_LABEL.get(source, source),
        "note": payload.get("end_note", ""),
    }]


# Registre des événements. L'ordre n'importe pas : la liste est triée par date.
EVENT_RULES: list[EventRule] = [
    _launch_event,
    _phase_end_event,
    _end_of_activity_event,
]


def payload_events(payload: dict, launch: dict | None = None) -> list[dict]:
    """Événements d'une charge utile, du plus ancien au plus récent.

    Une fin d'activité qui tombe le même jour qu'une fin de phase GCAT n'est
    pas répétée : la fin de phase, datée par le GCAT, la porte déjà.
    """
    events: list[dict] = []
    for rule in EVENT_RULES:
        events.extend(rule(payload, launch))

    phase_days = {e["day"] for e in events if e["label"].startswith("Fin de phase")}
    events = [
        e for e in events
        if not (e["label"] == "Fin d'activité" and e["day"] in phase_days)
    ]
    events.sort(key=lambda e: e["day"] or dt.date.max)
    return events


def exploration_events(payload: dict) -> list[dict]:
    """Événements d'exploration d'une charge utile : ceux qui comptent pour ses points.

    Quand la charge a des points d'exploration, la liste des événements de la
    fiche est exactement celle-ci : lancement, injection et années en orbite,
    chacun avec ses points et son calcul. Les autres événements du GCAT (fin de
    phase, fin d'activité) ne comptent pas pour les points et ne sont pas listés.
    """
    exploration = payload.get("exploration") or {}
    events = []
    for item in exploration.get("events", []):
        events.append({
            "day": item["day"],
            "date": item["date"],
            "label": item["label"],
            "source": "classement exploration",
            "note": item["detail"],
            "points": item["points"],
        })
    return events


def mass_note(payload: dict) -> str:
    """Précision sur la masse affichée : correction NSSDCA, ou rien."""
    override = orbital_mass_override(payload.get("name", ""))
    if override and payload["mass_corrected"] != payload["mass_gcat"]:
        return (
            f"masse orbitale publiée par la {override['source']} ; "
            f"le champ Mass du GCAT donne {payload['mass_gcat'] or '—'} kg"
        )
    if payload["mass_corrected"] is None:
        return "masse inconnue au catalogue (0 ou absente dans Mass)"
    return "champ Mass de satcat.tsv"


def build_payload_pages(
    payloads: Iterable[dict],
    launches: list[dict],
    links,
    env,
    out_dir: Path,
    base: dict,
) -> list[str]:
    """Écrit `charges/cu-<jcat>.html` pour chaque charge utile. Retourne les slugs."""
    folder = out_dir / "charges"
    folder.mkdir(parents=True, exist_ok=True)
    template = env.get_template("charge-utile.html")
    launch_by_tag = {item["tag"]: item for item in launches}

    slugs: list[str] = []
    for payload in payloads:
        launch = launch_by_tag.get(payload["launch"])
        slug = payload_slug(payload["jcat"])
        html = template.render(
            root="../",
            page_path=f"charges/cu-{slug}.html",
            active="data",
            tab="charges-utiles",
            payload=payload,
            launch=launch,
            events=(exploration_events(payload) if payload.get("exploration")
                    else payload_events(payload, launch)),
            mass_note=mass_note(payload),
            **base,
        )
        (folder / f"cu-{slug}.html").write_text(html, encoding="utf-8")
        slugs.append(slug)
    return slugs
