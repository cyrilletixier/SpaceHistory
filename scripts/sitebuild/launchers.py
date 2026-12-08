"""Pages de lanceur : regroupement par `LV_Type` et caractéristiques dérivées.

Chaque valeur distincte de `LV_Type` (le lanceur, tel que le GCAT le nomme)
donne une page de détail. Le regroupement se fait **à l'identique** : aucune
famille n'est recomposée à la main, donc Soyouz-U et Soyouz-FG restent deux
pages, comme URSS et Russie restent deux États dans les classements.

Le GCAT ne publie pas de table de libellés pour les lanceurs : le nom affiché
est celui du champ, sans traduction, et le code GCAT (le même) reste accessible
en infobulle. Rien n'est donc inventé ici — on ne fait que compter.

Les caractéristiques sont toutes dérivées des règles déjà appliquées ailleurs :

- **statut** : succès / échecs / indéterminés, d'après `launch_outcome` ;
- **taux** : succès / (succès + échecs) — les codes `NS`, `NF`, `XS` restent hors
  du dénominateur, comme dans les classements ;
- **vols habités** : 2e caractère du champ `Type` = `H` (voir `payloads.is_crewed`),
  agrégé par vol ;
- **masse** : la plus lourde somme de masses **connues** mise en orbite par un
  seul tir ; une masse inconnue reste une absence, jamais un zéro ;
- **destination** et **site** les plus fréquents : comptés sur les vols, pas sur
  les objets, pour qu'une mission à sept charges utiles ne pèse pas sept fois.
"""

from __future__ import annotations

import unicodedata
from collections import Counter

from .payloads import orbit_rank
from .yearly import yearly_rows

ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
FALLBACK_SLUG = "lanceur"


def launcher_slug(name: str) -> str:
    """Slug d'URL d'un nom de lanceur : minuscules, séparateurs → tirets.

    Les accents sont retirés (NFKD) et tout caractère hors `a-z0-9` sert de
    séparateur : `Soyuz 2.1a` → `soyuz-21a`, `R-7 (Sputnik)` → `r-7-sputnik`.
    Aucun slug n'est écrit à la main : il est recalculé à chaque build, donc
    une correction de nom côté GCAT suit automatiquement.
    """
    folded = unicodedata.normalize("NFKD", (name or "").strip())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    slug: list[str] = []
    for char in folded.lower():
        if char in ALPHABET:
            slug.append(char)
        elif slug and slug[-1] != "-":
            slug.append("-")
    return "".join(slug).strip("-")


def launcher_slugs(names: list[str]) -> tuple[dict[str, str], list[str]]:
    """Slug de chaque nom de lanceur, collisions résolues et signalées.

    Deux libellés différents peuvent se réduire au même slug (`Soyuz 2.1a` et
    `Soyuz 2-1a`) : la seconde occurrence reçoit un suffixe numérique plutôt que
    d'écraser la première page. La résolution est déterministe (noms triés), et
    chaque collision est remontée pour que le journal du build la montre.
    """
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    collisions: list[str] = []

    for name in sorted(names, key=lambda value: value.lower()):
        base = launcher_slug(name) or FALLBACK_SLUG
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
    """Destination la plus fréquente, la plus proche gagnant à égalité.

    À nombre de vols égal, on affiche la destination la plus proche de la Terre
    plutôt qu'un ordre alphabétique arbitraire.
    """
    if not counter:
        return "", 0
    label, count = sorted(
        counter.items(), key=lambda item: (-item[1], orbit_rank(item[0]))
    )[0]
    return label, count


def describe_launcher(name: str, slug: str, group: list[dict]) -> dict:
    """Caractéristiques d'un lanceur et ses tirs, du plus récent au plus ancien."""
    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))

    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    unknown = statuses.get("inconnu", 0)
    known = successes + failures

    sites: Counter = Counter()
    site_codes: dict[str, str] = {}
    destinations: Counter = Counter()
    countries: Counter = Counter()
    country_codes: dict[str, str] = {}
    families: Counter = Counter()
    for item in group:
        if item["site"]:
            sites[item["site"]] += 1
            site_codes.setdefault(item["site"], item["site_code"])
        for family in (item["destination"] or "").split(" · "):
            label = family.strip()
            if label:
                destinations[label] += 1
        if item["country"]:
            countries[item["country"]] += 1
            country_codes.setdefault(item["country"], item["country_code"])
        if item["family"]:
            families[item["family"]] += 1

    # Masse maximale : la plus lourde somme **connue** d'un seul tir. Un vol dont
    # aucune masse n'est connue ne peut pas gagner ce maximum, et ne le tire pas
    # vers zéro non plus.
    masses = [(item["mass_kg"], item["tag"]) for item in group if item["mass_kg"]]
    heaviest = max(masses, key=lambda pair: pair[0]) if masses else None
    top_site, top_site_count = _most_common(sites)
    top_destination, top_destination_count = _nearest_orbit(destinations)
    top_country, top_country_count = _most_common(countries)
    top_family, top_family_count = _most_common(families)

    years = [item["year"] for item in group if item["year"]]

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
        "crewed": sum(1 for item in group if item["crewed"]),
        "first_date": ordered[0]["date"],
        "first_tag": ordered[0]["tag"],
        "last_date": ordered[-1]["date"],
        "last_tag": ordered[-1]["tag"],
        "first_year": min(years) if years else None,
        "last_year": max(years) if years else None,
        "max_mass": heaviest[0] if heaviest else None,
        "max_mass_tag": heaviest[1] if heaviest else "",
        "top_site": top_site,
        "top_site_code": site_codes.get(top_site, ""),
        "top_site_count": top_site_count,
        "top_destination": top_destination,
        "top_destination_count": top_destination_count,
        "country": top_country,
        "country_code": country_codes.get(top_country, ""),
        "country_slug": launcher_slug(top_country) if top_country else "",
        "country_count": top_country_count,
        "family": top_family,
        "family_slug": launcher_slug(top_family) if top_family else "",
        "family_count": top_family_count,
        "rows": list(reversed(ordered)),
        "yearly": yearly_rows(group, "lanceur", slug),
    }


def build_launcher_pages(launches: list[dict]) -> tuple[list[dict], list[str]]:
    """Une page par valeur distincte de `LV_Type`, de la plus utilisée à la moins.

    Retourne les pages et les collisions de slug constatées, pour que le journal
    du build les affiche : une page qui en écrase une autre serait invisible
    autrement.
    """
    by_name: dict[str, list[dict]] = {}
    for item in launches:
        name = (item.get("launcher") or "").strip()
        if name:
            by_name.setdefault(name, []).append(item)

    mapping, collisions = launcher_slugs(list(by_name))
    pages = [
        describe_launcher(name, mapping[name], group)
        for name, group in by_name.items()
    ]
    pages.sort(key=lambda page: (-page["attempts"], page["name"].lower()))
    return pages, collisions