"""Pages de site : regroupement par `Launch_Site` et caractéristiques dérivées.

Chaque code de site du GCAT (champ `Launch_Site` de `launchlog.tsv`) donne une page
de détail `_site/sites/site-<slug>.html`. Le nom affiché est la traduction du code
par la table de référence `sites.tsv` (`Translator.site`) : aucun libellé n'est
écrit à la main, et le code brut — accompagné du nom complet du catalogue —
reste accessible en infobulle. Un code absent des tables de référence s'affiche
tel quel et le journal du build le signale.

Le regroupement se fait sur le **code** de site, pas sur son libellé, donc deux
codes qui partagent un même nom (ex. Plesetsk : `GIK-1`, `GNIIP`, `GNIIP1`,
`GIK-5`…) restent des pages distinctes, comme ils restent des lignes distinctes
dans `classements/sites.html`.

Les caractéristiques sont toutes dérivées des règles déjà appliquées ailleurs :

- **statut** : succès / échecs / indéterminés, d'après `launch_outcome` ;
- **taux** : succès / (succès + échecs) — les codes `NS`, `NF`, `XS` restent hors
  du dénominateur, comme dans les classements ;
- **masse lancée** : somme des masses **connues** mises en orbite par les tirs du
  site ; le `0` de remplissage du GCAT reste une absence, jamais un zéro ;
- **lanceur, agence et destination les plus fréquents** : comptés sur les vols,
  pas sur les objets, pour qu'une mission à sept charges utiles ne pèse pas
  sept fois.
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
FALLBACK_SLUG = "site"


def site_slug(code: str, translator: Translator | None = None) -> str:
    """Slug d'URL d'un code de site : minuscules, séparateurs → tirets.

    Si un traducteur est fourni, on utilise le libellé traduit comme base
    (plus lisible). Sinon on utilise le code brut. Les accents sont retirés
    (NFKD) et tout caractère hors `a-z0-9` sert de séparateur.
    """
    if translator:
        label = translator.site(code) or code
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


def site_slugs(
    codes: list[str], translator: Translator | None = None
) -> tuple[dict[str, str], list[str]]:
    """Slug de chaque code de site, collisions résolues et signalées.

    Deux codes peuvent se réduire au même slug : la seconde occurrence reçoit
    un suffixe numérique plutôt que d'écraser la première page. La résolution
    est déterministe (codes triés par libellé puis par code).
    """
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    collisions: list[str] = []

    def sort_key(code: str) -> tuple[str, str]:
        label = translator.site(code) if translator else code
        return (label.lower(), code)

    for code in sorted(codes, key=sort_key):
        base = site_slug(code, translator) or FALLBACK_SLUG
        slug, index = base, 2
        while slug in taken:
            slug = f"{base}-{index}"
            index += 1
        if slug != base:
            label = translator.site(code) if translator else code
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


def describe_site(
    launches: list[dict], site_code: str, slug: str, translator: Translator
) -> dict:
    """Caractéristiques d'un site et ses tirs, du plus récent au plus ancien."""
    group = [item for item in launches if item.get("site_code") == site_code]
    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))

    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    unknown = statuses.get("inconnu", 0)
    known = successes + failures

    launchers: Counter = Counter()
    launcher_codes: dict[str, str] = {}
    agencies: Counter = Counter()
    agency_codes: dict[str, str] = {}
    destinations: Counter = Counter()
    for item in group:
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

    top_launcher, top_launcher_count = _most_common(launchers)
    top_agency, top_agency_count = _most_common(agencies)
    top_destination, top_destination_count = _nearest_orbit(destinations)

    return {
        "code": site_code,
        "name": translator.site(site_code) or site_code,
        "detail": translator.site_detail(site_code),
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
        "top_launcher": top_launcher,
        "top_launcher_code": launcher_codes.get(top_launcher, ""),
        "top_launcher_count": top_launcher_count,
        "top_agency": top_agency,
        "top_agency_code": agency_codes.get(top_agency, ""),
        "top_agency_count": top_agency_count,
        "top_destination": top_destination,
        "top_destination_count": top_destination_count,
        "rows": list(reversed(ordered)),
    }


def build_site_pages(
    launches: list[dict],
    translator: Translator,
    out_dir: Path,
    root: str,
    env,
) -> list[str]:
    """Génère une page par code de site distinct, retourne la liste des slugs."""
    # Codes de site distincts
    site_codes = sorted({item["site_code"] for item in launches if item.get("site_code")})

    mapping, collisions = site_slugs(site_codes, translator)
    for collision in collisions:
        print(f"::warning::slug de site en collision — {collision}")

    slugs = []
    for code in site_codes:
        slug = mapping[code]
        slugs.append(slug)
        site_data = describe_site(launches, code, slug, translator)
        page_path = f"sites/site-{slug}.html"
        render(
            env,
            "site.html",
            out_dir / page_path,
            root=root,
            page_path=page_path,
            active="data",
            tab="",
            site=site_data,
        )

    return slugs