"""Points par lancement : décollage, mise en orbite, et totaux par lanceur et par famille.

Formules (demandées par Cyrille, arrondies à 2 décimales à chaque étape) :

- point décollage = (1 + 0,1 × racine cubique de la poussée au décollage, en kN)
  × coef destination × coef réussite décollage ;
- point mise en orbite = (1 + 0,1 × racine cubique de la masse de charge utile, en kg)
  × coef destination × coef réussite charge utile ;
- total d'un lancement = point décollage + point mise en orbite ;
- total d'un lanceur (ou d'une famille) = somme des totaux de ses lancements.

Hypothèses (à relire, elles ne figurent pas dans la demande d'origine) :

- « puissance des moteurs » = `TO_Thrust` de `lv.tsv`, en kN : c'est la seule
  donnée de puissance disponible. Un lanceur sans poussée renseignée compte 0
  pour cette racine, donc seulement le « 1 » de la formule (aucune donnée n'est
  inventée). Idem pour une masse de charge utile inconnue.
- réussite décollage : `OS`/`DS` = 1, `OF` = 0,1. Réussite charge utile : 1 et
  0,01. Un lancement dont l'issue est inconnue (`inconnu`) n'a aucun point : on
  ne tranche pas une issue qui ne l'est pas.
- destination : famille de la **destination visée**, lue dans `OpOrbit` de
  toutes les charges du vol, y compris celles perdues (`ftocat.tsv`). Si un vol
  en a plusieurs, c'est la plus lointaine qui compte. Correspondance des codes
  GCAT vers les destinations de la demande : voir `DESTINATION_OF_CODE`.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .gcat import read_gcat_tsv

# Coefficients de destination, tels que donnés par Cyrille.
DESTINATION_COEF = {
    "SUB": 0.3,
    "LEO": 1.0,
    "GTO": 1.2,
    "GEO": 1.4,
    "LUNE": 1.5,
    "SS": 1.8,
}

# Code `OpOrbit` (partie avant la barre oblique) → destination de la demande.
# Les codes sans équivalent exact sont rangés dans la destination la plus
# proche, et le journal du build les liste pour que ce choix reste visible :
#   MEO, HEO → GTO (entre LEO et GEO) ; VHEO → GEO ;
#   ATM (échec dans l'atmosphère) et TA → SUB (pas d'orbite visée atteinte).
DESTINATION_OF_CODE = {
    "SO": "SUB",
    "ATM": "SUB",
    "TA": "SUB",
    "LEO": "LEO",
    "LLEO": "LEO",
    "MEO": "GTO",
    "HEO": "GTO",
    "GTO": "GTO",
    "VHEO": "GEO",
    "GEO": "GEO",
    "GSO": "GEO",
    "CLO": "LUNE",
    "LLO": "LUNE",
    "LMO": "LUNE",
    "LSO": "LUNE",
    "EEO": "SS",
    "HCO": "SS",
    "DSO": "SS",
}

# Coefficients de réussite.
LIFTOFF_COEF = {"succès": 1.0, "échec": 0.1}
PAYLOAD_COEF = {"succès": 1.0, "échec": 0.01}


def read_thrust(data_dir: Path) -> dict[str, float]:
    """Lit `lv.tsv` : LV_Name → poussée au décollage en kN (absente si non renseignée)."""
    path = data_dir / "lv.tsv"
    if not path.exists():
        return {}
    table = read_gcat_tsv(path)
    name_at = table.col("LV_Name", "LV_Type")
    thrust_at = table.col("TO_Thrust")
    if name_at < 0 or thrust_at < 0:
        return {}
    thrust: dict[str, float] = {}
    for row in table.rows:
        name = table.cell(row, name_at).strip()
        raw = table.cell(row, thrust_at).strip()
        try:
            value = float(raw)
        except ValueError:
            continue
        if name and value > 0:
            thrust[name] = value
    return thrust


def destination_of(codes: list[str]) -> tuple[str, float] | None:
    """Destination la plus lointaine parmi les codes `OpOrbit` d'un vol.

    Retourne (destination, coefficient), ou None si aucun code n'est connu.
    """
    best: tuple[str, float] | None = None
    for raw in codes:
        base = (raw or "").strip().upper().split("/")[0]
        label = DESTINATION_OF_CODE.get(base)
        if label is None:
            continue
        coef = DESTINATION_COEF[label]
        if best is None or coef > best[1]:
            best = (label, coef)
    return best


def cube_root_term(value: float | None) -> float:
    """1 + 0,1 × racine cubique ; une valeur absente compte 0 dans la racine."""
    root = value ** (1 / 3) if value and value > 0 else 0.0
    return 1 + 0.1 * root


def attach_points(
    launches: list[dict], payloads: list[dict], thrust: dict[str, float]
) -> dict[str, Counter]:
    """Ajoute à chaque lancement ses points. Retourne les comptes utiles au journal.

    Une destination absente du GCAT est déduite du lanceur (voir plus bas).

    Champs ajoutés : `thrust_kn`, `destination_points` (libellé), `points_liftoff`,
    `points_orbit`, `points` (total arrondi à 2 décimales).
    """
    by_tag: dict[str, list[dict]] = {}
    for payload in payloads:
        by_tag.setdefault(payload["launch"], []).append(payload)

    report: Counter = Counter()
    known: dict[str, tuple[str, float] | None] = {}
    for item in launches:
        group = by_tag.get(item["tag"], [])
        known[item["tag"]] = destination_of([payload["orbit_code"] for payload in group])

    # Un vol sans aucune charge catalogouée (lancements récents, ou vols anciens
    # non catalogués) n'a pas de destination dans le GCAT : on prend la plus
    # fréquente pour ce lanceur, et LEO à défaut. Le journal compte ces cas.
    per_launcher: dict[str, Counter] = {}
    for item in launches:
        dest = known[item["tag"]]
        if dest is not None:
            per_launcher.setdefault(item["launcher"], Counter())[dest[0]] += 1

    for item in launches:
        group = by_tag.get(item["tag"], [])
        dest = known[item["tag"]]
        if dest is None:
            counts = per_launcher.get(item["launcher"])
            label = counts.most_common(1)[0][0] if counts else "LEO"
            dest = (label, DESTINATION_COEF[label])
            report["destination déduite du lanceur"] += 1
        dest_label, dest_coef = dest

        status = item["status"]
        thrust_kn = thrust.get(item["launcher"])
        item["thrust_kn"] = thrust_kn
        if thrust_kn is None:
            report["poussée absente de lv.tsv"] += 1

        mass = item.get("mass_kg")
        if mass is None:
            report["masse de charge utile inconnue"] += 1

        if dest_coef is None or status not in LIFTOFF_COEF:
            item["destination_points"] = dest_label
            item["points_liftoff"] = 0.0
            item["points_orbit"] = 0.0
            item["points"] = 0.0
            if status not in LIFTOFF_COEF:
                report["issue inconnue, non notés"] += 1
            continue

        liftoff = round(
            cube_root_term(thrust_kn) * dest_coef * LIFTOFF_COEF[status], 2
        )
        orbit = round(
            cube_root_term(mass) * dest_coef * PAYLOAD_COEF[status], 2
        )
        item["destination_points"] = dest_label
        item["points_liftoff"] = liftoff
        item["points_orbit"] = orbit
        item["points"] = round(liftoff + orbit, 2)

    return report


def check_destinations(payloads: list[dict]) -> Counter:
    """Codes `OpOrbit` absents de la correspondance (à signaler, pas à deviner)."""
    unmapped: Counter = Counter()
    for payload in payloads:
        base = (payload["orbit_code"] or "").strip().upper().split("/")[0]
        if base and base not in DESTINATION_OF_CODE:
            unmapped[base] += 1
    return unmapped

