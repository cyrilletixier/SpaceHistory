"""Pages de pays : regroupement par code de pays (LVState) et caractéristiques dérivées.

Chaque code de pays du GCAT (champ `LVState` de `launchlog.tsv`) donne une page
de détail `_site/pays/pays-<slug>.html`. Le nom affiché est la traduction du code
par la table de référence `orgs.tsv` (`Translator.state`) : aucun libellé n'est
écrit à la main, et le code brut — accompagné du nom complet du catalogue —
reste accessible en infobulle. Un code absent des tables de référence s'affiche
tel quel et le journal du build le signale.

Rappel : `LVState` est le pays de l'engin porteur, pas celui du propriétaire
du satellite (`SatState`). Les États restent ceux du catalogue : URSS, Russie
et Ukraine sont des lignes distinctes.

Les caractéristiques sont toutes dérivées des règles déjà appliquées ailleurs :

- **statut** : succès / échecs / indéterminés, d'après `launch_outcome` ;
- **taux** : succès / (succès + échecs) — les codes `NS`, `NF`, `XS` restent hors
  du dénominateur, comme dans les classements ;
- **masse** : la plus lourde somme de masses **connues** mise en orbite par un
  seul tir de ce pays ; une masse inconnue reste une absence, jamais un zéro ;
- **site, lanceur et agence** les plus fréquents : comptés sur les vols,
  pas sur les objets.
"""

from __future__ import annotations

import unicodedata
from collections import Counter

from .constants import UNKNOWN_CODES
from .payloads import orbit_rank

ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
FALLBACK_SLUG = "pays"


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


def country_slugs(labels: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Slug de chaque code de pays, collisions résolues et signalées.

    `labels` associe un code GCAT à son libellé traduit. Deux codes peuvent se
    réduire au même slug : la seconde occurrence reçoit un suffixe numérique.
    La résolution est déterministe (codes triés par libellé puis par code).
    """
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    collisions: list[str] = []

    for code in sorted(labels, key=lambda key: (labels[key].lower(), key)):
        label = labels[code]
        base = _slugify(label) or FALLBACK_SLUG
        slug, index = base, 2
        while slug in taken:
            slug = f"{base}-{index}"
            index += 1
        if slug != base:
            collisions.append(f"{label} [{code}] → {slug} (collision sur « {base} »)")
        taken.add(slug)
        mapping[code] = slug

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


def describe_country(
    launches: list[dict],
    country_code: str,
    traducteur,
) -> dict:
    """Statistiques d'un pays pour la page de détail et le classement."""
    # Filtrer les lancements de ce pays
    group = [item for item in launches if item.get("country_code") == country_code]
    if not group:
        return {}

    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))

    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    unknown = statuses.get("inconnu", 0)
    known = successes + failures

    # Nom et détail depuis le traducteur
    name = traducteur.state(country_code) or country_code
    detail = traducteur.state_detail(country_code) or ""

    # Compteurs
    sites: Counter = Counter()
    site_codes: dict[str, str] = {}
    launchers: Counter = Counter()
    agencies: Counter = Counter()
    destinations: Counter = Counter()

    for item in group:
        if item.get("site"):
            sites[item["site"]] += 1
            site_codes.setdefault(item["site"], item["site_code"])
        if item.get("launcher"):
            launchers[item["launcher"]] += 1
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
    top_launcher, top_launcher_count = _most_common(launchers)
    top_agency, top_agency_count = _most_common(agencies)
    top_destination, top_destination_count = _nearest_orbit(destinations)

    return {
        "code": country_code,
        "name": name,
        "detail": detail,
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
        "top_site": top_site,
        "top_site_code": site_codes.get(top_site, ""),
        "top_site_count": top_site_count,
        "top_launcher": top_launcher,
        "top_launcher_count": top_launcher_count,
        "top_agency": top_agency,
        "top_agency_count": top_agency_count,
        "top_destination": top_destination,
        "top_destination_count": top_destination_count,
        "max_mass": heaviest[0] if heaviest else None,
        "max_mass_tag": heaviest[1] if heaviest else "",
    }


def build_country_pages(
    launches: list[dict],
    traducteur,
    out_dir,
    root: str = "",
    launcher_slugs: dict[str, str] | None = None,
    agency_slugs: dict[str, str] | None = None,
    site_slugs: dict[str, str] | None = None,
) -> tuple[list[dict], list[str]]:
    """Génère les pages de détail des pays.

    Retourne (pages, collisions) où pages est la liste des objets de stats
    (avec slug) et collisions la liste des messages de collision.
    """
    from jinja2 import Environment, FileSystemLoader, select_autoescape
    from pathlib import Path

    # Grouper par code de pays
    by_code: dict[str, list[dict]] = {}
    for item in launches:
        code = (item.get("country_code") or "").strip()
        if code:
            by_code.setdefault(code, []).append(item)

    # Libellés traduits
    labels = {
        code: traducteur.state(code) or code
        for code in by_code.keys()
    }

    # Slugs avec résolution de collisions
    mapping, collisions = country_slugs(labels)

    # Préparer l'environnement Jinja
    templates_dir = Path(__file__).resolve().parent.parent / "templates"
    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )

    pages = []
    for code, group in by_code.items():
        slug = mapping[code]
        stats = describe_country(launches, code, traducteur)
        stats["slug"] = slug

        # Ajouter les slugs pour les liens croisés
        if launcher_slugs and stats.get("top_launcher"):
            stats["top_launcher_slug"] = launcher_slugs.get(stats["top_launcher"], "")
        if agency_slugs and stats.get("top_agency"):
            stats["top_agency_slug"] = agency_slugs.get(stats["top_agency"], "")
        if site_slugs and stats.get("top_site"):
            stats["top_site_slug"] = site_slugs.get(stats["top_site"], "")

        page_path = f"pays/pays-{slug}.html"
        target = Path(out_dir) / page_path
        target.parent.mkdir(parents=True, exist_ok=True)

        target.write_text(
            env.get_template("pays.html").render(
                country=stats,
                root=root,
                page_path=page_path,
                active="rankings",
            ),
            encoding="utf-8",
        )
        pages.append(stats)

    return pages, collisions
