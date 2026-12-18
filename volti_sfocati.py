#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
volti_sfocati.py - Trova le foto in cui i VOLTI sono sfocati.

Per ogni immagine della cartella di input:
  1. rileva i volti con OpenCV (Haar Cascade, incluso in opencv-python:
     non serve scaricare nessun modello);
  2. ritaglia ogni volto e lo porta a una dimensione standard, cosi' lo sfondo
     non influisce e i volti grandi e piccoli sono confrontabili;
  3. calcola la nitidezza del ritaglio con la varianza del Laplaciano
     (cv2.Laplacian): valori alti = tanti contorni netti = volto a fuoco;
  4. considera solo i volti in PRIMO PIANO (i piu' grandi): quelli piccoli
     sullo sfondo, che e' normale siano sfocati, vengono ignorati;
  5. se il volto piu' nitido tra quelli in primo piano e' sotto la soglia, la foto e'
     considerata "sfocata" e viene spostata (o eliminata) - ma SOLO se
     DRY_RUN e' False. Con DRY_RUN = True (predefinito) mostra soltanto cosa
     farebbe.

Le foto in cui non viene trovato nessun volto non vengono mai toccate:
vengono solo elencate a parte.

Uso rapido:
    python3 volti_sfocati.py                         # usa le impostazioni qui sotto
    python3 volti_sfocati.py ~/Pictures/Gita         # cartella diversa
    python3 volti_sfocati.py ~/Pictures/Gita --soglia 80
    python3 volti_sfocati.py ~/Pictures/Gita --esegui   # disattiva il dry run

Installazione:  pip3 install "opencv-python>=4.8,<5"
(OpenCV 5 ha tolto gli Haar Cascade dal pacchetto base: serve la serie 4.x)
"""

import argparse
import csv
import shutil
import sys
from pathlib import Path

import cv2

# =============================================================================
# IMPOSTAZIONI - modifica qui (oppure usa le opzioni da riga di comando)
# =============================================================================

INPUT_DIR = "~/Pictures/Da_controllare"   # cartella con le foto da analizzare
OUTPUT_DIR = None        # cartella delle scartate; None = "<INPUT_DIR>/sfocate"
THRESHOLD = 60.0         # soglia: volto con punteggio < soglia = sfocato
DRY_RUN = True           # True = mostra soltanto, non modifica nessun file
AZIONE = "sposta"        # "sposta" in OUTPUT_DIR, oppure "elimina" (definitivo!)

# Volti in PRIMO PIANO: si valutano solo i volti grandi almeno questa frazione
# del volto piu' grande della foto. Con 0.5, un volto alto meno della meta' del
# soggetto principale e' considerato "sullo sfondo" e non conta (e' normale che
# sia sfocato). Metti 0 per valutare tutti i volti.
PRIMO_PIANO = 0.5

# Come giudicare le foto con piu' volti in primo piano:
#   "migliore" -> sfocata solo se TUTTI i volti sono sotto soglia
#                 (una foto di gruppo con un volto a fuoco si salva)
#   "peggiore" -> sfocata se ANCHE UN SOLO volto e' sotto soglia (piu' severo)
CRITERIO = "migliore"

ESTENSIONI = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

# Parametri del rilevamento volti
LATO_ANALISI = 1600      # la foto viene ridotta a questo lato lungo per cercare i volti
DIMENSIONE_MIN_VOLTO = 0.04  # volto minimo = 4% del lato corto (ignora volti minuscoli)
LATO_RITAGLIO = 200      # i volti piu' grandi vengono ridotti a 200x200 px prima della misura
VOLTO_MIN_PX = 80        # volti piu' piccoli di 80 px (nella foto originale) sono troppo
                         # piccoli per giudicarne il fuoco: vengono ignorati
MARGINE_INTERNO = 0.10   # toglie il 10% sui bordi del riquadro (capelli/sfondo)

# =============================================================================


def carica_rilevatori():
    """Carica i classificatori Haar inclusi in OpenCV (frontale + profilo)."""
    base = Path(cv2.data.haarcascades)
    frontale = cv2.CascadeClassifier(str(base / "haarcascade_frontalface_default.xml"))
    profilo = cv2.CascadeClassifier(str(base / "haarcascade_profileface.xml"))
    if frontale.empty():
        sys.exit("ERRORE: impossibile caricare il rilevatore di volti di OpenCV.")
    return frontale, profilo


def leggi_immagine(percorso: Path):
    """Legge un'immagine anche se il percorso contiene accenti o spazi.
    cv2.imread applica gia' la rotazione EXIF delle foto scattate in verticale."""
    img = cv2.imread(str(percorso), cv2.IMREAD_COLOR)
    if img is None:  # fallback per percorsi particolari
        import numpy as np
        dati = np.fromfile(str(percorso), dtype=np.uint8)
        img = cv2.imdecode(dati, cv2.IMREAD_COLOR)
    return img


def unisci_riquadri(riquadri, soglia_sovrapposizione=0.3):
    """Elimina i doppioni (lo stesso volto trovato da frontale e profilo)."""
    tenuti = []
    for (x, y, w, h) in sorted(riquadri, key=lambda r: r[2] * r[3], reverse=True):
        doppio = False
        for (X, Y, W, H) in tenuti:
            ix = max(0, min(x + w, X + W) - max(x, X))
            iy = max(0, min(y + h, Y + H) - max(y, Y))
            if ix * iy > soglia_sovrapposizione * min(w * h, W * H):
                doppio = True
                break
        if not doppio:
            tenuti.append((x, y, w, h))
    return tenuti


def trova_volti(grigio, frontale, profilo):
    """Restituisce i riquadri (x, y, w, h) dei volti trovati nell'immagine grigia."""
    lato_min = max(24, int(min(grigio.shape[:2]) * DIMENSIONE_MIN_VOLTO))
    param = dict(scaleFactor=1.1, minNeighbors=6, minSize=(lato_min, lato_min))

    riquadri = list(frontale.detectMultiScale(grigio, **param))
    if not profilo.empty():
        riquadri += list(profilo.detectMultiScale(grigio, **param))
        # il classificatore di profilo vede solo un lato: proviamo anche l'immagine specchiata
        specchiata = cv2.flip(grigio, 1)
        larghezza = grigio.shape[1]
        for (x, y, w, h) in profilo.detectMultiScale(specchiata, **param):
            riquadri.append((larghezza - x - w, y, w, h))
    return unisci_riquadri([tuple(int(v) for v in r) for r in riquadri])


def nitidezza_volto(grigio_originale, riquadro, scala):
    """Varianza del Laplaciano calcolata SOLO sul ritaglio del volto.

    Il ritaglio viene preso dalla foto a piena risoluzione (riportando le
    coordinate con `scala`), stretto leggermente per escludere lo sfondo,
    e, se piu' grande, ridotto a LATO_RITAGLIO x LATO_RITAGLIO: cosi' il
    punteggio dipende poco da quanto e' grande il volto nella foto.
    (Non si ingrandisce mai: ingrandire un volto piccolo lo renderebbe
    artificialmente "morbido".) Restituisce None se il volto e' troppo piccolo."""
    x, y, w, h = (int(round(v / scala)) for v in riquadro)
    if min(w, h) < VOLTO_MIN_PX:
        return None
    mx, my = int(w * MARGINE_INTERNO), int(h * MARGINE_INTERNO)
    volto = grigio_originale[y + my:y + h - my, x + mx:x + w - mx]
    if volto.size == 0:
        return 0.0
    if min(volto.shape[:2]) > LATO_RITAGLIO:
        volto = cv2.resize(volto, (LATO_RITAGLIO, LATO_RITAGLIO), interpolation=cv2.INTER_AREA)
    volto = cv2.GaussianBlur(volto, (3, 3), 0)   # attenua il rumore (ISO alti)
    return float(cv2.Laplacian(volto, cv2.CV_64F).var())


def volti_in_primo_piano(riquadri, frazione):
    """Tiene solo i volti grandi almeno `frazione` del volto piu' grande.
    La dimensione di un volto e' il lato del suo riquadro: chi e' piu' vicino
    alla fotocamera appare piu' grande, chi e' sullo sfondo piu' piccolo."""
    if not riquadri or frazione <= 0:
        return riquadri
    lato = lambda r: (r[2] * r[3]) ** 0.5
    piu_grande = max(lato(r) for r in riquadri)
    return [r for r in riquadri if lato(r) >= frazione * piu_grande]


def analizza(percorso: Path, frontale, profilo, primo_piano=PRIMO_PIANO):
    """Restituisce (punteggi dei volti in primo piano, numero totale di volti trovati).
    La lista e' vuota se non ci sono volti abbastanza grandi da giudicare."""
    img = leggi_immagine(percorso)
    if img is None:
        raise ValueError("file non leggibile")
    grigio = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Il rilevamento si fa su una copia ridotta (molto piu' veloce)
    scala = min(1.0, LATO_ANALISI / max(grigio.shape[:2]))
    piccola = cv2.resize(grigio, None, fx=scala, fy=scala, interpolation=cv2.INTER_AREA) \
        if scala < 1.0 else grigio
    piccola = cv2.equalizeHist(piccola)  # aiuta con foto in controluce

    tutti = trova_volti(piccola, frontale, profilo)
    davanti = volti_in_primo_piano(tutti, primo_piano)
    punteggi = [nitidezza_volto(grigio, r, scala) for r in davanti]
    return [s for s in punteggi if s is not None], len(tutti)


def destinazione_libera(dest: Path) -> Path:
    """Non sovrascrive mai un file con lo stesso nome."""
    n = 1
    while dest.exists():
        dest = dest.with_name(f"{dest.stem}_{n}{dest.suffix}")
        n += 1
    return dest


def main():
    ap = argparse.ArgumentParser(description="Trova le foto con i volti sfocati.")
    ap.add_argument("cartella", nargs="?", default=INPUT_DIR, help="cartella delle foto")
    ap.add_argument("--uscita", default=OUTPUT_DIR, help="cartella per le foto scartate")
    ap.add_argument("--soglia", type=float, default=THRESHOLD, help="soglia di sfocatura")
    ap.add_argument("--criterio", choices=["migliore", "peggiore"], default=CRITERIO)
    ap.add_argument("--primo-piano", type=float, default=PRIMO_PIANO,
                    help="valuta solo i volti grandi almeno questa frazione del piu' "
                         "grande (0.5 = meta'; 0 = tutti i volti)")
    ap.add_argument("--esegui", action="store_true",
                    help="disattiva il dry run e sposta/elimina davvero i file")
    ap.add_argument("--elimina", action="store_true",
                    help="elimina invece di spostare (chiede conferma)")
    args = ap.parse_args()

    dry_run = DRY_RUN and not args.esegui
    azione = "elimina" if args.elimina else AZIONE
    cartella = Path(args.cartella).expanduser()
    uscita = Path(args.uscita).expanduser() if args.uscita else cartella / "sfocate"

    if not cartella.is_dir():
        sys.exit(f"ERRORE: la cartella non esiste: {cartella}")

    foto = sorted(p for p in cartella.iterdir()
                  if p.is_file() and p.suffix.lower() in ESTENSIONI and not p.name.startswith("._"))
    if not foto:
        sys.exit(f"Nessuna immagine trovata in {cartella}")

    frontale, profilo = carica_rilevatori()
    print(f"Cartella: {cartella}")
    print(f"Soglia: {args.soglia:g}   Criterio: {args.criterio}   "
          f"Primo piano: volti >= {args.primo_piano:.0%} del piu' grande   "
          f"Modalita': {'DRY RUN (nessun file verra modificato)' if dry_run else azione.upper()}\n")

    sfocate, senza_volti, righe = [], [], []
    for i, p in enumerate(foto, 1):
        try:
            punteggi, n_tutti = analizza(p, frontale, profilo, args.primo_piano)
        except Exception as e:
            print(f"[{i:>4}/{len(foto)}] {p.name:<32} ERRORE: {e}")
            continue

        if not punteggi:
            senza_volti.append(p)
            righe.append([p.name, 0, "", "nessun volto"])
            print(f"[{i:>4}/{len(foto)}] {p.name:<32} nessun volto (abbastanza grande) -> ignorata")
            continue

        decisivo = max(punteggi) if args.criterio == "migliore" else min(punteggi)
        e_sfocata = decisivo < args.soglia
        elenco = ", ".join(f"{s:.0f}" for s in sorted(punteggi, reverse=True))
        sfondo = n_tutti - len(punteggi)
        nota = f" (+{sfondo} sullo sfondo/piccoli, ignorati)" if sfondo > 0 else ""
        print(f"[{i:>4}/{len(foto)}] {p.name:<32} volti in primo piano: {len(punteggi)}{nota}  "
              f"punteggi: [{elenco}]  -> {decisivo:7.1f}  {'SFOCATA' if e_sfocata else 'ok'}")
        righe.append([p.name, len(punteggi), f"{decisivo:.1f}".replace(".", ","),
                      "sfocata" if e_sfocata else "nitida"])
        if e_sfocata:
            sfocate.append(p)

    # Rapporto CSV per tarare la soglia (si apre con Numbers/Excel)
    rapporto = cartella / "rapporto_volti.csv"
    with open(rapporto, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["foto", "volti", "punteggio", "esito"])
        w.writerows(righe)

    print("\n" + "=" * 70)
    print(f"Foto analizzate: {len(foto)}   con volti sfocati: {len(sfocate)}   "
          f"senza volti (ignorate): {len(senza_volti)}")
    print(f"Rapporto: {rapporto}")

    if not sfocate:
        return
    if dry_run:
        verbo = "SPOSTATE in " + str(uscita) if azione == "sposta" else "ELIMINATE"
        print(f"\nDRY RUN - queste {len(sfocate)} foto verrebbero {verbo}:")
        for p in sfocate:
            print("   -", p.name)
        print("\nPer farlo davvero: aggiungi --esegui (o metti DRY_RUN = False).")
        return

    if azione == "elimina":
        conferma = input(f"\nEliminare DEFINITIVAMENTE {len(sfocate)} foto? Scrivi ELIMINA: ")
        if conferma.strip() != "ELIMINA":
            print("Annullato, nessuna foto eliminata.")
            return
        for p in sfocate:
            p.unlink()
        print(f"Eliminate {len(sfocate)} foto.")
    else:
        uscita.mkdir(parents=True, exist_ok=True)
        for p in sfocate:
            shutil.move(str(p), str(destinazione_libera(uscita / p.name)))
        print(f"\nSpostate {len(sfocate)} foto in: {uscita}")


if __name__ == "__main__":
    main()
