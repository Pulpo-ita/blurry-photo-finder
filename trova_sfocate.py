#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trova foto sfocate - versione 1

Analizza tutte le foto JPEG di una cartella, misura quanto sono nitide e
SPOSTA quelle sfocate in una sottocartella "Sfocate_da_rivedere".
Non cancella mai niente: le foto si possono sempre rimettere a posto.

Come misura la nitidezza:
  - riduce la foto a una dimensione standard (cosi' il risultato non dipende
    dai megapixel della fotocamera);
  - divide la foto in una griglia di 8x8 zone e calcola la nitidezza di ogni
    zona (varianza del Laplaciano, un metodo classico che misura quanti
    "bordi netti" ci sono);
  - il punteggio finale e' la media delle 4 zone piu' nitide. Cosi' una foto
    con soggetto a fuoco e sfondo volutamente sfocato (es. ritratto) NON viene
    scartata: basta che una parte della foto sia nitida.

Uso:
  python3 trova_sfocate.py CARTELLA                (sposta le sfocate)
  python3 trova_sfocate.py CARTELLA --prova        (solo elenco, non sposta niente)
  python3 trova_sfocate.py CARTELLA --soglia 60    (soglia diversa)
  python3 trova_sfocate.py CARTELLA --ripristina   (rimette a posto le foto spostate)
  python3 trova_sfocate.py CARTELLA --migliora     (crea copie ritoccate delle foto
                                                   rimaste nella cartella, in "Migliorate")

Ritocco automatico (--migliora): bilanciamento del bianco, livelli/esposizione,
leggero contrasto e colore, nitidezza. Gli originali NON vengono mai modificati:
le copie finiscono nella sottocartella "Migliorate" con lo stesso nome, alla
stessa risoluzione e con i dati EXIF. JPEG qualita' 98 (4:4:4), oppure TIFF
senza alcuna perdita con --tiff.
"""

import argparse
import csv
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

SOGLIA_PREDEFINITA = 100.0
NOME_CARTELLA_SFOCATE = "Sfocate_da_rivedere"
NOME_RAPPORTO = "rapporto_nitidezza.csv"
NOME_CARTELLA_MIGLIORATE = "Migliorate"
ESTENSIONI = {".jpg", ".jpeg"}
LATO_LUNGO = 1600   # px a cui viene ridotta ogni foto prima dell'analisi
GRIGLIA = 8         # 8x8 zone
ZONE_MIGLIORI = 4   # quante zone piu' nitide considerare


def punteggio_nitidezza(percorso: Path) -> float:
    """Restituisce un numero: piu' e' alto, piu' la foto e' nitida."""
    with Image.open(percorso) as img:
        img = ImageOps.exif_transpose(img)
        img.draft("L", (LATO_LUNGO, LATO_LUNGO))  # lettura veloce dei JPEG grandi
        img = img.convert("L")
        img.thumbnail((LATO_LUNGO, LATO_LUNGO), Image.LANCZOS)
        # leggera sfocatura per non scambiare il rumore (ISO alti) per dettaglio
        img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
        g = np.asarray(img, dtype=np.float32)

    # Laplaciano 3x3 (4-vicini)
    lap = (g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
           - 4.0 * g[1:-1, 1:-1])

    h, w = lap.shape
    valori = []
    for r in range(GRIGLIA):
        for c in range(GRIGLIA):
            zona = lap[r * h // GRIGLIA:(r + 1) * h // GRIGLIA,
                       c * w // GRIGLIA:(c + 1) * w // GRIGLIA]
            if zona.size:
                valori.append(float(zona.var()))
    valori.sort(reverse=True)
    migliori = valori[:ZONE_MIGLIORI]
    return sum(migliori) / len(migliori)


def trova_foto(cartella: Path):
    return sorted(p for p in cartella.iterdir()
                  if p.is_file() and p.suffix.lower() in ESTENSIONI
                  and not p.name.startswith("._"))


def destinazione_libera(dest: Path) -> Path:
    """Evita di sovrascrivere un file con lo stesso nome."""
    if not dest.exists():
        return dest
    n = 1
    while True:
        alt = dest.with_name(f"{dest.stem}_{n}{dest.suffix}")
        if not alt.exists():
            return alt
        n += 1


def _curva(stat_img: Image.Image):
    """Calcola, da una versione piccola della foto, le curve di correzione
    (una tabella da 256 valori per ciascun canale R, G, B)."""
    a = np.asarray(stat_img, dtype=np.float32) / 255.0
    lum = a @ np.array([0.299, 0.587, 0.114], dtype=np.float32)

    # 1) Bilanciamento del bianco "grigio medio", moderato: si usano solo i
    #    toni medi (niente cieli bruciati o ombre nere) e correzioni limitate.
    medi = (lum > 0.15) & (lum < 0.85)
    campione = a[medi] if medi.sum() > 1000 else a.reshape(-1, 3)
    media = campione.mean(axis=0) + 1e-6
    guadagni = np.clip(media.mean() / media, 0.88, 1.12)
    guadagni = 1.0 + 0.6 * (guadagni - 1.0)

    # 2) Livelli: allarga i toni tra il punto piu' scuro e il piu' chiaro
    #    (ignorando lo 0,3% estremo), senza esagerare.
    lo = min(float(np.percentile(lum, 0.3)), 0.10)
    hi = max(float(np.percentile(lum, 99.7)), 0.85)

    # 3) Esposizione: se la foto e' molto scura o molto chiara, gamma moderata
    lum_liv = np.clip((lum - lo) / (hi - lo), 0, 1)
    mediana = float(np.median(lum_liv))
    gamma = 1.0
    if 0.02 < mediana < 0.38:
        gamma = np.clip(np.log(0.42) / np.log(mediana), 0.72, 1.0)
    elif mediana > 0.62:
        gamma = np.clip(np.log(0.55) / np.log(mediana), 1.0, 1.25)

    x = np.arange(256, dtype=np.float32) / 255.0
    tabelle = []
    for c in range(3):
        v = x * guadagni[c]
        v = np.clip((v - lo) / (hi - lo), 0, 1) * 0.75 + np.clip(v, 0, 1) * 0.25
        v = v ** gamma
        # 4) leggera curva a S per un po' piu' di contrasto
        s_curve = 0.5 - 0.5 * np.cos(np.pi * v)
        v = 0.8 * v + 0.2 * s_curve
        tabelle.extend(np.clip(v * 255.0 + 0.5, 0, 255).astype(np.uint8).tolist())
    return tabelle


def migliora_foto(sorgente: Path, destinazione: Path, tiff: bool = False) -> None:
    """Crea una copia ritoccata. Stessa risoluzione dell'originale, stessi dati
    EXIF (data, fotocamera, ...) e profilo colore. In JPEG usa la qualita'
    massima pratica (98, senza riduzione del colore 4:4:4); in TIFF non c'e'
    nessuna perdita di compressione."""
    with Image.open(sorgente) as originale:
        exif = originale.getexif()
        icc = originale.info.get("icc_profile")
        dpi = originale.info.get("dpi")
        img = ImageOps.exif_transpose(originale).convert("RGB")
    if 0x0112 in exif:          # la foto e' gia' stata raddrizzata
        exif[0x0112] = 1

    piccola = img.copy()
    piccola.thumbnail((800, 800))
    img = img.point(_curva(piccola))
    img = ImageEnhance.Color(img).enhance(1.08)        # colori un filo piu' vivi
    raggio = max(1.0, max(img.size) / 3000.0)          # nitidezza proporzionata
    img = img.filter(ImageFilter.UnsharpMask(radius=raggio, percent=55, threshold=3))

    extra = {"exif": exif.tobytes()} if exif else {}
    if icc:
        extra["icc_profile"] = icc
    if dpi:
        extra["dpi"] = dpi
    if tiff:
        img.save(destinazione, "TIFF", compression="tiff_adobe_deflate", **extra)
    else:
        img.save(destinazione, "JPEG", quality=98, subsampling=0,
                 optimize=True, **extra)


def migliora_cartella(cartella: Path, tiff: bool = False) -> int:
    foto = trova_foto(cartella)
    if not foto:
        print("Nessuna foto JPEG da migliorare in", cartella)
        return 0
    dest_dir = cartella / NOME_CARTELLA_MIGLIORATE
    dest_dir.mkdir(exist_ok=True)
    print(f"Creo copie migliorate di {len(foto)} foto in {dest_dir}\n")
    fatte = 0
    for i, p in enumerate(foto, 1):
        dest = dest_dir / (p.stem + ".tif" if tiff else p.name)
        if dest.exists():
            print(f"  [{i}/{len(foto)}] {p.name}: gia' fatta, salto")
            continue
        try:
            migliora_foto(p, dest, tiff)
            fatte += 1
            print(f"  [{i}/{len(foto)}] {p.name}: fatta")
        except Exception as e:
            print(f"  [{i}/{len(foto)}] {p.name}: impossibile ({e})")
    print(f"\nPronte {fatte} copie migliorate in: {dest_dir}")
    print("Gli originali non sono stati toccati.")
    return 0


def ripristina(cartella: Path) -> int:
    sottocartella = cartella / NOME_CARTELLA_SFOCATE
    if not sottocartella.is_dir():
        print("Non c'e' nessuna cartella", NOME_CARTELLA_SFOCATE, "da ripristinare.")
        return 0
    n = 0
    for p in trova_foto(sottocartella):
        shutil.move(str(p), str(destinazione_libera(cartella / p.name)))
        n += 1
    print(f"Rimesse a posto {n} foto in: {cartella}")
    try:
        sottocartella.rmdir()
    except OSError:
        pass
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Trova e mette da parte le foto sfocate.")
    ap.add_argument("cartella", help="cartella che contiene le foto JPEG")
    ap.add_argument("--soglia", type=float, default=SOGLIA_PREDEFINITA,
                    help=f"sotto questo punteggio la foto e' considerata sfocata "
                         f"(predefinita {SOGLIA_PREDEFINITA:g}). Piu' alta = piu' severo.")
    ap.add_argument("--prova", action="store_true",
                    help="mostra solo il risultato, senza spostare nessuna foto")
    ap.add_argument("--ripristina", action="store_true",
                    help="rimette nella cartella originale le foto spostate")
    ap.add_argument("--migliora", action="store_true",
                    help="crea copie ritoccate delle foto nella cartella 'Migliorate'")
    ap.add_argument("--tiff", action="store_true",
                    help="con --migliora: salva le copie in TIFF, senza alcuna perdita")
    args = ap.parse_args(argv)

    cartella = Path(args.cartella.strip().strip("'\"")).expanduser()
    if not cartella.is_dir():
        print(f"ERRORE: la cartella non esiste: {cartella}")
        return 1

    if args.ripristina:
        return ripristina(cartella)
    if args.migliora:
        return migliora_cartella(cartella, args.tiff)

    foto = trova_foto(cartella)
    if not foto:
        print("Nessuna foto JPEG trovata in", cartella)
        return 0

    print(f"Analizzo {len(foto)} foto in {cartella}  (soglia: {args.soglia:g})\n")
    risultati = []
    for i, p in enumerate(foto, 1):
        try:
            s = punteggio_nitidezza(p)
        except Exception as e:  # file rovinato o non leggibile
            print(f"  [{i}/{len(foto)}] {p.name}: impossibile leggerla ({e})")
            continue
        sfocata = s < args.soglia
        risultati.append((p, s, sfocata))
        print(f"  [{i}/{len(foto)}] {p.name:<30} punteggio {s:8.1f}  "
              f"{'SFOCATA' if sfocata else 'ok'}")

    # Rapporto CSV (si apre con Numbers o Excel)
    rapporto = cartella / NOME_RAPPORTO
    with open(rapporto, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["foto", "punteggio", "esito"])
        for p, s, sf in sorted(risultati, key=lambda r: r[1]):
            wr.writerow([p.name, f"{s:.1f}".replace(".", ","),
                         "sfocata" if sf else "nitida"])

    sfocate = [r for r in risultati if r[2]]
    print(f"\nRisultato: {len(sfocate)} sfocate su {len(risultati)} foto.")
    print(f"Rapporto completo (dalla meno alla piu' nitida): {rapporto}")

    if not sfocate:
        return 0
    if args.prova:
        print("\nModalita' prova: nessuna foto e' stata spostata.")
        return 0

    dest_dir = cartella / NOME_CARTELLA_SFOCATE
    dest_dir.mkdir(exist_ok=True)
    for p, _, _ in sfocate:
        shutil.move(str(p), str(destinazione_libera(dest_dir / p.name)))
    print(f"\nHo spostato {len(sfocate)} foto in: {dest_dir}")
    print("Controllale: quelle davvero da buttare cancellale tu dal Finder; "
          "quelle buone rimettile nella cartella di partenza.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
