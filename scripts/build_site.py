#!/usr/bin/env python3
"""Construit le site pré-calculé dans _site/.

    python3 scripts/build_site.py --data data/gcat --out _site

Tout ce qui est calculable l'est ici : les pages HTML sortent finies, les
classements sont rendus au build. Le navigateur ne reçoit plus qu'un JSON
allégé (une entrée par lancement) pour l'explorateur des lancements, et un
second JSON (une entrée par charge utile) pour la page des charges utiles.

Les codes bruts du GCAT (sites, organisations, États) sont traduits via
sites.tsv et orgs.tsv ; les codes d'origine restent disponibles (infobulle,
JSON, journal du build) pour que rien ne devienne invérifiable.

Les charges utiles (`satcat.tsv`, complété par `ftocat.tsv` pour les échecs)
fournissent les colonnes ajoutées à l'explorateur : la **masse en orbite**
(somme des `Mass` des charges utiles réellement cataloguées en orbite, corrigée
pour les premiers vols habités — voir `ORBITAL_MASS_CORRECTIONS`), la
**destination** (famille d'orbite déduite de `OpOrbit`) et le caractère
**habité** du vol (marqueur d'équipage du champ `Type`). Ce sont elles aussi
qui alimentent `charges-utiles.html`, où chaque charge utile porte en plus son
**statut actuel** (`Status` de `satcat.tsv`) et ses **noms alternatifs** du
catalogue (`PLName`, nom d'usage de `psatcat.tsv`).

Une page de détail est rendue par valeur distincte de `LV_Type`
(`lanceurs/fusee-<slug>.html`) : caractéristiques dérivées des tirs et liste
complète de ceux-ci (voir `sitebuild/launchers.py`). Les agences suivent la
même logique, groupée par code `Agency` : `agences/agence-<slug>.html` donne
leurs caractéristiques et le tableau de leurs lanceurs, avec le libellé
traduit par `orgs.tsv` et le code brut en infobulle (`sitebuild/agencies.py`).

Les sites de lancement sont rendus par code `Launch_Site` :
`sites/site-<slug>.html` (voir `sitebuild/sites.py`). Les pays le sont par
code `LVState` : `pays/pays-<slug>.html` (voir `sitebuild/countries.py`).
Les familles de lanceurs le sont par `LV_Family` : `familles/famille-<slug>.html`
(voir `sitebuild/families.py`).

Aucune donnée n'est envoyée sur le réseau : le script lit data/gcat/*.tsv.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from sitebuild.agencies import build_agency_pages
from sitebuild.constants import (
    DATA_PAGES,
    DATA_TABS,
    LEGACY_REDIRECTS,
    RANKINGS,
    REPO_ROOT,
    SITE_URL,
)
from sitebuild.countries import build_country_pages
from sitebuild.exploration import EXPLORATION_CARD, attach_exploration, build_exploration_rankings
from sitebuild.crew import attach_crew
from sitebuild.families import build_family_pages
from sitebuild.periods import VIEWS, periods_of
from sitebuild.gcat import Translator, read_gcat_tsv
from sitebuild.launchers import build_launcher_pages
from sitebuild.launches import build_launches
from sitebuild.links import Links, payload_slug
from sitebuild.payload_pages import build_payload_pages
from sitebuild.fin_activite import attach_end_of_activity
from sitebuild.payloads import attach_payloads, read_payloads
from sitebuild.points import attach_points, check_destinations, read_thrust
from sitebuild.rendering import (
    format_int,
    format_mass,
    format_pct,
    format_sync,
    render,
    write_json,
)
from sitebuild.reports import (
    report_codes,
    report_crewed,
    report_mass_corrections,
    report_orbits,
    report_payload_status,
)
from sitebuild.sites import build_site_pages
from sitebuild.stats import (
    aggregate,
    build_highlights,
    build_objects_view,
    launch_stats,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data/gcat", help="dossier des TSV GCAT")
    parser.add_argument("--out", default="_site", help="dossier de sortie")
    parser.add_argument("--templates", default="templates", help="dossier des templates")
    args = parser.parse_args()

    data_dir = Path(args.data)
    out_dir = Path(args.out)
    templates_dir = Path(args.templates)
    if not templates_dir.is_absolute():
        templates_dir = REPO_ROOT / templates_dir

    launchlog = data_dir / "launchlog.tsv"
    if not launchlog.exists():
        print(f"fichier manquant : {launchlog}", file=sys.stderr)
        print("lancez d'abord : python3 scripts/fetch_gcat.py --out data/gcat", file=sys.stderr)
        return 1

    dataset = read_gcat_tsv(launchlog)
    translator = Translator(data_dir)
    launches = build_launches(dataset, translator=translator, data_dir=data_dir)

    # Charges utiles : masses, orbites, statut et équipage viennent de satcat.tsv
    # (objets catalogués) et de ftocat.tsv (charges perdues en échec).
    payloads = read_payloads(data_dir, translator)
    attach_payloads(launches, payloads)
    end_counts = attach_end_of_activity(payloads, data_dir)
    print(
        f"pays des charges utiles : {sum(1 for item in payloads if item['country'])} "
        f"sur {len(payloads)} (proprietaires.tsv, à défaut le champ State)"
    )
    # Classement exploration : points par nation sur les missions lunaires et
    # héliocentriques de deepcat.tsv (voir sitebuild/exploration.py). Calculé ici
    # pour que chaque charge utile reçoive ses points avant les pages.
    exploration, exploration_skipped = build_exploration_rankings(data_dir, translator)
    print(f"points d'exploration : {attach_exploration(payloads, exploration['by_satcat'])} charge(s) utile(s)")
    # Équipage des vols habités (data/astronautes/), voir sitebuild/crew.py.
    for label, count in sorted(attach_crew(payloads, data_dir).items()):
        print(f"équipage : {label} — {count}")
    print(
        "fin d'activité des charges utiles : "
        f"{end_counts['donnee']} donnée(s), {end_counts['estimation']} estimation(s), "
        f"{end_counts['conception']} conception, "
        f"{end_counts['aujourdhui']} aujourd'hui, {end_counts['aucune']} sans date"
    )

    # Points par lancement (décollage et mise en orbite), voir sitebuild/points.py.
    points_report = attach_points(launches, payloads, read_thrust(data_dir))
    for label, count in sorted(points_report.items()):
        print(f"points : {label} — {count} lancement(s)")
    unmapped = check_destinations(payloads)
    if unmapped:
        print("::warning::codes OpOrbit sans destination — " + ", ".join(
            f"{code} ({n})" for code, n in unmapped.most_common(10)))

    stats = launch_stats(launches)
    stats["payloads"] = len(payloads)

    # Pages de détail par lanceur : un regroupement par `LV_Type` à l'identique.
    rockets, slug_collisions = build_launcher_pages(launches)
    slug_of = {rocket["name"]: rocket["slug"] for rocket in rockets}
    for collision in slug_collisions:
        print(f"::warning::slug de lanceur en collision — {collision}")

    # Pages de détail par agence : regroupement par code `Agency`, avec la table
    # de slugs des lanceurs en entrée pour que le tableau d'une agence renvoie
    # vers les pages de lanceur qui comptent exactement ces tirs.
    agencies, agency_collisions = build_agency_pages(launches, slug_of)
    agency_slug_of = {agency["code"]: agency["slug"] for agency in agencies}
    for collision in agency_collisions:
        print(f"::warning::slug d'agence en collision — {collision}")
    unresolved = [agency["code"] for agency in agencies if agency["name"] == agency["code"]]
    if unresolved:
        print(
            "::warning::agence(s) sans libellé dans orgs.tsv, affichée(s) sous leur code — "
            + ", ".join(unresolved[:10])
        )

    print(
        f"statuts : succès {stats['successes']}, échec {stats['failures']}, "
        f"inconnu {stats['unknown']}"
    )
    print(f"pages de lanceur : {len(rockets)}")
    print(f"pages d'agence : {len(agencies)}")
    report_codes(dataset, "Launch_Code")
    report_codes(dataset, "LVState")
    report_orbits(payloads)
    report_payload_status(payloads)
    report_mass_corrections(payloads)
    report_crewed(launches)
    translator.report()

    manifest: dict = {}
    manifest_path = data_dir / "MANIFEST.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            manifest = {}

    sync_label = format_sync(manifest.get("generated_at"))

    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["int_fr"] = format_int
    env.filters["pct"] = format_pct
    env.filters["mass"] = format_mass
    env.globals["data_tabs"] = DATA_TABS
    env.globals["ranking_views"] = VIEWS
    # Valeurs communes à toutes les pages, y compris celles rendues par les
    # modules de détail qui ne reçoivent pas `base` : sans elles, l'URL
    # canonique et la date de synchronisation sortaient vides.
    env.globals["site_url"] = SITE_URL
    env.globals["sync_label"] = sync_label
    links = Links(
        launches, translator, slug_of, agency_slug_of,
        payload_jcats=[item["jcat"] for item in payloads],
    )
    links.register(env)

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    base = {
        "stats": stats,
        "sync_label": sync_label,
        "site_url": SITE_URL,
        "source_rows": len(dataset.rows),
    }

    # Pages de détail par site : regroupement par code `Launch_Site`.
    site_slugs = build_site_pages(launches, translator, out_dir, "../", env)
    print(f"pages de site : {len(site_slugs)}")

    # Pages de détail par pays : regroupement par code `LVState`.
    country_slugs = build_country_pages(launches, translator, out_dir, "../", env)
    print(f"pages de pays : {len(country_slugs)}")

    # Pages de détail par famille de lanceur : regroupement par `LV_Family`.
    family_slugs = build_family_pages(launches, slug_of, out_dir, "../", env)
    print(f"pages de famille : {len(family_slugs)}")

    # Pages de données par charge utile : une page par code JCAT, dans charges/.
    # Voir sitebuild/payload_pages.py.
    payload_page_slugs = build_payload_pages(
        payloads, launches, links, env, out_dir, base,
    )
    print(f"pages de charge utile : {len(payload_page_slugs)}")

    # Pages de premier niveau
    render(
        env, "home.html", out_dir / "index.html",
        root="", page_path="", active="home",
        rankings=RANKINGS, highlights=build_highlights(launches), **base,
    )
    render(
        env, "launches.html", out_dir / "launches.html",
        root="", page_path="launches.html", active="launches", **base,
    )
    render(
        env, "charges-utiles.html", out_dir / "charges-utiles.html",
        root="", page_path="charges-utiles.html", active="data", tab="charges-utiles",
        **base,
    )
    render(
        env, "objets.html", out_dir / "objets.html",
        root="", page_path="objets.html", active="objets",
        objects=build_objects_view(launches, data_dir, translator), **base,
    )
    render(
        env, "rankings_index.html", out_dir / "classements" / "index.html",
        root="../", page_path="classements/", active="rankings",
        rankings=RANKINGS, extra_rankings=[EXPLORATION_CARD], **base,
    )
    for reason, count in sorted(exploration_skipped.items()):
        print(f"classement exploration : {reason} — {count} charge(s) utile(s)")
    print(
        f"classement exploration : destination précisée (destinations.tsv) pour "
        f"{exploration['precise_targets']} mission(s), destination GCAT par défaut pour "
        f"{exploration['gcat_targets']}"
    )
    render(
        env, "rankings_exploration.html", out_dir / "classements" / "exploration.html",
        root="../", page_path="classements/exploration.html", active="rankings",
        exploration=exploration, **base,
    )
    render(
        env, "data_index.html", out_dir / "donnees" / "index.html",
        root="../", page_path="donnees/", active="data",
        data_pages=DATA_PAGES, **base,
    )

    # Libellé affiché → slug, depuis la table de liens commune aux pages.
    site_slugs_map = links.site_by_label
    country_slugs_map = links.country_by_label
    family_slugs_map = dict(links.family)

    agency_label_slugs = links.agency_by_label

    # Une page par classement : les libellés sont déjà humains, le nom complet
    # et le code GCAT d'origine accompagnent chaque ligne agrégée (infobulle).
    keys = {
        "lanceurs": {"key": lambda item: item["launcher"]},
        "organisations": {
            "key": lambda item: item["agency"],
            "code": lambda item: item["agency_code"],
            "detail": lambda item: item["agency_detail"],
        },
        "pays": {
            "key": lambda item: item["country"],
            "code": lambda item: item["country_code"],
            "detail": lambda item: item["country_detail"],
        },
        "familles": {
            "key": lambda item: item["family"],
            "code": lambda item: item["family_code"],
            "detail": lambda item: "",
        },
    }
    tables = [("classements", "rankings", ranking) for ranking in RANKINGS]
    tables += [("donnees", "data", page) for page in DATA_PAGES]
    # Le slug vient des mêmes tables que l'explorateur : le lien d'une ligne
    # mène à la page de détail qui compte exactement ces tirs.
    slug_maps = {
        "launcher": slug_of,
        "agency": agency_label_slugs,
        "country": country_slugs_map,
        "family": family_slugs_map,
    }

    def slug_func_of(ranking):
        slug_map = slug_maps.get(ranking.get("slug_func"), {})
        return (lambda name, table=slug_map: table.get(name, "")) if slug_map else None

    for folder, section, ranking in tables:
        spec = keys[ranking["slug"]]
        rows = aggregate(
            launches, spec["key"], ranking["order"], spec.get("code"), spec.get("detail"),
            slug_func=slug_func_of(ranking)
        )
        limit = ranking.get("limit")
        render(
            env, "rankings.html", out_dir / folder / f"{ranking['slug']}.html",
            root="../", page_path=f"{folder}/{ranking['slug']}.html",
            active=section, tab=ranking["slug"] if section == "data" else "",
            view="global", rk=ranking, rows=rows[:limit] if limit else rows,
            hidden=max(0, len(rows) - (limit or len(rows))), **base,
        )

        # Les libellés sont des traductions : le journal montre, pour les
        # classements concernés, ce que chaque nom recouvre réellement.
        if spec.get("detail") and section == "data":
            print(f"libellés {ranking['slug']} (10 premiers) :")
            for row in rows[:10]:
                print(f"  {row['name']} — {row['detail'] or 'sans nom long'} [{row['code']}]")

    # Vues par période de chaque classement : année civile, puis olympiade
    # (blocs de 4 ans). Même calcul que le global, sur les seuls lancements
    # de la période. Une page par vue, un sélecteur pour changer de période.
    period_pages = []
    for ranking in RANKINGS:
        spec = keys[ranking["slug"]]
        for view, _label, suffix in VIEWS:
            if view == "global":
                continue
            sections = []
            for period in periods_of(launches, view):
                sections.append({
                    "key": period["key"],
                    "label": period["label"],
                    "rows": aggregate(
                        period["launches"], spec["key"], ranking["order"],
                        spec.get("code"), spec.get("detail"),
                        slug_func=slug_func_of(ranking),
                    ),
                })
            page_path = f"classements/{ranking['slug']}{suffix}.html"
            render(
                env, "rankings_periodes.html", out_dir / page_path,
                root="../", page_path=page_path, active="rankings", view=view,
                # Une période ne porte pas de date de premier et dernier tir.
                rk=dict(ranking, show_period=False), sections=sections, **base,
            )
            period_pages.append(page_path)
    print(f"classements par période : {len(period_pages)} page(s)")

    # Une page par lanceur, dans un sous-dossier : `root` remonte d'un cran.
    for rocket in rockets:
        page_path = f"lanceurs/fusee-{rocket['slug']}.html"
        render(
            env, "fusee.html", out_dir / page_path,
            root="../", page_path=page_path, active="data", tab="lanceurs",
            rocket=rocket, **base,
        )

    # Une page par agence, même sous-dossier relatif.
    for agency in agencies:
        page_path = f"agences/agence-{agency['slug']}.html"
        render(
            env, "agence.html", out_dir / page_path,
            root="../", page_path=page_path, active="data", tab="organisations",
            agency=agency, **base,
        )

    # Explorateur : une entrée par lancement, colonnes utiles seulement.
    # `s` et `a` portent les libellés, `sc` et `ac` les codes GCAT d'origine.
    # `lv` est le libellé du lanceur et `lvs` le slug de sa page de détail ;
    # `ags` est celui de sa page d'agence.
    # `dc` garde les codes d'orbite bruts derrière `dd` (libellé de destination).
    # `cr` vaut 1 pour un vol habité, 0 sinon.
    # `ss`, `cs`, `fs` sont les slugs des pages de site, pays, famille.
    # Pour les slugs de site/pays/famille, on doit les calculer ici.
    payload = {
        "source": "GCAT — launchlog.tsv (Jonathan McDowell)",
        "generated": manifest.get("generated_at"),
        "source_rows": len(dataset.rows),
        "launches": [
            {
                "t": item["tag"],
                "d": item["date"],
                "k": item["sort"],
                "y": item["year"],
                "lv": item["launcher"],
                "lvs": slug_of.get(item["launcher"], ""),
                "s": item["site"],
                "sc": item["site_code"],
                "ss": site_slugs_map.get(item["site"], ""),
                "a": item["agency"],
                "ac": item["agency_code"],
                "ags": agency_slug_of.get(item["agency_code"], ""),
                "c": item["country"],
                "cs": country_slugs_map.get(item["country"], ""),
                "f": item["family"],
                "fs": family_slugs_map.get(item["family"], ""),
                "o": item["objects"],
                "n": " · ".join(item["names"][:8])[:140],
                "pc": item["payload_count"],
                "pi": item["payloads_in_orbit"],
                "pm": item["payloads_with_mass"],
                "m": item["mass_kg"],
                "dd": item["destination"],
                "dc": item["destination_codes"],
                "cr": 1 if item["crewed"] else 0,
                "st": item["status"],
            }
            for item in launches
        ],
    }
    write_json(out_dir / "data" / "launches.json", payload)

    # Charges utiles : une entrée par charge utile, pour la page filtrée par vol.
    # `cr` vaut 1 quand la charge porte le marqueur d'équipage du vol ; `m` est la
    # masse retenue (`mass_corrected`), donc la masse orbitale NSSDCA pour les
    # vaisseaux habités précoces corrigés.
    # `sc` est le code `Status` brut ; son statut lisible se lit dans la table
    # `statuts` écrite une seule fois en tête de fichier (voir PAYLOAD_STATUS),
    # plutôt que répété sur 28 000 lignes. `fd` (date de fin de phase, `DDate`)
    # et `a` (noms alternatifs du catalogue) ne sont écrits que lorsqu'ils
    # existent, pour garder le JSON léger.
    write_json(
        out_dir / "data" / "charges-utiles.json",
        {
            "source": "GCAT — satcat.tsv + ftocat.tsv + psatcat.tsv (Jonathan McDowell)",
            "generated": manifest.get("generated_at"),
            "statuts": {
                item["status_code"]: item["status"]
                for item in payloads
                if not item["failed"] and item["status_code"]
            },
            "payloads": [
                {
                    "t": item["launch"],
                    "n": item["name"],
                    "y": item["year"],
                    "m": item["mass_corrected"],
                    "o": item["orbit"],
                    "r": item["orbit_code"],
                    "ow": item["owner"],
                    **({"pa": item["country"]} if item["country"] else {}),
                    "f": 1 if item["failed"] else 0,
                    "sc": item["status_code"],
                    "cr": 1 if item["crewed"] else 0,
                    "ty": item["type"],
                    "ps": payload_slug(item["jcat"]),
                    **({"fd": item["end_date"]} if item["end_date"] else {}),
                    **({"ea": item["end_label"], "es": item["end_source"],
                        "en": item["end_note"]} if item["end_label"] else {}),
                    **({"a": item["aliases"]} if item["aliases"] else {}),
                    **({"xp": round(item["exploration"]["points"], 1)}
                       if item["exploration"] else {}),
                }
                for item in payloads
            ],
        },
    )

    # Ressources statiques
    assets = REPO_ROOT / "assets"
    if assets.exists():
        shutil.copytree(assets, out_dir / "assets")

    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    (out_dir / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nSitemap: " + SITE_URL + "/sitemap.xml\n",
        encoding="utf-8",
    )

    # Anciennes URL de classements : simple redirection vers leur remplaçant.
    for old, new in LEGACY_REDIRECTS.items():
        render(
            env, "redirect.html", out_dir / old,
            root="../", destination=new, site_url=SITE_URL,
        )

    pages = ["", "launches.html", "charges-utiles.html", "objets.html", "classements/index.html"]
    pages += [f"classements/{ranking['slug']}.html" for ranking in RANKINGS]
    pages += ["classements/exploration.html"]
    pages += period_pages
    pages += ["donnees/index.html"] + [f"donnees/{page['slug']}.html" for page in DATA_PAGES]
    pages += [f"lanceurs/fusee-{rocket['slug']}.html" for rocket in rockets]
    pages += [f"agences/agence-{agency['slug']}.html" for agency in agencies]
    pages += [f"sites/site-{slug}.html" for slug in site_slugs]
    pages += [f"pays/pays-{slug}.html" for slug in country_slugs]
    pages += [f"familles/famille-{slug}.html" for slug in family_slugs]
    pages += [f"charges/cu-{slug}.html" for slug in payload_page_slugs]
    urls = "".join(f"  <url><loc>{SITE_URL}/{page}</loc></url>\n" for page in pages)
    (out_dir / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n",
        encoding="utf-8",
    )

    size = sum(path.stat().st_size for path in out_dir.rglob("*") if path.is_file())
    json_size = (out_dir / "data" / "launches.json").stat().st_size
    payload_size = (out_dir / "data" / "charges-utiles.json").stat().st_size
    print(
        f"{stats['launches']} lancements, {stats['objects']} objets, "
        f"{len(pages)} page(s) dont {len(rockets)} page(s) de lanceur "
        f"et {len(agencies)} page(s) d'agence, {len(site_slugs)} page(s) de site, "
        f"{len(country_slugs)} page(s) de pays, {len(family_slugs)} page(s) de famille"
    )
    print(
        f"_site/ : {size / 1024:.0f} Ko ; explorateur : {json_size / 1024:.0f} Ko ; "
        f"charges utiles : {payload_size / 1024:.0f} Ko"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())