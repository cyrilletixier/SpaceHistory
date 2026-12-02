#!/usr/bin/env python3
"""Télécharge les fichiers TSV du GCAT (Jonathan McDowell) et les place dans data/gcat/.

    python3 scripts/fetch_gcat.py --out data/gcat

Le script est idempotent : il ne re-télécharge que si le fichier distant a changé
(ETag / Last-Modified). Les fichiers sont écrits atomiquement via un .tmp + rename.
"""