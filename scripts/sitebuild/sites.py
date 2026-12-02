"""Pages de site : regroupement par `Site` et caractéristiques dérivées.

Chaque code de site du GCAT (champ `Site` de `launchlog.tsv`) donne une page
de détail `sites/site-<slug>.html`. Le nom affiché est la traduction du code
par la table de référence `sites.tsv` (`Translator.site`) : aucun libellé n'est
écrit à la main, et le code brut — accompagné du nom complet du catalogue
(`Translator.site_detail`) — reste accessible en infobulle. Un code absent des
tables de référence s'affiche tel quel et le journal du build le signale.

Les caractéristiques sont toutes dérivées des règles déjà appliquées ailleurs :

- **statut** : succès / échecs / indéterminés, d'après `launch_outcome` ;
- **taux** : succès / (succès + échecs) — les codes `NS`, `NF`, `XS` restent hors
  du dénominateur, comme dans les classements ;
- **masse** : la plus lourde somme de masses **connues** mise en orbite par un
  seul tir ; une masse inconnue (0 dans le GCAT) reste une absence, jamais un
  zéro ;
- **lanceurs et agences les plus fréquents** : comptés sur les vols, pas sur les
  objets, pour qu'une mission à sept charges utiles ne pèse pas sept fois.
"""

from __future__ import annotations

import unicodedata
from collections import Counter

from .constants import UNKNOWN_CODES

ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
FALLBACK_SLUG = "site"


def _slugify(name: str) -> str:
    """Slug d'URL d'un nom de site : minuscules, séparateurs → tirets.

    Les accents sont retirés (NFKD) et tout caractère hors `a-z0-9` sert de
    séparateur : `Centre spatial guyanais` → `centre-spatial-guyanais`,
    `Vandenberg SFB` → `vandenberg-sfb`. Aucun slug n'est écrit à la main : il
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


def site_slugs(labels: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Slug de chaque code de site, collisions résolues et signalées.

    `labels` associe un code GCAT à son libellé traduit. Deux codes peuvent se
    réduire au même slug, soit parce que leurs libellés sont identiques, soit
    parce que la ponctuation disparaît : la seconde occurrence reçoit un suffixe
    numérique plutôt que d'écraser la première page. La résolution est
    déterministe (codes triés par libellé puis par code), et chaque collision
    est remontée pour que le journal du build la montre.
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


def describe_site(
    launches: list[dict],
    site_code: str,
    traducteur,
) -> dict:
    """Caractéristiques d'un site de lancement.

    Args:
        launches: liste de tous les lancements.
        site_code: code GCAT du site (champ `Site` de launchlog.tsv).
        traducteur: instance de Translator pour les noms et détails.

    Returns:
        Dict avec : name, code, detail, attempts, successes, failures, unknown,
        rate, objects, first, last, top_launchers, top_agencies, max_mass,
        max_mass_tag, slug.
    """
    # Filtrer les lancements de ce site
    group = [
        item
        for item in launches
        if (item.get("site_code") or "").strip() == site_code
    ]

    if not group:
        # Page vide : on retourne une structure minimale
        name = traducteur.site(site_code) or site_code
        slug = _slugify(name) or FALLBACK_SLUG
        return {
            "name": name,
            "code": site_code,
            "detail": traducteur.site_detail(site_code) or "",
            "slug": slug,
            "attempts": 0,
            "successes": 0,
            "failures": 0,
            "unknown": 0,
            "rate": None,
            "objects": 0,
            "first": None,
            "last": None,
            "top_launchers": [],
            "top_agencies": [],
            "max_mass": None,
            "max_mass_tag": "",
            "first_tag": "",
            "last_tag": "",
        }

    # Trier par date
    ordered = sorted(group, key=lambda item: (item["sort"], item["tag"]))

    # Statuts
    statuses = Counter(item["status"] for item in group)
    successes = statuses.get("succès", 0)
    failures = statuses.get("échec", 0)
    unknown = statuses.get("inconnu", 0)
    known = successes + failures

    # Nom et détail
    name = traducteur.site(site_code) or site_code
    detail = traducteur.site_detail(site_code) or ""

    # Slug
    slug = _slugify(name) or FALLBACK_SLUG

    # Objets
    objects = sum(item["objects"] for item in group)

    # Dates
    first_date = ordered[0]["date"]
    first_tag = ordered[0]["tag"]
    last_date = ordered[-1]["date"]
    last_tag = ordered[-1]["tag"]

    # Top lanceurs (par LV_Type)
    launchers: Counter = Counter()
    for item in group:
        launcher = (item.get("launcher") or "").strip()
        if launcher:
            launchers[launcher] += 1

    top_launchers = launchers.most_common(5)

    # Top agences (par code Agency)
    agencies: Counter = Counter()
    agency_names: dict[str, str] = {}
    for item in group:
        agency_code = (item.get("agency_code") or "").strip()
        agency_name = (item.get("agency") or "").strip()
        if agency_code:
            agencies[agency_code] += 1
            if agency_name:
                agency_names[agency_code] = agency_name

    top_agencies = [
        (agency_names.get(code, code), code, count)
        for code, count in agencies.most_common(5)
    ]

    # Masse maximale : plus lourde somme connue d'un seul tir
    # Une masse inconnue (0 dans le GCAT) = absence, pas zéro
    masses = [(item["mass_kg"], item["tag"]) for item in group if item["mass_kg"]]
    heaviest = max(masses, key=lambda pair: pair[0]) if masses else None
    max_mass = heaviest[0] if heaviest else None
    max_mass_tag = heaviest[1] if heaviest else ""

    return {
        "name": name,
        "code": site_code,
        "detail": detail,
        "slug": slug,
        "attempts": len(group),
        "successes": successes,
        "failures": failures,
        "unknown": unknown,
        "rate": (100 * successes / known) if known else None,
        "objects": objects,
        "first": first_date,
        "first_tag": first_tag,
        "last": last_date,
        "last_tag": last_tag,
        "top_launchers": top_launchers,
        "top_agencies": top_agencies,
        "max_mass": max_mass,
        "max_mass_tag": max_mass_tag,
    }


def build_site_pages(
    launches: list[dict],
    traducteur,
    out_dir,
    root: str = ".",
) -> list[str]:
    """Génère les pages de détail des sites de lancement.

    Args:
        launches: liste de tous les lancements.
        traducteur: instance de Translator.
        out_dir: dossier de sortie (Path ou str).
        root: chemin relatif vers la racine du site (pour les liens).

    Returns:
        Liste des slugs générés.
    """
    from pathlib import Path
    from jinja2 import Environment, FileSystemLoader, select_autoescape

    from .rendering import render, format_int, format_pct, format_mass

    out_path = Path(out_dir)
    sites_dir = out_path / "sites"
    sites_dir.mkdir(parents=True, exist_ok=True)

    # Regrouper par code de site
    by_code: dict[str, list[dict]] = {}
    for item in launches:
        code = (item.get("site_code") or "").strip()
        if code:
            by_code.setdefault(code, []).append(item)

    # Libellés traduits
    labels = {
        code: next((item["site"] for item in group if item.get("site")), code)
        for code, group in by_code.items()
    }

    # Slugs avec résolution de collisions
    mapping, collisions = site_slugs(labels)
    for collision in collisions:
        print(f"::warning::slug de site en collision — {collision}")

    # Environnement Jinja2
    templates_dir = Path(__file__).resolve().parent.parent / "templates"
    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["int_fr"] = format_int
    env.filters["pct"] = format_pct
    env.filters["mass"] = format_mass

    generated_slugs = []

    for code, group in by_code.items():
        page = describe_site(launches, code, traducteur)
        page["slug"] = mapping[code]

        # Construire la liste des lanceurs avec slugs pour les liens
        top_launchers_with_slugs = []
        for launcher_name, count in page["top_launchers"]:
            # Le slug du lanceur sera calculé par build_launcher_pages
            # On utilise le même principe de slugification
            from .launchers import launcher_slug
            launcher_slug_val = launcher_slug(launcher_name)
            top_launchers_with_slugs.append({
                "name": launcher_name,
                "slug": launcher_slug_val,
                "count": count,
            })
        page["top_launchers"] = top_launchers_with_slugs

        # Construire la liste des agences avec slugs pour les liens
        top_agencies_with_slugs = []
        for agency_name, agency_code, count in page["top_agencies"]:
            # Le slug d'agence sera calculé par build_agency_pages
            from .agencies import agency_slug
            agency_slug_val = agency_slug(agency_name)
            top_agencies_with_slugs.append({
                "name": agency_name,
                "code": agency_code,
                "slug": agency_slug_val,
                "count": count,
            })
        page["top_agencies"] = top_agencies_with_slugs

        target = sites_dir / f"site-{page['slug']}.html"
        render(
            env,
            "site.html",
            target,
            root=root,
            page_path=f"sites/site-{page['slug']}.html",
            active="rankings",
            site=page,
            stats={
                "launches": len(launches),
                "successes": sum(1 for i in launches if i["status"] == "succès"),
                "failures": sum(1 for i in launches if i["status"] == "échec"),
            },
            sync_label="",
            site_url="",
        )
        generated_slugs.append(page["slug"])

    return generated_slugs