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

Les sites de lancement ont leurs pages de détail (`sites/site-<slug>.html`),
les pays (`pays/pays-<slug>.html`) et les familles de lanceurs
(`familles/famille-<slug>.html`) aussi.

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
from sitebuild.constants import RANKINGS, REPO_ROOT, SITE_URL
from sitebuild.countries import build_country_pages
from sitebuild.families import build_family_pages
from sitebuild.gcat import Translator, read_gcat_tsv
from sitebuild.launchers import build_launcher_pages
from sitebuild.launches import build_launches
from sitebuild.payloads import attach_payloads, read_payloads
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
    decade_of,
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
    launches = build_launches(dataset, translator, data_dir)

    # Charges utiles : masses, orbites, statut et équipage viennent de satcat.tsv
    # (objets catalogués) et de ftocat.tsv (charges perdues en échec).
    payloads = read_payloads(data_dir, translator)
    attach_payloads(launches, payloads)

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

    # Pages de détail par site de lancement
    sites, site_collisions = build_site_pages(
        launches, translator, out_dir, root="../",
        launcher_slugs=slug_of, agency_slugs=agency_slug_of
    )
    site_slug_of = {site["name"]: site["slug"] for site in sites} if False else {}
    # Note: build_site_pages retourne seulement les slugs, pas les objets complets
    # On recalcule le mapping code->slug pour les liens croisés
    from sitebuild.sites import site_slugs
    site_labels = {code: translator.site(code) or code for code in {item.get("site_code") for item in launches if item.get("site_code")}}
    site_slug_map, _ = site_slugs(site_labels)

    for collision in site_collisions:
        print(f"::warning::slug de site en collision — {collision}")

    # Pages de détail par pays
    countries, country_collisions = build_country_pages(
        launches, translator, out_dir, root="../",
        launcher_slugs=slug_of, agency_slugs=agency_slug_of, site_slugs=site_slug_map
    )
    from sitebuild.countries import country_slugs
    country_labels = {code: translator.state(code) or code for code in {item.get("country_code") for item in launches if item.get("country_code")}}
    country_slug_map, _ = country_slugs(country_labels)

    for collision in country_collisions:
        print(f"::warning::slug de pays en collision — {collision}")

    # Pages de détail par famille de lanceurs
    families, family_collisions = build_family_pages(
        launches, translator, out_dir, root="../",
        launcher_slugs=slug_of, agency_slugs=agency_slug_of, site_slugs=site_slug_map
    )
    for collision in family_collisions:
        print(f"::warning::slug de famille en collision — {collision}")

    print(
        f"statuts : succès {stats['successes']}, échec {stats['failures']}, "
        f"inconnu {stats['unknown']}"
    )
    print(f"pages de lanceur : {len(rockets)}")
    print(f"pages d'agence : {len(agencies)}")
    print(f"pages de site : {len(sites)}")
    print(f"pages de pays : {len(countries)}")
    print(f"pages de famille : {len(families)}")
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

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    base = {
        "stats": stats,
        "sync_label": sync_label,
        "site_url": SITE_URL,
        "source_rows": len(dataset.rows),
    }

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
        root="", page_path="charges-utiles.html", active="payloads", **base,
    )
    render(
        env, "objets.html", out_dir / "objets.html",
        root="", page_path="objets.html", active="objets",
        objects=build_objects_view(launches, data_dir, translator), **base,
    )
    render(
        env, "rankings_index.html", out_dir / "classements" / "index.html",
        root="../", page_path="classements/", active="rankings",
        rankings=RANKINGS, **base,
    )

    # Une page par classement : les libellés sont déjà humains, le nom complet
    # et le code GCAT d'origine accompagnent chaque ligne agrégée (infobulle).
    keys = {
        "decennies": {"key": lambda item: decade_of(item["year"])},
        "annees": {"key": lambda item: str(item["year"]) if item["year"] else ""},
        "lanceurs": {"key": lambda item: item["launcher"]},
        "sites": {
            "key": lambda item: item["site"],
            "code": lambda item: item["site_code"],
            "detail": lambda item: item["site_detail"],
        },
        "agences": {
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
            "code": lambda item: item["family"],
            "detail": lambda item: "",
        },
    }
    for ranking in RANKINGS:
        spec = keys[ranking["slug"]]
        rows = aggregate(
            launches, spec["key"], ranking["order"], spec.get("code"), spec.get("detail"),
            slug_func=lambda name: slug_of.get(name, "") if ranking["slug"] == "lanceurs" else None
        )
        # Le classement des lanceurs renvoie vers les pages de détail : le slug
        # est celui du regroupement par `LV_Type`, donc la page de classement et
        # la page de détail parlent exactement des mêmes tirs.
        if ranking["slug"] == "lanceurs":
            for row in rows:
                row["slug"] = slug_of.get(row["name"], "")
        # Idem pour les agences, avec le slug du regroupement par code : une
        # ligne qui agrège plusieurs codes n'a pas de page unique, elle reste
        # donc du texte simple plutôt qu'un lien vers l'une d'elles.
        elif ranking["slug"] == "agences":
            for row in rows:
                codes = [code.strip() for code in row["code"].split(",") if code.strip()]
                slugs = {agency_slug_of[code] for code in codes if code in agency_slug_of}
                row["slug"] = slugs.pop() if len(slugs) == 1 else ""
        elif ranking["slug"] == "sites":
            for row in rows:
                row["slug"] = site_slug_map.get(row["code"].split(",")[0].strip(), "") if row["code"] else ""
        elif ranking["slug"] == "pays":
            for row in rows:
                row["slug"] = country_slug_map.get(row["code"].split(",")[0].strip(), "") if row["code"] else ""
        elif ranking["slug"] == "familles":
            from sitebuild.constants import family_slug
            for row in rows:
                row["slug"] = family_slug(row["name"])
        limit = ranking.get("limit")
        render(
            env, "rankings.html", out_dir / "classements" / f"{ranking['slug']}.html",
            root="../", page_path=f"classements/{ranking['slug']}.html",
            active="rankings", rk=ranking, rows=rows[:limit] if limit else rows,
            hidden=max(0, len(rows) - (limit or len(rows))), **base,
        )

        # Les libellés sont des traductions : le journal montre, pour les
        # classements concernés, ce que chaque nom recouvre réellement.
        if spec.get("detail"):
            print(f"libellés {ranking['slug']} (10 premiers) :")
            for row in rows[:10]:
                print(f"  {row['name']} — {row['detail'] or 'sans nom long'} [{row['code']}]")

    # Une page par lanceur, dans un sous-dossier : `root` remonte d'un cran.
    for rocket in rockets:
        page_path = f"lanceurs/fusee-{rocket['slug']}.html"
        render(
            env, "fusee.html", out_dir / page_path,
            root="../", page_path=page_path, active="rankings",
            rocket=rocket, **base,
        )

    # Une page par agence, même sous-dossier relatif.
    for agency in agencies:
        page_path = f"agences/agence-{agency['slug']}.html"
        render(
            env, "agence.html", out_dir / page_path,
            root="../", page_path=page_path, active="rankings",
            agency=agency, **base,
        )

    # Explorateur : une entrée par lancement, colonnes utiles seulement.
    # `s` et `a` portent les libellés, `sc` et `ac` les codes GCAT d'origine.
    # `lv` est le libellé du lanceur et `lvs` le slug de sa page de détail ;
    # `ags` est celui de sa page d'agence.
    # `dc` garde les codes d'orbite bruts derrière `dd` (libellé de destination).
    # `cr` vaut 1 pour un vol habité, 0 sinon.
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
                "a": item["agency"],
                "ac": item["agency_code"],
                "ags": agency_slug_of.get(item["agency_code"], ""),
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
                "c": item["state"],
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
                    "f": 1 if item["failed"] else 0,
                    "sc": item["status_code"],
                    "cr": 1 if item["crewed"] else 0,
                    "ty": item["type"],
                    **({"fd": item["end_date"]} if item["end_date"] else {}),
                    **({"a": item["aliases"]} if item["aliases"] else {}),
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

    pages = ["", "launches.html", "charges-utiles.html", "objets.html", "classements/index.html"]
    pages += [f"classements/{ranking['slug']}.html" for ranking in RANKINGS]
    pages += [f"lanceurs/fusee-{rocket['slug']}.html" for rocket in rockets]
    pages += [f"agences/agence-{agency['slug']}.html" for agency in agencies]
    pages += [f"sites/site-{slug}.html" for slug in sites]
    pages += [f"pays/pays-{slug}.html" for slug in countries]
    pages += [f"familles/famille-{slug}.html" for slug in families]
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
        f"et {len(agencies)} page(s) d'agence, {len(sites)} page(s) de site, "
        f"{len(countries)} page(s) de pays, {len(families)} page(s) de famille"
    )
    print(
        f"_site/ : {size / 1024:.0f} Ko ; explorateur : {json_size / 1024:.0f} Ko ; "
        f"charges utiles : {payload_size / 1024:.0f} Ko"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
