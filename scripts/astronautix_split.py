#!/usr/bin/env python3
"""Découpe les pages de chronologie Astronautix en un fichier .raw par événement.

Usage : python3 scripts/astronautix_split.py <dossier_des_pages_html> <dossier_de_sortie>

Entrée : des fichiers <année>chronology.html (1957 à 2018).
Sortie : <sortie>/<année>/<mois>/news-<jour>-<compteur>.raw
         et <sortie>/manifest.tsv (une ligne par fichier produit).

Règles (voir README.md) :
- un événement = un <li> de premier niveau sous un titre <h3> de date ;
- le contenu brut du <li> est écrit tel quel (HTML non modifié) ;
- les lignes « Launch Site », « Launch Vehicle »… placées avant la liste
  <ul> d'un jour sont ajoutées en tête du premier événement de cette liste ;
- date inconnue ou partielle : mois inconnu -> dossier « sans-mois », jour
  inconnu -> « 00 ».
"""
import csv
import glob
import html
import os
import re
import sys

MOIS = {
    'january': 1, 'jan': 1, 'february': 2, 'feb': 2, 'march': 3, 'mar': 3,
    'april': 4, 'apr': 4, 'may': 5, 'june': 6, 'jun': 6, 'july': 7, 'jul': 7,
    'august': 8, 'aug': 8, 'september': 9, 'sep': 9, 'october': 10, 'oct': 10,
    'november': 11, 'nov': 11, 'december': 12, 'dec': 12,
}
MOIS_RE = r'(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'


def parse_heading(text, page_year):
    """Retourne (annee, mois|None, jour|None, remarque)."""
    t = html.unescape(re.sub(r'<[^>]+>', ' ', text))
    t = re.sub(r'\s+', ' ', t).strip().rstrip('?').strip()
    remarque = []
    m = re.match(r'^(\d{4})\s+' + MOIS_RE + r'\s+(\d{1,2})\b', t)
    if m:
        annee, mois, jour = int(m.group(1)), MOIS[m.group(2).lower()], int(m.group(3))
        if re.match(r'\s*[-–]', t[m.end(3):]):
            remarque.append('plage de dates : premier jour retenu')
        if annee != page_year:
            remarque.append(f'année du titre {annee} différente de la page {page_year}')
        return annee, mois, jour, remarque, t
    m = re.match(r'^' + MOIS_RE + r'\s+(\d{1,2})\s*,?\s+(\d{4})$', t)
    if m:
        return int(m.group(3)), MOIS[m.group(1).lower()], int(m.group(2)), remarque, t
    m = re.match(r'^(\d{4})\s+' + MOIS_RE + r'$', t)
    if m:
        return int(m.group(1)), MOIS[m.group(2).lower()], None, remarque, t
    m = re.match(r'^' + MOIS_RE + r'\s+(\d{4})$', t)
    if m:
        return int(m.group(2)), MOIS[m.group(1).lower()], None, remarque, t
    m = re.match(r'^(\d{4})\b', t)
    if m:
        annee = int(m.group(1))
        remarque.append('date partielle (année seule, saison ou trimestre)')
        if annee != page_year:
            remarque.append(f'année du titre {annee} différente de la page {page_year}')
        return annee, None, None, remarque, t
    remarque.append('titre de date non reconnu')
    return page_year, None, None, remarque, t


def split_page(path, page_year):
    s = open(path, encoding='utf-8', errors='replace').read()
    st = s.find('astx-chronology__events')
    end = s.find('</section>', st)
    body = s[st:end]
    tokens = re.finditer(r'<h3[^>]*>.*?</h3>|</?li\b[^>]*>', body, re.S)
    events = []  # dict(heading, raw_li, preamble, page)
    heading = None
    depth = 0
    li_start = None
    pre_start = 0
    preamble = ''
    for tok in tokens:
        txt = tok.group(0)
        if txt.startswith('<h3'):
            if depth > 0 and li_start is not None:
                # <li> jamais refermé (HTML source) : l'événement va jusqu'au titre suivant
                events.append({'heading': heading, 'raw': body[li_start:tok.start()],
                               'preamble': preamble, 'page': path, 'non_ferme': True})
                depth = 0
                pre_start = tok.start()
            # texte résiduel avant ce titre, hors événement : signalé
            residu = re.sub(r'<ul>|</ul>|\s', '', body[pre_start:tok.start()])
            if residu and heading is not None:
                events.append({'heading': heading, 'raw': None, 'preamble': '', 'page': path})
            heading = txt
            preamble = ''
            pre_start = tok.end()
            continue
        if txt.lower().startswith('<li') and depth == 0:
            preamble = body[pre_start:tok.start()]
            if re.sub(r'<ul>|</ul>|\s', '', preamble) == '':
                preamble = ''
            else:
                preamble = preamble.strip()
            li_start = tok.start()
        if txt.lower().startswith('<li'):
            depth += 1
        elif txt.lower().startswith('</li'):
            depth -= 1
            if depth == 0:
                events.append({'heading': heading, 'raw': body[li_start:tok.end()],
                               'preamble': preamble, 'page': path})
                pre_start = tok.end()
                preamble = ''
    return events


def main():
    src, out = sys.argv[1], sys.argv[2]
    rows = []
    compteur = {}
    anomalies_total = 0
    for f in sorted(glob.glob(os.path.join(src, '*chronology.html')), key=lambda p: int(os.path.basename(p)[:4])):
        page_year = int(os.path.basename(f)[:4])
        for ev in split_page(f, page_year):
            if ev['raw'] is None:
                rows.append([os.path.basename(f), '', ev['heading'], '', 'orphelin', 'texte sans événement'])
                continue
            annee, mois, jour, remarque, titre = parse_heading(ev['heading'] or '', page_year)
            cle = (annee, mois, jour)
            compteur[cle] = compteur.get(cle, 0) + 1
            dossier = os.path.join(out, str(annee), f'{mois:02d}' if mois else 'sans-mois')
            nom = f"news-{jour if jour else '00'}-{compteur[cle]}.raw"
            contenu = ev['raw']
            if ev['preamble']:
                contenu = ev['preamble'] + '\n' + contenu
                pass  # en-tête de liste : pas une anomalie
            os.makedirs(dossier, exist_ok=True)
            with open(os.path.join(dossier, nom), 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(contenu + '\n')
            if ev.get('non_ferme'):
                remarque.append("balise li non fermée dans la source ; contenu jusqu'au titre suivant")
            anomalies_total += bool(remarque)
            rows.append([os.path.relpath(os.path.join(dossier, nom), out), os.path.basename(f), titre,
                         str(annee), 'ok' if not remarque else 'à vérifier', '; '.join(remarque)])
    with open(os.path.join(out, 'manifest.tsv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t')
        w.writerow(['fichier', 'page_source', 'titre_date', 'annee', 'statut', 'remarque'])
        w.writerows(rows)
    print(f'{len(rows)} lignes, {anomalies_total} à vérifier')


if __name__ == '__main__':
    main()
