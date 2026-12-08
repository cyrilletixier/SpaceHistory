"""Pages de pays : regroupement par `LVState` et caractéristiques dérivées.

Chaque code de pays du GCAT (champ `LVState` de `launchlog.tsv`) donne une page
de détail `_site/pays/pays-<slug>.html`. Le nom affiché vient de
`data/lookups/pays.tsv` (libellé lisible en français, écrit à la main et relu) ;
à défaut, il est la traduction du code par `orgs.tsv` (`Translator.pays_label`).
Le pays de rattachement (ex. URSS → Russie) et le nom complet du catalogue
restent accessibles en infobulle. Un code absent des tables s'affiche tel quel.

Le regroupement se fait sur le **code** de pays, pas sur son libellé : URSS (`SU`),
Russie (`RU`) et Ukraine (`UA`) restent des pages distinctes, comme elles restent
des lignes distinctes dans `classements/pays.html`.

Les caractéristiques sont toutes dérivées des règles déjà appliquées ailleurs :

- **statut** : succès / échecs / indéterminés, d'après `launch_outcome` ;
- **taux** : succès / (succès + échecs) — les codes `NS`, `NF`, `XS` restent hors
  du dénominateur, comme dans les classements ;
- **masse lancée** : somme des masses **connues** mises en orbite par les tirs du
  pays ; le `0` de remplissage du GCAT reste une absence, jamais un zéro ;
- **site, lanceur et agence les plus fréquents** : comptés sur les vols, pas sur
  les objets, pour qu'une mission à sept charges utiles ne pèse pas sept fois.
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


ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
FALLBACK_SLUG = "pays"


def country_slug(code: str, translator: Translator | None = None) -> str:
    """Slug d'URL d'un code de pays : minuscules, séparateurs → tirets.

    Si un traducteur est fourni, on utilise le libellé traduit comme base
    (plus lisible). Sinon on utilise le code brut. Les accents sont retirés
    (NFKD) et tout caractère hors `a-z0-9` sert de séparateur.
    """
    if translator:
        label = translator.pays_label(code) or code
    else:
        label = code
    folded = unicodedata.normalize("NFKD", (label or "").strip())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    slug_parts = []
    for char in folded.lower():
        if char in ALPHABET:
            slug_parts.append(char)
        elif slug_parts and slug_parts[-1] != "-":
            slug_parts.append("-")
    return "".join(slug_parts).strip("-") or FALLBACK_SLUG


def country_slugs(
    codes: list[str], translator: Translator | None = None
) -> tuple[dict[str, str], list[str]]:
    """Slug de chaque code de pays, collisions résolues et signalées."""
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    collisions: list[str] = []

    def sort_key(code: str) -> tuple[str, str]:
        label = translator.pays_label(code) if translator else code
        return (label.lower(), code)

    for code in sorted(codes, key=sort_key):
        base = country_slug(code, translator) or FALLBACK_SLUG
        slug, index = base, 2
        while slug in taken:
            slug = f"{base}-{index}"
            index += 1
        if slug != base:
            label = translator.pays_label(code) if translator else code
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


def _top_items(counter: Counter, codes: dict[str, str], limit: int = 10) -> list[dict]:
    """Retourne les N éléments les plus fréquents avec leur code et décompte."""
    result = []
    for label, count in counter.most_common(limit):
        result.append({
            "name": label,
            "code": codes.get(label, ""),
            "count": count,
        })
    return result


def describe_country(
    launches: list[dict], country_code: str, slug: str, translator: Translator
) -> dict:
    """Caractéristiques d'un pays et ses tirs, du plus récent au plus ancien."""
    group = [item for item in launches if item.get("country_code") == country_code]
    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))

    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    unknown = statuses.get("inconnu", 0)
    known = successes + failures

    sites: Counter = Counter()
    site_codes: dict[str, str] = {}
    launchers: Counter = Counter()
    launcher_codes: dict[str, str] = {}
    agencies: Counter = Counter()
    agency_codes: dict[str, str] = {}
    destinations: Counter = Counter()
    for item in group:
        if item["site"]:
            sites[item["site"]] += 1
            site_codes.setdefault(item["site"], item.get("site_code", ""))
        if item["launcher"]:
            launchers[item["launcher"]] += 1
            launcher_codes.setdefault(item["launcher"], item.get("launcher", ""))
        if item["agency"]:
            agencies[item["agency"]] += 1
            agency_codes.setdefault(item["agency"], item.get("agency_code", ""))
        for family in (item["destination"] or "").split(" · "):
            label = family.strip()
            if label:
                destinations[label] += 1

    # Masse lancée : somme des masses connues
    masses = [item["mass_kg"] for item in group if item["mass_kg"]]

    years = [item["year"] for item in group if item["year"]]
    first_year = min(years) if years else None
    last_year = max(years) if years else None

    top_site, top_site_count = _most_common(sites)
    top_launcher, top_launcher_count = _most_common(launchers)
    top_agency, top_agency_count = _most_common(agencies)
    top_destination, top_destination_count = _nearest_orbit(destinations)

    # Top N pour les tableaux
    top_launchers = _top_items(launchers, launcher_codes)
    top_sites = _top_items(sites, site_codes)
    top_agencies = _top_items(agencies, agency_codes)

    return {
        "code": country_code,
        "name": translator.pays_label(country_code) or country_code,
        "detail": translator.pays_detail(country_code),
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
        "first_date": ordered[0]["date"] if ordered else "—",
        "first_tag": ordered[0]["tag"] if ordered else "",
        "last_date": ordered[-1]["date"] if ordered else "—",
        "last_tag": ordered[-1]["tag"] if ordered else "",
        "first_year": first_year,
        "last_year": last_year,
        "active_years": (last_year - first_year + 1) if first_year else None,
        "top_site": top_site,
        "top_site_code": site_codes.get(top_site, ""),
        "top_site_count": top_site_count,
        "top_launcher": top_launcher,
        "top_launcher_code": launcher_codes.get(top_launcher, ""),
        "top_launcher_count": top_launcher_count,
        "top_agency": top_agency,
        "top_agency_code": agency_codes.get(top_agency, ""),
        "top_agency_count": top_agency_count,
        "top_destination": top_destination,
        "top_destination_count": top_destination_count,
        "top_launchers": top_launchers,
        "top_sites": top_sites,
        "top_agencies": top_agencies,
        "rows": list(reversed(ordered)),
    }


def build_country_pages(
    launches: list[dict],
    translator: Translator,
    out_dir: Path,
    root: str,
    env,
) -> list[str]:
    """Génère une page par code de pays distinct, retourne la liste des slugs."""
    # Codes de pays distincts (LVState)
    country_codes = sorted({item["country_code"] for item in launches if item.get("country_code")})

    mapping, collisions = country_slugs(country_codes, translator)
    for collision in collisions:
        print(f"::warning::slug de pays en collision — {collision}")

    slugs = []
    for code in country_codes:
        slug = mapping[code]
        slugs.append(slug)
        country_data = describe_country(launches, code, slug, translator)
        page_path = f"pays/pays-{slug}.html"
        render(
            env,
            "pays.html",
            out_dir / page_path,
            root=root,
            page_path=page_path,
            active="data",
            tab="pays",
            country=country_data,
        )

    return slugs