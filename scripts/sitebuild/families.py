"""Pages de famille de lanceur : regroupement par `LV_Family` et caractéristiques dérivées.

Chaque famille de lanceur du GCAT (champ `LV_Family` de `launchlog.tsv`) donne une page
de détail `_site/familles/famille-<slug>.html`. Le nom affiché est celui du champ,
sans traduction (le GCAT ne publie pas de table de libellés pour les familles) :
le code brut reste accessible en infobulle.

Le regroupement se fait sur la **valeur** de `LV_Family` à l'identique : aucune
famille n'est recomposée à la main. Par convention GCAT, « Ariane » couvre
Ariane 1 à 4, et « Ariane5 » couvre Ariane 5 et 6.

Les caractéristiques sont toutes dérivées des règles déjà appliquées ailleurs :

- **statut** : succès / échecs / indéterminés, d'après `launch_outcome` ;
- **taux** : succès / (succès + échecs) — les codes `NS`, `NF`, `XS` restent hors
  du dénominateur, comme dans les classements ;
- **masse lancée** : somme des masses **connues** mises en orbite par les tirs de
  la famille ; le `0` de remplissage du GCAT reste une absence, jamais un zéro ;
- **variantes (LV_Type)** : tableau des lanceurs de cette famille, avec lien vers
  leur page de détail (`lanceurs/fusee-<slug>.html`) ;
- **agences et sites les plus fréquents** : comptés sur les vols, pas sur les
  objets, pour qu'une mission à sept charges utiles ne pèse pas sept fois.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from pathlib import Path

from .constants import UNKNOWN_CODES
from .gcat import Translator
from .launchers import launcher_slugs
from .payloads import orbit_rank
from .rendering import render
from .yearly import yearly_rows


ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
FALLBACK_SLUG = "famille"


def family_slug(name: str) -> str:
    """Slug d'URL d'un nom de famille : minuscules, séparateurs → tirets.

    Les accents sont retirés (NFKD) et tout caractère hors `a-z0-9` sert de
    séparateur : `Ariane 5` → `ariane-5`, `Long March` → `long-march`.
    Aucun slug n'est écrit à la main : il est recalculé à chaque build.
    """
    folded = unicodedata.normalize("NFKD", (name or "").strip())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    slug_parts = []
    for char in folded.lower():
        if char in ALPHABET:
            slug_parts.append(char)
        elif slug_parts and slug_parts[-1] != "-":
            slug_parts.append("-")
    return "".join(slug_parts).strip("-") or FALLBACK_SLUG


def family_slugs(names: list[str]) -> tuple[dict[str, str], list[str]]:
    """Slug de chaque nom de famille, collisions résolues et signalées."""
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    collisions: list[str] = []

    for name in sorted(names, key=lambda value: value.lower()):
        base = family_slug(name) or FALLBACK_SLUG
        slug, index = base, 2
        while slug in taken:
            slug = f"{base}-{index}"
            index += 1
        if slug != base:
            collisions.append(f"{name} → {slug} (collision sur « {base} »)")
        taken.add(slug)
        mapping[name] = slug

    return mapping, collisions


def _most_common(counter: Counter) -> tuple[str, int]:
    """Libellé le plus fréquent et son décompte, ou ("", 0) si vide."""
    if not counter:
        return "", 0
    return counter.most_common(1)[0]


def _nearest_orbit(counter: Counter) -> tuple[str, int]:
    """Destination la plus fréquente, la plus proche gagnant à égalité."""
    if not counter:
        return "", 0
    label, count = sorted(
        counter.items(), key=lambda item: (-item[1], orbit_rank(item[0]))
    )[0]
    return label, count


def describe_variant(name: str, slug: str, group: list[dict]) -> dict:
    """Une ligne du tableau des variantes d'une famille."""
    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))
    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    known = successes + failures

    return {
        "name": name,
        "slug": slug,
        "attempts": len(group),
        "successes": successes,
        "failures": failures,
        "unknown": statuses.get("inconnu", 0),
        "rate": (100 * successes / known) if known else None,
        "objects": sum(item["objects"] for item in group),
        "first_date": ordered[0]["date"],
        "first_tag": ordered[0]["tag"],
        "last_date": ordered[-1]["date"],
        "last_tag": ordered[-1]["tag"],
    }


def describe_family(
    name: str, slug: str, group: list[dict], rocket_slugs: dict[str, str]
) -> dict:
    """Caractéristiques d'une famille de lanceur et tableau de ses variantes."""
    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))

    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    unknown = statuses.get("inconnu", 0)
    known = successes + failures

    agencies: Counter = Counter()
    agency_codes: dict[str, str] = {}
    sites: Counter = Counter()
    site_codes: dict[str, str] = {}
    destinations: Counter = Counter()
    by_variant: dict[str, list[dict]] = {}
    for item in group:
        if item["agency"]:
            agencies[item["agency"]] += 1
            agency_codes.setdefault(item["agency"], item.get("agency_code", ""))
        if item["site"]:
            sites[item["site"]] += 1
            site_codes.setdefault(item["site"], item.get("site_code", ""))
        for family in (item["destination"] or "").split(" · "):
            label = family.strip()
            if label:
                destinations[label] += 1
        variant = (item.get("launcher") or "").strip()
        if variant:
            by_variant.setdefault(variant, []).append(item)

    # Masse lancée : somme des masses connues
    masses = [item["mass_kg"] for item in group if item["mass_kg"]]

    years = [item["year"] for item in group if item["year"]]
    first_year = min(years) if years else None
    last_year = max(years) if years else None

    top_agency, top_agency_count = _most_common(agencies)
    top_site, top_site_count = _most_common(sites)
    top_destination, top_destination_count = _nearest_orbit(destinations)

    variants = [
        describe_variant(variant, rocket_slugs.get(variant, ""), rows)
        for variant, rows in by_variant.items()
    ]
    variants.sort(key=lambda row: (-row["attempts"], row["name"].lower()))

    return {
        "name": name,
        "code": name,
        "slug": slug,
        "attempts": len(group),
        "successes": successes,
        "failures": failures,
        "unknown": unknown,
        "rate": (100 * successes / known) if known else None,
        "objects": sum(item["objects"] for item in group),
        "mass": sum(masses) if masses else None,
        "mass_launches": len(masses),
        "crewed": sum(1 for item in group if item["crewed"]),
        "first_date": ordered[0]["date"],
        "first_tag": ordered[0]["tag"],
        "last_date": ordered[-1]["date"],
        "last_tag": ordered[-1]["tag"],
        "first_year": first_year,
        "last_year": last_year,
        "active_years": (last_year - first_year + 1) if first_year else None,
        "top_agency": top_agency,
        "top_agency_code": agency_codes.get(top_agency, ""),
        "top_agency_count": top_agency_count,
        "top_site": top_site,
        "top_site_code": site_codes.get(top_site, ""),
        "top_site_count": top_site_count,
        "top_destination": top_destination,
        "top_destination_count": top_destination_count,
        "variants": variants,
        "rows": list(reversed(ordered)),
        "yearly": yearly_rows(group, "famille", slug),
    }


def build_family_pages(
    launches: list[dict],
    rocket_slugs: dict[str, str],
    out_dir: Path,
    root: str,
    env,
) -> list[str]:
    """Génère une page par valeur distincte de `LV_Family`, retourne la liste des slugs."""
    # Familles distinctes
    family_names = sorted({item["family"] for item in launches if item.get("family")})

    mapping, collisions = family_slugs(family_names)
    for collision in collisions:
        print(f"::warning::slug de famille en collision — {collision}")

    slugs = []
    for name in family_names:
        slug = mapping[name]
        slugs.append(slug)
        group = [item for item in launches if item.get("family") == name]
        family_data = describe_family(name, slug, group, rocket_slugs)
        page_path = f"familles/famille-{slug}.html"
        render(
            env,
            "famille.html",
            out_dir / page_path,
            root=root,
            page_path=page_path,
            active="data",
            tab="familles",
            family=family_data,
        )

    return slugs