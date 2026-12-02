"""Pages de famille de lanceurs : regroupement par LV_Family et caractéristiques dérivées.

Chaque valeur distincte de `LV_Family` (la famille de lanceurs, telle que le GCAT
la nomme dans `lv.tsv`) donne une page de détail
`_site/familles/famille-<slug>.html`. Le GCAT ne publie pas de table de libellés
pour les familles : le nom affiché est celui du champ, sans traduction, et le
code (identique) est rappelé en infobulle.

Le regroupement par famille permet de rassembler les variantes d'un même
lanceur (ex: Soyouz-U, Soyouz-FG, Soyouz-2.1a → famille "Soyouz").

Les caractéristiques sont toutes dérivées des règles déjà appliquées ailleurs :

- **statut** : succès / échecs / indéterminés, d'après `launch_outcome` ;
- **taux** : succès / (succès + échecs) — les codes `NS`, `NF`, `XS` restent hors
  du dénominateur, comme dans les classements ;
- **masse** : la plus lourde somme de masses **connues** mise en orbite par un
  seul tir de cette famille ; une masse inconnue reste une absence, jamais un zéro ;
- **variantes** : comptage par `LV_Type` au sein de la famille ;
- **site, agence et destination** les plus fréquents : comptés sur les vols.
"""

from __future__ import annotations

import unicodedata
from collections import Counter

from .constants import UNKNOWN_CODES
from .payloads import orbit_rank

ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
FALLBACK_SLUG = "famille"


def _slugify(text: str) -> str:
    """Slug d'URL : minuscules, accents retirés, séparateurs → tirets."""
    folded = unicodedata.normalize("NFKD", (text or "").strip())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    slug: list[str] = []
    for char in folded.lower():
        if char in ALPHABET:
            slug.append(char)
        elif slug and slug[-1] != "-":
            slug.append("-")
    return "".join(slug).strip("-")


def family_slugs(names: list[str]) -> tuple[dict[str, str], list[str]]:
    """Slug de chaque nom de famille, collisions résolues et signalées.

    Deux libellés différents peuvent se réduire au même slug : la seconde
    occurrence reçoit un suffixe numérique plutôt que d'écraser la première page.
    La résolution est déterministe (noms triés), et chaque collision est
    remontée pour que le journal du build la montre.
    """
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    collisions: list[str] = []

    for name in sorted(names, key=lambda value: value.lower()):
        base = _slugify(name) or FALLBACK_SLUG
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


def describe_family(
    launches: list[dict],
    family_name: str,
    traducteur,
) -> dict:
    """Statistiques d'une famille de lanceurs pour la page de détail."""
    # Filtrer les lancements de cette famille
    group = [item for item in launches if item.get("family") == family_name]
    if not group:
        return {}

    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))

    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    unknown = statuses.get("inconnu", 0)
    known = successes + failures

    # Variantes (LV_Type) au sein de la famille
    variants: Counter = Counter()
    sites: Counter = Counter()
    site_codes: dict[str, str] = {}
    agencies: Counter = Counter()
    destinations: Counter = Counter()

    for item in group:
        if item.get("launcher"):
            variants[item["launcher"]] += 1
        if item.get("site"):
            sites[item["site"]] += 1
            site_codes.setdefault(item["site"], item["site_code"])
        if item.get("agency"):
            agencies[item["agency"]] += 1
        for family in (item.get("destination") or "").split(" · "):
            label = family.strip()
            if label:
                destinations[label] += 1

    # Masse maximale : la plus lourde somme connue d'un seul tir
    masses = [(item["mass_kg"], item["tag"]) for item in group if item["mass_kg"]]
    heaviest = max(masses, key=lambda pair: pair[0]) if masses else None

    years = [item["year"] for item in group if item["year"]]
    first_year = min(years) if years else None
    last_year = max(years) if years else None

    top_site, top_site_count = _most_common(sites)
    top_agency, top_agency_count = _most_common(agencies)
    top_destination, top_destination_count = _nearest_orbit(destinations)

    # Variantes triées par nombre de vols
    variants_sorted = [
        {"name": name, "count": count}
        for name, count in variants.most_common()
    ]

    return {
        "name": family_name,
        "code": family_name,
        "attempts": len(group),
        "successes": successes,
        "failures": failures,
        "unknown": unknown,
        "rate": (100 * successes / known) if known else None,
        "objects": sum(item["objects"] for item in group),
        "first_date": ordered[0]["date"],
        "first_tag": ordered[0]["tag"],
        "last_date": ordered[-1]["date"],
        "last_tag": ordered[-1]["tag"],
        "first_year": first_year,
        "last_year": last_year,
        "variants": variants_sorted,
        "top_site": top_site,
        "top_site_code": site_codes.get(top_site, ""),
        "top_site_count": top_site_count,
        "top_agency": top_agency,
        "top_agency_count": top_agency_count,
        "top_destination": top_destination,
        "top_destination_count": top_destination_count,
        "max_mass": heaviest[0] if heaviest else None,
        "max_mass_tag": heaviest[1] if heaviest else "",
    }


def build_family_pages(
    launches: list[dict],
    traducteur,
    out_dir,
    root: str = "",
    launcher_slugs: dict[str, str] | None = None,
    agency_slugs: dict[str, str] | None = None,
    site_slugs: dict[str, str] | None = None,
) -> tuple[list[dict], list[str]]:
    """Génère les pages de détail des familles de lanceurs.

    Retourne (pages, collisions) où pages est la liste des objets de stats
    (avec slug) et collisions la liste des messages de collision.
    """
    from jinja2 import Environment, FileSystemLoader, select_autoescape
    from pathlib import Path

    # Grouper par famille
    by_family: dict[str, list[dict]] = {}
    for item in launches:
        family = (item.get("family") or "").strip()
        if family:
            by_family.setdefault(family, []).append(item)

    # Slugs avec résolution de collisions
    mapping, collisions = family_slugs(list(by_family.keys()))

    # Préparer l'environnement Jinja
    templates_dir = Path(__file__).resolve().parent.parent / "templates"
    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )

    pages = []
    for family, group in by_family.items():
        slug = mapping[family]
        stats = describe_family(launches, family, traducteur)
        stats["slug"] = slug

        # Ajouter les slugs pour les liens croisés
        if launcher_slugs:
            for variant in stats.get("variants", []):
                variant["slug"] = launcher_slugs.get(variant["name"], "")
        if agency_slugs and stats.get("top_agency"):
            stats["top_agency_slug"] = agency_slugs.get(stats["top_agency"], "")
        if site_slugs and stats.get("top_site"):
            stats["top_site_slug"] = site_slugs.get(stats["top_site"], "")

        page_path = f"familles/famille-{slug}.html"
        target = Path(out_dir) / page_path
        target.parent.mkdir(parents=True, exist_ok=True)

        target.write_text(
            env.get_template("famille.html").render(
                family=stats,
                root=root,
                page_path=page_path,
                active="rankings",
            ),
            encoding="utf-8",
        )
        pages.append(stats)

    return pages, collisions
