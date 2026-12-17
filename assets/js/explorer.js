/* Explorateur des lancements.
   Ne lit plus les TSV : data/launches.json contient une entrée par lancement,
   déjà agrégée au build par Launch_Tag. Le navigateur ne filtre, trie et pagine.
   Les colonnes `s`/`a` portent des libellés lisibles, `sc`/`ac` les codes GCAT,
   `dc` les codes d'orbite bruts derrière le libellé de destination `dd`.

   Les colonnes « objets » et « charges utiles » sont fusionnées : une seule
   cellule cliquable renvoie vers charges-utiles.html?vol=<tag>, le nombre
   d'objets puis celui des charges utiles. Les noms restent dans `n`, pour la
   recherche.

   `lv` est le nom du lanceur et `lvs` le slug de sa page de détail : le nom
   affiché renvoie vers lanceurs/fusee-<slug>.html, page rendue au build à
   partir du même regroupement — les deux vues comptent donc les mêmes tirs.
   De même, `a` est le libellé de l'agence et `ags` le slug de sa page
   (agences/agence-<slug>.html), calculé au build sur le code `Agency`.

   `cr` vaut 1 pour un vol habité. Le marqueur vient du GCAT (2e caractère du
   champ `Type` des charges utiles), pas d'une liste tenue à la main : le build
   l'a déjà agrégé au vol, le navigateur se contente de filtrer et d'afficher.
   Il est signalé par une icône de personne à côté du nombre CU, plutôt qu'une
   pastille noyée dans la colonne des missions : un lecteur qui cherche à savoir
   si un tir était habité ne devrait pas avoir à déchiffrer un tag. */

const fmt = new Intl.NumberFormat('fr-FR');

const state = {
  q: '', yMin: null, yMax: null, launcher: '', site: '', destination: '',
  country: '', crewed: '', status: '', sort: 'date', dir: -1, page: 1, pageSize: 50,
  // Filtres venus de l'URL (fiches et tableaux des autres pages) : slug exact.
  lanceur: '', famille: '', agence: '',
};

let launches = [];
let view = [];

const $ = (id) => document.getElementById(id);

const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[char]));

/* Familles d'orbite d'un lancement : `dd` peut en contenir plusieurs. */
const destinationsOf = (item) => (item.dd || '').split(' · ').filter(Boolean);

function sortValue(item, key) {
  switch (key) {
    case 'launcher': return (item.lv || '').toLowerCase();
    case 'site': return (item.s || '').toLowerCase();
    case 'agency': return (item.a || '').toLowerCase();
    case 'country': return (item.c || '').toLowerCase();
    case 'objects': return item.pc || 0;
    case 'mass': return item.m || -1;
    case 'destination': return (item.dd || '').toLowerCase();
    case 'crewed': return item.cr || 0;
    default: return item.k;
  }
}

function matches(item) {
  if (state.yMin && (!item.y || item.y < state.yMin)) return false;
  if (state.yMax && (!item.y || item.y > state.yMax)) return false;
  if (state.site && item.s !== state.site) return false;
  if (state.country && item.c !== state.country) return false;
  if (state.status && item.st !== state.status) return false;
  if (state.destination && !destinationsOf(item).includes(state.destination)) return false;
  if (state.crewed === '1' && !item.cr) return false;
  if (state.crewed === '0' && item.cr) return false;
  if (state.lanceur && item.lvs !== state.lanceur) return false;
  if (state.famille && item.fs !== state.famille) return false;
  if (state.agence && item.ags !== state.agence) return false;

  if (state.launcher) {
    const needle = state.launcher.trim().toLowerCase();
    if (needle && !(item.lv || '').toLowerCase().includes(needle)) return false;
  }

  if (state.q) {
    const needle = state.q.trim().toLowerCase();
    if (needle) {
      const haystack = `${item.t} ${item.lv} ${item.s} ${item.a} ${item.n}`.toLowerCase();
      if (!haystack.includes(needle)) return false;
    }
  }

  return true;
}

function apply() {
  view = launches.filter(matches);
  const key = state.sort;

  view.sort((a, b) => {
    const left = sortValue(a, key);
    const right = sortValue(b, key);
    if (left < right) return -state.dir;
    if (left > right) return state.dir;
    return a.k < b.k ? -1 : 1;
  });

  const pages = Math.max(1, Math.ceil(view.length / state.pageSize));
  if (state.page > pages) state.page = pages;
  render();
}

function renderPager() {
  const nav = $('pager');
  if (!nav) return;
  const pages = Math.max(1, Math.ceil(view.length / state.pageSize));
  nav.innerHTML = '';

  const add = (label, target, options = {}) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `pg${options.active ? ' is-active' : ''}${options.dots ? ' dots' : ''}`;
    button.textContent = label;
    if (options.active) button.setAttribute('aria-current', 'page');
    if (options.disabled || options.dots) button.disabled = true;
    else {
      button.addEventListener('click', () => {
        state.page = target;
        render();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
    nav.append(button);
  };

  add('‹', state.page - 1, { disabled: state.page <= 1 });

  const size = 7;
  let start = Math.max(1, state.page - Math.floor(size / 2));
  let end = Math.min(pages, start + size - 1);
  start = Math.max(1, end - size + 1);

  if (start > 1) {
    add('1', 1);
    if (start > 2) add('…', state.page, { dots: true });
  }
  for (let index = start; index <= end; index += 1) {
    add(String(index), index, { active: index === state.page });
  }
  if (end < pages) {
    if (end < pages - 1) add('…', state.page, { dots: true });
    add(String(pages), pages);
  }

  add('›', state.page + 1, { disabled: state.page >= pages });
}

/* Cellule « Habité » : la colonne qui porte l'information, au lieu d'une
   pastille collée au tag de mission. Un vol non habité affiche « — » et non un
   « non » explicite : la colonne est faite pour repérer les vols habités, et
   l'immense majorité des 5 000 lignes ne l'est pas.
   Le survol rappelle d'où vient le marqueur : il est lu dans le catalogue, pas
   saisi à la main — la règle reste donc vérifiable à la source. */
/* Icône « vol habité » : un petit bonhomme, affiché à côté du nombre CU pour
   les seuls vols habités. Rien pour les autres. */
function crewedIcon(item) {
  if (!item.cr) return '';
  const tip = 'Vol habité — GCAT : 2e caractère du champ Type des charges utiles';
  return `<span class="crew-icon" title="${esc(tip)}" aria-label="Vol habité"><svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false"><circle cx="8" cy="4.2" r="2.8" fill="currentColor"/><path d="M3.2 15.2v-4.1a4.8 4.8 0 0 1 9.6 0v4.1z" fill="currentColor"/></svg></span>`;
}

/* Cellule « lanceur » : le nom mène à la page de détail du lanceur, rendue au
   build (lanceurs/fusee-<slug>.html) à partir du même regroupement par
   `LV_Type`. Sans slug — nom vide — la cellule reste du texte simple. */
function launcherCell(item) {
  const label = esc(item.lv) || '—';
  if (!item.lvs) return label;
  const url = `lanceurs/fusee-${encodeURIComponent(item.lvs)}.html`;
  return `<a class="name-link" href="${url}" title="Caractéristiques et liste des tirs de ce lanceur">${label}</a>`;
}

/* Cellule « agence » : même principe, avec la page d'agence rendue au build
   (agences/agence-<slug>.html) à partir du code `Agency` — donc la même entité
   que la ligne du classement des agences, jamais une fusion de codes. Le
   libellé reste la traduction d'`orgs.tsv` ; un code non résolu s'affiche tel
   quel, et sans slug la cellule reste du texte simple. */
function agencyCell(item) {
  const label = esc(item.a) || '—';
  if (!item.ags) return label;
  const url = `agences/agence-${encodeURIComponent(item.ags)}.html`;
  return `<a class="name-link" href="${url}" title="Caractéristiques de cette agence et tableau de ses lanceurs">${label}</a>`;
}

/* Cellule « site » : le nom mène à la page de détail du site, rendue au build
   (sites/site-<slug>.html) à partir du code `Launch_Site`. Le libellé reste
   la traduction de `sites.tsv` ; un code non résolu s'affiche tel quel, et
   sans slug la cellule reste du texte simple. */
function siteCell(item) {
  const label = esc(item.s) || '—';
  if (!item.ss) return label;
  const url = `sites/site-${encodeURIComponent(item.ss)}.html`;
  return `<a class="name-link" href="${url}" title="Caractéristiques et liste des tirs de ce site">${label}</a>`;
}

/* Cellule « pays » : le nom mène à la page de détail du pays, rendue au build
   (pays/pays-<slug>.html) à partir du code `LVState`. Le libellé reste
   la traduction d'`orgs.tsv` ; un code non résolu s'affiche tel quel, et
   sans slug la cellule reste du texte simple. */
function countryCell(item) {
  const label = esc(item.c) || '—';
  if (!item.cs) return label;
  const url = `pays/pays-${encodeURIComponent(item.cs)}.html`;
  return `<a class="name-link" href="${url}" title="Caractéristiques et liste des tirs de ce pays">${label}</a>`;
}

/* Cellule « CU » (charges utiles) : le nombre de charges utiles du tir (`pc`),
   qui mène à la page des charges utiles filtrée sur le vol. Pour un vol
   habité, l'icône de personne suit le nombre. Le survol détaille les objets
   du tir (étages, débris compris) et les charges utiles. */
function objectsCell(item) {
  const objects = item.o || 0;
  const payloads = item.pc || 0;
  if (!objects && !payloads) return '<span class="dim">—</span>';

  const url = `charges-utiles.html?vol=${encodeURIComponent(item.t)}`;
  const tip = payloads
    ? (item.pi && item.pi !== payloads
      ? `${fmt.format(objects)} objet(s), dont ${fmt.format(payloads)} charge(s) utile(s) — ${fmt.format(item.pi)} mise(s) en orbite — voir le détail`
      : `${fmt.format(objects)} objet(s), dont ${fmt.format(payloads)} charge(s) utile(s) — voir le détail`)
    : `${fmt.format(objects)} objet(s), aucune charge utile cataloguée — voir le détail`;

  return `<a class="pill" href="${url}" title="${esc(tip)}">${fmt.format(payloads)}</a>${crewedIcon(item)}`;
}

/* Cellule « masse en orbite » : une somme inconnue s'affiche « — », pas « 0 ». */
function massCell(item) {
  if (!item.m) return '<span class="dim">—</span>';

  const missing = (item.pi || 0) - (item.pm || 0);
  const tip = `somme des masses connues de ${fmt.format(item.pm || 0)} charge(s) utile(s)`
    + (missing > 0 ? ` ; ${fmt.format(missing)} sans masse au catalogue` : '');

  return `<span title="${esc(tip)}">${fmt.format(item.m)}\u00a0kg</span>`;
}

/* Cellule « destination » : couleur selon l'issue du tir — vert pour un succès,
   rouge pour un échec, neutre pour une issue inconnue. */
const DESTINATION_CLASS = { 'succès': 'dest-ok', 'échec': 'dest-ko' };

function destinationCell(item) {
  if (!item.dd) return '<span class="dim">—</span>';
  const tip = item.dc ? `codes GCAT : ${item.dc}` : '';
  const tone = DESTINATION_CLASS[item.st] || 'dest-unknown';
  return `<span class="${tone}"${tip ? ` title="${esc(tip)}"` : ''}>${esc(item.dd)}</span>`;
}

function render() {
  const tbody = $('tbody');
  const start = (state.page - 1) * state.pageSize;
  const slice = view.slice(start, start + state.pageSize);

  tbody.innerHTML = slice.map((item) => `
    <tr>
      <td class="mono">${esc((item.d || '').slice(0, 10))}</td>
      <td>${launcherCell(item)}</td>
      <td${item.sc ? ` title="Code GCAT : ${esc(item.sc)}"` : ''}>${siteCell(item)}</td>
      <td class="dim"${item.ac ? ` title="Code GCAT : ${esc(item.ac)}"` : ''}>${agencyCell(item)}</td>
      <td${item.cs ? ` title="Code GCAT : ${esc(item.cs)}"` : ''}>${countryCell(item)}</td>
      <td class="num">${objectsCell(item)}</td>
      <td class="num">${massCell(item)}</td>
      <td>${destinationCell(item)}</td>
    </tr>`).join('');

  $('count').textContent = `${fmt.format(view.length)} lancement${view.length > 1 ? 's' : ''}`;
  $('rows-info').textContent = view.length
    ? `${fmt.format(start + 1)}–${fmt.format(Math.min(start + state.pageSize, view.length))} sur ${fmt.format(view.length)}`
    : '';

  const empty = $('empty');
  if (view.length) {
    empty.hidden = true;
    empty.innerHTML = '';
  } else {
    empty.hidden = false;
    empty.innerHTML = '<h2>Aucun lancement</h2><p>Aucun enregistrement ne correspond à ces filtres.</p>';
  }

  renderPager();
}

function fillControls() {
  const launchers = [...new Set(launches.map((item) => item.lv).filter(Boolean))]
    .sort((a, b) => a.localeCompare(b, 'fr'));
  const datalist = $('launcher-list');
  datalist.innerHTML = '';
  for (const launcher of launchers) {
    const option = document.createElement('option');
    option.value = launcher;
    datalist.append(option);
  }

  const sites = [...new Set(launches.map((item) => item.s).filter(Boolean))]
    .sort((a, b) => a.localeCompare(b, 'fr'));
  const select = $('f-site');
  for (const site of sites) select.append(new Option(site, site));

  const countries = [...new Set(launches.map((item) => item.c).filter(Boolean))]
    .sort((a, b) => a.localeCompare(b, 'fr'));
  const countrySelect = $('f-country');
  for (const country of countries) countrySelect.append(new Option(country, country));

  const familySelect = $('f-family');
  const families = new Map();
  for (const item of launches) {
    if (item.fs && item.f && !families.has(item.fs)) families.set(item.fs, item.f);
  }
  for (const [slug, name] of [...families].sort((a, b) => a[1].localeCompare(b[1], 'fr'))) {
    familySelect.append(new Option(name, slug));
  }

  const destinations = [...new Set(launches.flatMap(destinationsOf))]
    .sort((a, b) => a.localeCompare(b, 'fr'));
  const destinationSelect = $('f-destination');
  for (const destination of destinations) {
    destinationSelect.append(new Option(destination, destination));
  }
}

function bind() {
  $('f-query').addEventListener('input', (event) => {
    state.q = event.target.value;
    state.page = 1;
    apply();
  });

  $('f-year-min').addEventListener('input', (event) => {
    state.yMin = Number(event.target.value) || null;
    state.page = 1;
    apply();
  });

  $('f-year-max').addEventListener('input', (event) => {
    state.yMax = Number(event.target.value) || null;
    state.page = 1;
    apply();
  });

  $('f-launcher').addEventListener('input', (event) => {
    state.launcher = event.target.value;
    state.page = 1;
    apply();
  });

  $('f-site').addEventListener('change', (event) => {
    state.site = event.target.value;
    state.page = 1;
    apply();
  });

  $('f-country').addEventListener('change', (event) => {
    state.country = event.target.value;
    state.page = 1;
    apply();
  });

  $('f-destination').addEventListener('change', (event) => {
    state.destination = event.target.value;
    state.page = 1;
    apply();
  });

  $('f-family').addEventListener('change', (event) => {
    state.famille = event.target.value;
    state.page = 1;
    apply();
  });

  $('f-crewed').addEventListener('change', (event) => {
    state.crewed = event.target.value;
    state.page = 1;
    apply();
  });

  $('f-status').addEventListener('change', (event) => {
    state.status = event.target.value;
    state.page = 1;
    apply();
  });

  $('page-size').addEventListener('change', (event) => {
    state.pageSize = Number(event.target.value) || 50;
    state.page = 1;
    apply();
  });

  $('f-reset').addEventListener('click', () => {
    Object.assign(state, {
      q: '', yMin: null, yMax: null, launcher: '', site: '', destination: '',
      country: '', crewed: '', status: '', page: 1, lanceur: '', famille: '', agence: '',
    });
    $('f-query').value = '';
    $('f-year-min').value = '';
    $('f-year-max').value = '';
    $('f-launcher').value = '';
    $('f-site').value = '';
    $('f-country').value = '';
    $('f-destination').value = '';
    $('f-family').value = '';
    $('f-crewed').value = '';
    $('f-status').value = '';
    renderUrlFilters();
    apply();
  });

  for (const button of document.querySelectorAll('[data-sort]')) {
    button.addEventListener('click', () => {
      const key = button.dataset.sort;
      if (state.sort === key) state.dir = -state.dir;
      else {
        state.sort = key;
        state.dir = ['objects', 'mass', 'date', 'crewed'].includes(key) ? -1 : 1;
      }
      state.page = 1;
      apply();
    });
  }
}

/* Paramètres d'URL venant des autres pages, tous en slug (ceux des pages de détail) :
   ?lanceur=<slug>, ?famille=<slug>, ?agence=<slug>, ?pays=<slug>, ?site=<slug>,
   ?annee=<année> (seule ou avec les précédents), ?statut=succès|échec|inconnu,
   ?equipage=1|0. Un slug inconnu ne filtre rien de plus : la liste est vide, et
   le bandeau affiche le slug tel quel. */
function readUrlFilters() {
  const params = new URLSearchParams(window.location.search);
  state.lanceur = params.get('lanceur') || '';
  state.famille = params.get('famille') || '';
  state.agence = params.get('agence') || '';
  const year = Number(params.get('annee')) || null;
  if (year) {
    state.yMin = year;
    state.yMax = year;
    $('f-year-min').value = year;
    $('f-year-max').value = year;
  }
  if (state.famille) $('f-family').value = state.famille;

  const pays = params.get('pays') || '';
  if (pays) {
    const item = launches.find((entry) => entry.cs === pays);
    state.country = item ? item.c : pays;
    $('f-country').value = state.country;
  }
  const site = params.get('site') || '';
  if (site) {
    const item = launches.find((entry) => entry.ss === site);
    state.site = item ? item.s : site;
    $('f-site').value = state.site;
  }
  const statut = params.get('statut') || '';
  if (['succès', 'échec', 'inconnu'].includes(statut)) {
    state.status = statut;
    $('f-status').value = statut;
  }
  const equipage = params.get('equipage') || '';
  if (equipage === '1' || equipage === '0') {
    state.crewed = equipage;
    $('f-crewed').value = equipage;
  }
  renderUrlFilters();
}

/* Bandeau : nomme le lanceur, la famille ou l'année filtrés, avec retour à la liste complète. */
function renderUrlFilters() {
  const note = $('url-filters');
  if (!note) return;
  const parts = [];
  if (state.lanceur) {
    const item = launches.find((entry) => entry.lvs === state.lanceur);
    parts.push(`lanceur : ${item ? item.lv : state.lanceur}`);
  }
  if (state.famille) {
    const item = launches.find((entry) => entry.fs === state.famille);
    parts.push(`famille : ${item ? item.f : state.famille}`);
  }
  if (state.agence) {
    const item = launches.find((entry) => entry.ags === state.agence);
    parts.push(`agence : ${item ? item.a : state.agence}`);
  }
  if (state.country) parts.push(`pays : ${state.country}`);
  if (state.site) parts.push(`site : ${state.site}`);
  if (state.status) parts.push(`statut : ${state.status}`);
  if (state.crewed === '1') parts.push('vols habités');
  if (state.crewed === '0') parts.push('vols sans équipage');
  if (state.yMin && state.yMin === state.yMax) parts.push(`année : ${state.yMin}`);
  note.hidden = parts.length === 0;
  note.replaceChildren();
  if (parts.length === 0) return;
  note.append(document.createTextNode(`Filtré sur ${parts.join(' · ')} — `));
  const link = document.createElement('a');
  link.className = 'name-link';
  link.href = 'launches.html';
  link.textContent = 'tous les lancements';
  note.append(link);
}

async function boot() {
  try {
    const response = await fetch('data/launches.json', { cache: 'no-cache' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);

    const payload = await response.json();
    launches = payload.launches || [];
    $('ds-rows')?.replaceChildren(document.createTextNode(fmt.format(payload.source_rows || 0)));

    fillControls();
    bind();
    readUrlFilters();
    apply();
  } catch (error) {
    $('count').textContent = 'indisponible';
    const empty = $('empty');
    empty.hidden = false;
    empty.innerHTML = '<h2>Données indisponibles</h2><p>Le fichier <code>data/launches.json</code> n\'a pas pu être chargé.</p>';
  }
}

boot();