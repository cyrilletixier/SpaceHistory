"""Pages d'agence : regroupement par `Agency` et caractéristiques dérivées.

Chaque code d'agence du GCAT (champ `Agency` de `launchlog.tsv`) donne une page
de détail `agences/agence-<slug>.html`. Le nom affiché est la traduction du code
par la table de référence `orgs.tsv` (`Translator.org`) : aucun libellé n'est
écrit à la main, et le code brut — accompagné du nom complet du catalogue —
reste accessible en infobulle. Un code absent des tables de référence s'affiche
tel quel et le journal du build le signale.

Aucune entité n'est fusionnée : le regroupement se fait sur le **code** d'agence,
pas sur son libellé, donc l'URSS et la Russie restent deux pages, comme elles
restent deux lignes dans `classements/agences.html`.

Les caractéristiques sont toutes dérivées des règles déjà appliquées ailleurs :

- **statut** : succès / échecs / indéterminés, d'après `launch_outcome` ;
- **taux** : succès / (succès + échecs) — les codes `NS`, `NF`, `XS` restent hors
  du dénominateur, comme dans les classements ;
- **masse lancée** : somme des masses **connues** mises en orbite par les tirs de
  l'agence ; le `0` de remplissage du GCAT reste une absence, jamais un zéro ;
- **lanceur, site et destination les plus fréquents** : comptés sur les vols, pas
  sur les objets, pour qu'une mission à sept charges utiles ne pèse pas sept fois ;
- **tableau des lanceurs** : regroupement par `LV_Type` à l'identique — celui des
  pages de lanceur — dont les slugs sont repris tels quels, pour qu'un lien ne
  puisse pas désigner une autre page que celle du lanceur nommé.
"""

from __future__ import annotations

import unicodedata
from collections import Counter

from .launchers import launcher_slugs
from .payloads import orbit_rank

ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
FALLBACK_SLUG = "agence"


def agency_slug(name: str) -> str:
    """Slug d'URL d'un nom d'agence : minuscules, séparateurs → tirets.

    Les accents sont retirés (NFKD) et tout caractère hors `a-z0-9` sert de
    séparateur : `Centre national d'études spatiales` → `centre-national-d-etudes-
    spatiales`, `NASA/USAF` → `nasa-usaf`. Aucun slug n'est écrit à la main : il
    est recalculé à chaque build, donc une correction de libellé côté GCAT suit
    automatiquement.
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


def agency_slugs(labels: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Slug de chaque code d'agence, collisions résolues et signalées.

    `labels` associe un code GCAT à son libellé traduit. Deux codes peuvent se
    réduire au même slug, soit parce que leurs libellés sont identiques, soit
    parce que la ponctuation disparaît (`NASA/USAF` et `NASA USAF`) : la seconde
    occurrence reçoit un suffixe numérique plutôt que d'écraser la première page.
    La résolution est déterministe (codes triés par libellé puis par code), et
    chaque collision est remontée pour que le journal du build la montre — une
    page qui en écrase une autre serait invisible autrement.
    """
    mapping: dict[str, str] = {}
    taken: set[str] = set()
    collisions: list[str] = []

    for code in sorted(labels, key=lambda key: (labels[key].lower(), key)):
        label = labels[code]
        base = agency_slug(label) or FALLBACK_SLUG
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
    """Destination la plus fréquente, la plus proche gagnant à égalité.

    À nombre de vols égal, on affiche la destination la plus proche de la Terre
    plutôt qu'un ordre alphabétique arbitraire — même règle que pour les pages
    de lanceur.
    """
    if not counter:
        return "", 0
    label, count = sorted(
        counter.items(), key=lambda item: (-item[1], orbit_rank(item[0]))
    )[0]
    return label, count


def describe_rocket(name: str, slug: str, group: list[dict]) -> dict:
    """Une ligne du tableau des lanceurs d'une agence.

    Le regroupement est celui des pages de lanceur (par `LV_Type`, à
    l'identique) : `slug` vient du même calcul, donc le lien pointe vers la page
    qui compte exactement ces tirs.
    """
    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))
    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    known = successes + failures

    # Pays du lanceur : pays le plus fréquent parmi ses tirs.
    countries = Counter(item["country"] for item in group if item.get("country"))
    country_codes = Counter(item["country_code"] for item in group if item.get("country_code"))
    top_country, _ = _most_common(countries)
    top_country_code, _ = _most_common(country_codes)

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
        "country": top_country,
        "country_code": top_country_code,
        "country_slug": agency_slug(top_country) if top_country else "",
    }


def describe_agency(
    code: str, name: str, slug: str, group: list[dict], rocket_slugs: dict[str, str]
) -> dict:
    """Caractéristiques d'une agence et tableau de ses lanceurs."""
    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))

    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    unknown = statuses.get("inconnu", 0)
    known = successes + failures

    # Nom complet du catalogue (`orgs.tsv`) : il ne remplace jamais le libellé
    # affiché, il le documente au survol.
    detail = next(
        (item["agency_detail"] for item in group if item.get("agency_detail")), ""
    )

    sites: Counter = Counter()
    site_codes: dict[str, str] = {}
    destinations: Counter = Counter()
    by_rocket: dict[str, list[dict]] = {}
    for item in group:
        if item["site"]:
            sites[item["site"]] += 1
            site_codes.setdefault(item["site"], item["site_code"])
        for family in (item["destination"] or "").split(" · "):
            label = family.strip()
            if label:
                destinations[label] += 1
        rocket = (item.get("launcher") or "").strip()
        if rocket:
            by_rocket.setdefault(rocket, []).append(item)

    # Masse lancée : somme des masses **connues**. Un vol sans masse au
    # catalogue ne peut pas tirer la somme vers zéro ; il est simplement absent,
    # et `mass_launches` dit sur combien de vols la somme porte.
    masses = [item["mass_kg"] for item in group if item["mass_kg"]]

    years = [item["year"] for item in group if item["year"]]
    first_year = min(years) if years else None
    last_year = max(years) if years else None

    top_site, top_site_count = _most_common(sites)
    top_destination, top_destination_count = _nearest_orbit(destinations)

    rockets = [
        describe_rocket(rocket, rocket_slugs.get(rocket, ""), rows)
        for rocket, rows in by_rocket.items()
    ]
    rockets.sort(key=lambda row: (-row["attempts"], row["name"].lower()))

    return {
        "code": code,
        "name": name,
        "detail": detail,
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
        "top_rocket": rockets[0]["name"] if rockets else "",
        "top_rocket_slug": rockets[0]["slug"] if rockets else "",
        "top_rocket_count": rockets[0]["attempts"] if rockets else 0,
        "top_site": top_site,
        "top_site_code": site_codes.get(top_site, ""),
        "top_site_count": top_site_count,
        "top_destination": top_destination,
        "top_destination_count": top_destination_count,
        "rockets": rockets,
    }


def build_agency_pages(
    launches: list[dict], rocket_slugs: dict[str, str] | None = None
) -> tuple[list[dict], list[str]]:
    """Une page par code d'agence, de la plus active à la moins active.

    `rocket_slugs` est la table « nom de lanceur → slug » calculée pour les pages
    de lanceur ; laissée vide, elle est recalculée à l'identique (mêmes noms,
    même résolution de collisions), pour que le module reste utilisable seul.

    Retourne les pages et les collisions de slug constatées, pour que le journal
    du build les affiche.
    """
    by_code: dict[str, list[dict]] = {}
    for item in launches:
        code = (item.get("agency_code") or "").strip()
        if code:
            by_code.setdefault(code, []).append(item)

    if rocket_slugs is None:
        names = {(item.get("launcher") or "").strip() for item in launches}
        rocket_slugs, _ = launcher_slugs(sorted(name for name in names if name))

    # Libellé = traduction déjà calculée par le Translator ; un code non résolu
    # est rendu tel quel, donc la page porte son code comme titre plutôt qu'un
    # nom inventé.
    labels = {
        code: next((item["agency"] for item in group if item.get("agency")), code)
        for code, group in by_code.items()
    }

    mapping, collisions = agency_slugs(labels)
    pages = [
        describe_agency(code, labels[code], mapping[code], group, rocket_slugs)
        for code, group in by_code.items()
    ]
    pages.sort(key=lambda page: (-page["attempts"], page["name"].lower()))
    return pages, collisions