#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
riduci_sfocatura.py - Rende meno sfocate le foto (leggermente fuori fuoco).

Come funziona:
  La sfocatura "da fuoco sbagliato" e' come se ogni punto della foto fosse
  stato spalmato su un piccolo dischetto. L'algoritmo di Richardson-Lucy
  (deconvoluzione) prova a "rimettere insieme" quei punti: a ogni passaggio
  confronta la foto con una versione risfocata della stima e corregge la
  differenza. Lavora solo sulla luminosita' (i colori restano com'erano, cosi'
  non compaiono aloni colorati), e alla fine attenua il rumore creato.

Cosa aspettarsi (onestamente):
  - sfocatura LIEVE (foto "morbida", fuoco appena mancato): miglioramento
    visibile;
  - sfocatura MEDIA: migliora, ma non torna come una foto a fuoco;
  - foto MOLTO sfocate o MOSSE (scie): nessun programma le recupera davvero;
    forzando compaiono aloni e "grana".

Gli originali NON vengono mai modificati: le copie vanno nella sottocartella
"Meno_sfocate", stessa risoluzione, stessi dati EXIF e profilo colore,
JPEG qualita' 98 (4:4:4) oppure TIFF senza nessuna perdita (--tiff).

Uso:
  python3 riduci_sfocatura.py CARTELLA_O_FOTO
  python3 riduci_sfocatura.py CARTELLA --forza forte
  python3 riduci_sfocatura.py CARTELLA --tiff

Installazione:  pip3 install pillow numpy scipy
"""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import gaussian_filter

ESTENSIONI = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
NOME_CARTELLA = "Meno_sfocate"

# Livelli di forza. "raggio" e' la sfocatura che si vuole togliere, misurata su
# una foto ridotta a 3000 px di lato lungo (viene adattata alla risoluzione
# reale); "passaggi" sono le iterazioni di Richardson-Lucy.
FORZA = {
    "lieve": {"raggio": 1.0, "passaggi": 8},
    "media": {"raggio": 1.6, "passaggi": 12},
    "forte": {"raggio": 2.3, "passaggi": 16},
}
LATO_RIFERIMENTO = 3000


def richardson_lucy(y, sigma, passaggi):
    """Deconvoluzione di Richardson-Lucy con PSF gaussiana.
    y: luminosita' in [0,1] (float32). La PSF gaussiana e' simmetrica, quindi
    la convoluzione "inversa" e' la stessa sfocatura."""
    eps = 1e-4
    y = np.clip(y, eps, 1.0)
    stima = y.copy()
    for _ in range(passaggi):
        risfocata = gaussian_filter(stima, sigma, mode="reflect")
        rapporto = y / np.maximum(risfocata, eps)
        correzione = gaussian_filter(rapporto, sigma, mode="reflect")
        # smorzamento: correzioni limitate per evitare aloni
        stima *= np.clip(correzione, 0.6, 1.6)
        np.clip(stima, eps, 1.0, out=stima)
    return stima


def migliora_nitidezza(img: Image.Image, forza: str) -> Image.Image:
    par = FORZA[forza]
    sigma = par["raggio"] * max(img.size) / LATO_RIFERIMENTO
    sigma = max(sigma, 0.6)

    ycc = img.convert("YCbCr")
    y, cb, cr = ycc.split()
    lum = np.asarray(y, dtype=np.float32) / 255.0

    nitida = richardson_lucy(lum, sigma, par["passaggi"])

    # Antirumore leggero: la deconvoluzione amplifica la grana. Togliamo il
    # rumore "finissimo" solo dove l'immagine e' piatta (cielo, pelle).
    liscia = gaussian_filter(nitida, 0.6)
    dettaglio = np.abs(gaussian_filter(lum, 1.0) - gaussian_filter(lum, 3.0))
    peso_bordi = np.clip(dettaglio / 0.03, 0, 1)          # 1 sui contorni, 0 nelle zone piatte
    nitida = peso_bordi * nitida + (1 - peso_bordi) * (0.5 * nitida + 0.5 * liscia)

    nuova_y = Image.fromarray(np.clip(nitida * 255.0 + 0.5, 0, 255).astype(np.uint8), "L")
    return Image.merge("YCbCr", (nuova_y, cb, cr)).convert("RGB")


def punteggio(img: Image.Image) -> float:
    """Stessa misura di nitidezza di trova_sfocate.py (per vedere il miglioramento)."""
    g = img.convert("L")
    g.thumbnail((1600, 1600))
    a = np.asarray(g, dtype=np.float32)
    a = gaussian_filter(a, 0.8)
    lap = a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:] - 4 * a[1:-1, 1:-1]
    h, w = lap.shape
    zone = sorted((lap[r*h//8:(r+1)*h//8, c*w//8:(c+1)*w//8].var()
                   for r in range(8) for c in range(8)), reverse=True)
    return float(np.mean(zone[:4]))


def elabora(sorgente: Path, dest_dir: Path, forza: str, tiff: bool):
    with Image.open(sorgente) as orig:
        exif = orig.getexif()
        icc = orig.info.get("icc_profile")
        dpi = orig.info.get("dpi")
        img = ImageOps.exif_transpose(orig).convert("RGB")
    if 0x0112 in exif:
        exif[0x0112] = 1  # la foto e' gia' stata raddrizzata

    prima = punteggio(img)
    risultato = migliora_nitidezza(img, forza)
    dopo = punteggio(risultato)

    extra = {}
    if exif:
        extra["exif"] = exif.tobytes()
    if icc:
        extra["icc_profile"] = icc
    if dpi:
        extra["dpi"] = dpi
    if tiff:
        dest = dest_dir / (sorgente.stem + ".tif")
        risultato.save(dest, "TIFF", compression="tiff_adobe_deflate", **extra)
    else:
        dest = dest_dir / (sorgente.stem + ".jpg")
        risultato.save(dest, "JPEG", quality=98, subsampling=0, optimize=True, **extra)
    return prima, dopo, dest


def main():
    ap = argparse.ArgumentParser(description="Rende meno sfocate le foto (copie, originali intatti).")
    ap.add_argument("percorso", help="una foto oppure una cartella di foto")
    ap.add_argument("--forza", choices=list(FORZA), default="media",
                    help="quanta sfocatura togliere (predefinita: media)")
    ap.add_argument("--tiff", action="store_true", help="salva le copie in TIFF senza perdita")
    args = ap.parse_args()

    percorso = Path(args.percorso.strip().strip("'\"")).expanduser()
    if percorso.is_file():
        foto, base = [percorso], percorso.parent
    elif percorso.is_dir():
        base = percorso
        foto = sorted(p for p in percorso.iterdir()
                      if p.is_file() and p.suffix.lower() in ESTENSIONI and not p.name.startswith("._"))
    else:
        sys.exit(f"ERRORE: non trovo {percorso}")
    if not foto:
        sys.exit(f"Nessuna foto trovata in {percorso}")

    dest_dir = base / NOME_CARTELLA
    dest_dir.mkdir(exist_ok=True)
    print(f"Riduco la sfocatura di {len(foto)} foto (forza: {args.forza})")
    print(f"Le copie vanno in: {dest_dir}  -  gli originali non vengono toccati.\n")

    for i, p in enumerate(foto, 1):
        try:
            prima, dopo, dest = elabora(p, dest_dir, args.forza, args.tiff)
            print(f"  [{i}/{len(foto)}] {p.name:<30} nitidezza {prima:7.1f} -> {dopo:7.1f}")
        except Exception as e:
            print(f"  [{i}/{len(foto)}] {p.name:<30} impossibile ({e})")

    print("\nFatto. Confronta le copie con gli originali ingrandendo al 100%.")
    print("Se vedi aloni attorno ai contorni, riprova con --forza lieve.")


if __name__ == "__main__":
    main()
