"""Table unique des liens vers les pages de détail.

Chaque type de page (lanceur, agence, site, pays, famille) calcule ses slugs
avec ses propres règles de collision. Les templates ne doivent donc jamais
reconstruire un slug à la main à partir d'un code : ils passent par cette
table, alimentée par les mêmes fonctions que celles qui écrivent les pages.
Un lien vers une entité sans page renvoie une chaîne vide, et le template
affiche alors le nom sans lien plutôt qu'un lien mort.
"""

from __future__ import annotations

from typing import Iterable

from .countries import country_slugs
from .families import family_slugs
from .gcat import Translator
from .sites import site_slugs


def payload_slug(jcat: str | None) -> str:
    """Slug d'une charge utile : son code JCAT en minuscules (unique au GCAT)."""
    return (jcat or "").strip().lower()


class Links:
    def __init__(
        self,
        launches: list[dict],
        translator: Translator,
        launcher_slugs: dict[str, str],
        agency_slugs: dict[str, str],
        payload_jcats: Iterable[str] = (),
    ) -> None:
        site_codes = sorted({item["site_code"] for item in launches if item.get("site_code")})
        country_codes = sorted({item["country_code"] for item in launches if item.get("country_code")})
        family_names = sorted({item["family"] for item in launches if item.get("family")})

        self.launcher = dict(launcher_slugs)          # nom LV_Type → slug
        self.agency = dict(agency_slugs)              # code Agency → slug
        self.site, _ = site_slugs(site_codes, translator)            # code → slug
        self.country, _ = country_slugs(country_codes, translator)   # code → slug
        self.family, _ = family_slugs(family_names)                  # nom → slug
        self.payload = {jcat: payload_slug(jcat) for jcat in payload_jcats}  # JCAT → slug

        # Les libellés traduits servent aussi de clé : plusieurs tableaux ne
        # connaissent que le nom affiché. Le premier code rencontré l'emporte.
        self.agency_by_label: dict[str, str] = {}
        self.site_by_label: dict[str, str] = {}
        self.country_by_label: dict[str, str] = {}
        for item in launches:
            if item.get("agency") and item.get("agency_code") in self.agency:
                self.agency_by_label.setdefault(item["agency"], self.agency[item["agency_code"]])
            if item.get("site") and item.get("site_code") in self.site:
                self.site_by_label.setdefault(item["site"], self.site[item["site_code"]])
            if item.get("country") and item.get("country_code") in self.country:
                self.country_by_label.setdefault(item["country"], self.country[item["country_code"]])

    @staticmethod
    def _path(prefix: str, slug: str) -> str:
        return f"{prefix}{slug}.html" if slug else ""

    # Chaque fonction accepte le code GCAT ou, à défaut, le libellé affiché.
    def launcher_url(self, name: str | None) -> str:
        return self._path("lanceurs/fusee-", self.launcher.get(name or "", ""))

    def agency_url(self, key: str | None) -> str:
        key = key or ""
        return self._path("agences/agence-", self.agency.get(key) or self.agency_by_label.get(key, ""))

    def site_url(self, key: str | None) -> str:
        key = key or ""
        return self._path("sites/site-", self.site.get(key) or self.site_by_label.get(key, ""))

    def country_url(self, key: str | None) -> str:
        key = key or ""
        return self._path("pays/pays-", self.country.get(key) or self.country_by_label.get(key, ""))

    def family_url(self, name: str | None) -> str:
        return self._path("familles/famille-", self.family.get(name or "", ""))

    def payload_url(self, jcat: str | None) -> str:
        jcat = jcat or ""
        return self._path("charges/cu-", self.payload[jcat]) if jcat in self.payload else ""

    def register(self, env) -> None:
        env.globals.update(
            launcher_url=self.launcher_url,
            agency_url=self.agency_url,
            site_page_url=self.site_url,
            country_url=self.country_url,
            family_url=self.family_url,
            payload_url=self.payload_url,
        )
