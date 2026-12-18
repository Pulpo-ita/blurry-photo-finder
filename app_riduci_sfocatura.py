#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app_riduci_sfocatura.py - App con interfaccia grafica (Gradio) per ridurre la
sfocatura di tante foto insieme.

  * Origine: una cartella del Mac (scelta con la finestra del Finder) oppure
    file caricati dal browser.
  * Metodi:
      - Veloce: deconvoluzione Richardson-Lucy (lo stesso motore di
        riduci_sfocatura.py);
      - Veloce: maschera di contrasto avanzata (OpenCV, multi-scala, anti-aloni);
      - AI: NAFNet (rete neurale per il deblurring, gira sul chip Apple con
        MPS oppure sul processore).
  * Stili fotografici (preset tipo Lightroom: bianco e nero, vintage,
    cinematografico...), regolabili e salvabili (vedi stili.py).
  * Anteprima prima/dopo su una foto campione (ritaglio al 100%).
  * Salvataggio in una cartella di output e, se vuoi, anche in un file ZIP.

Gli originali non vengono MAI modificati. Le copie hanno la stessa risoluzione,
gli stessi dati EXIF e lo stesso profilo colore; si salvano in JPEG qualita' 98
(4:4:4) oppure in TIFF senza perdita.

Avvio:  python3 app_riduci_sfocatura.py      (poi si apre il browser)
Serve:  pip install gradio pillow numpy scipy "opencv-python-headless>=4.8,<5" torch
"""

import json
import os
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

import cv2
import gradio as gr
import numpy as np
from PIL import Image, ImageOps

CARTELLA_APP = Path(__file__).resolve().parent
sys.path.insert(0, str(CARTELLA_APP))
from riduci_sfocatura import migliora_nitidezza as richardson_lucy_foto  # noqa: E402
import stili  # noqa: E402

ESTENSIONI = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
NOME_USCITA = "Elaborate"

METODO_RL = "Veloce: deconvoluzione (Richardson-Lucy)"
METODO_USM = "Veloce: maschera di contrasto avanzata (OpenCV)"
METODO_AI = "AI: NAFNet (piu' lento, migliore sul mosso)"
METODO_NESSUNO = "Nessuna riduzione (solo stile)"
METODI = [METODO_RL, METODO_USM, METODO_AI, METODO_NESSUNO]

# --------------------------------------------------------------------------
# Lettura e salvataggio senza perdere qualita' ne' dati EXIF
# --------------------------------------------------------------------------

def apri_foto(percorso: Path):
    """Restituisce (immagine RGB raddrizzata, metadati da ricopiare)."""
    with Image.open(percorso) as orig:
        exif = orig.getexif()
        meta = {"icc_profile": orig.info.get("icc_profile"), "dpi": orig.info.get("dpi")}
        img = ImageOps.exif_transpose(orig).convert("RGB")
    if 0x0112 in exif:
        exif[0x0112] = 1  # la foto e' gia' stata raddrizzata
    meta["exif"] = exif.tobytes() if exif else None
    return img, meta


def salva_foto(img: Image.Image, meta: dict, cartella: Path, nome: str, formato: str) -> Path:
    ext = ".tif" if formato == "TIFF" else ".jpg"
    dest = cartella / (Path(nome).stem + ext)
    n = 2
    while dest.exists():                       # mai sovrascrivere niente
        dest = cartella / f"{Path(nome).stem}_{n}{ext}"
        n += 1
    extra = {k: v for k, v in meta.items() if v}
    if formato == "TIFF":
        img.save(dest, "TIFF", compression="tiff_adobe_deflate", **extra)
    else:
        img.save(dest, "JPEG", quality=98, subsampling=0, optimize=True, **extra)
    return dest


# --------------------------------------------------------------------------
# Metodo veloce 2: maschera di contrasto avanzata (OpenCV)
# --------------------------------------------------------------------------

USM_FORZA = {  # (quantita' per scala fine, media, ampia)
    "lieve": (0.6, 0.35, 0.15),
    "media": (1.0, 0.6, 0.25),
    "forte": (1.6, 0.9, 0.35),
}


def maschera_contrasto(img: Image.Image, forza: str) -> Image.Image:
    """Unsharp mask multi-scala sulla sola luminosita' (spazio Lab), con:
    - soglia: non amplifica la grana nelle zone piatte;
    - limitatore di aloni: il risultato non puo' superare di molto il
      minimo/massimo dei pixel vicini."""
    rgb = np.asarray(img, dtype=np.float32) / 255.0
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2Lab)
    L = lab[..., 0] / 100.0
    scala = max(img.size) / 3000.0            # sigma adattati alla risoluzione
    q = USM_FORZA[forza]

    dettaglio = np.zeros_like(L)
    for quantita, sigma in zip(q, (0.8, 2.0, 5.0)):
        s = max(sigma * scala, 0.5)
        dettaglio += quantita * (L - cv2.GaussianBlur(L, (0, 0), s))

    # soglia morbida sul contrasto locale (protegge cielo e pelle)
    contrasto = np.abs(L - cv2.GaussianBlur(L, (0, 0), max(1.5 * scala, 0.6)))
    peso = np.clip((contrasto - 0.004) / 0.02, 0.0, 1.0)
    nuovo = L + dettaglio * peso

    # limitatore di aloni
    r = max(int(round(2 * scala)), 1)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    massimo = cv2.dilate(L, k)
    minimo = cv2.erode(L, k)
    margine = 0.03
    nuovo = np.clip(nuovo, minimo - margine, massimo + margine)

    lab[..., 0] = np.clip(nuovo, 0.0, 1.0) * 100.0
    out = cv2.cvtColor(lab, cv2.COLOR_Lab2RGB)
    return Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8))


# --------------------------------------------------------------------------
# Metodo AI: NAFNet (architettura ufficiale, riscritta senza basicsr)
# Chen et al., "Simple Baselines for Image Restoration", ECCV 2022.
# Pesi ufficiali "NAFNet-REDS-width64" pubblicati dagli autori.
# --------------------------------------------------------------------------

MODELLO_FILE = CARTELLA_APP / "modelli" / "NAFNet-REDS-width64.pth"
MODELLO_URL = ("https://huggingface.co/spaces/chuxiaojie/NAFNet/resolve/main/"
               "NAFNet-REDS-width64.pth")
TILE = 512        # la foto viene elaborata a pezzi di 512x512 pixel
SOVRAPPOSIZIONE = 48

_rete = None
_dispositivo = None


def _costruisci_nafnet():
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    class LayerNorm2d(nn.Module):
        def __init__(self, c, eps=1e-6):
            super().__init__()
            self.weight = nn.Parameter(torch.ones(c))
            self.bias = nn.Parameter(torch.zeros(c))
            self.eps = eps

        def forward(self, x):
            mu = x.mean(1, keepdim=True)
            var = (x - mu).pow(2).mean(1, keepdim=True)
            y = (x - mu) / (var + self.eps).sqrt()
            return self.weight.view(1, -1, 1, 1) * y + self.bias.view(1, -1, 1, 1)

    class SimpleGate(nn.Module):
        def forward(self, x):
            a, b = x.chunk(2, dim=1)
            return a * b

    class NAFBlock(nn.Module):
        def __init__(self, c):
            super().__init__()
            dw = c * 2
            self.conv1 = nn.Conv2d(c, dw, 1)
            self.conv2 = nn.Conv2d(dw, dw, 3, padding=1, groups=dw)
            self.conv3 = nn.Conv2d(dw // 2, c, 1)
            self.sca = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Conv2d(dw // 2, dw // 2, 1))
            self.sg = SimpleGate()
            self.conv4 = nn.Conv2d(c, c * 2, 1)
            self.conv5 = nn.Conv2d(c, c, 1)
            self.norm1 = LayerNorm2d(c)
            self.norm2 = LayerNorm2d(c)
            self.beta = nn.Parameter(torch.zeros((1, c, 1, 1)))
            self.gamma = nn.Parameter(torch.zeros((1, c, 1, 1)))

        def forward(self, inp):
            x = self.conv2(self.conv1(self.norm1(inp)))
            x = self.sg(x)
            x = self.conv3(x * self.sca(x))
            y = inp + x * self.beta
            x = self.conv5(self.sg(self.conv4(self.norm2(y))))
            return y + x * self.gamma

    class NAFNet(nn.Module):
        def __init__(self, width=64, middle=1, enc=(1, 1, 1, 28), dec=(1, 1, 1, 1)):
            super().__init__()
            self.intro = nn.Conv2d(3, width, 3, padding=1)
            self.ending = nn.Conv2d(width, 3, 3, padding=1)
            self.encoders, self.decoders = nn.ModuleList(), nn.ModuleList()
            self.ups, self.downs = nn.ModuleList(), nn.ModuleList()
            c = width
            for n in enc:
                self.encoders.append(nn.Sequential(*[NAFBlock(c) for _ in range(n)]))
                self.downs.append(nn.Conv2d(c, 2 * c, 2, 2))
                c *= 2
            self.middle_blks = nn.Sequential(*[NAFBlock(c) for _ in range(middle)])
            for n in dec:
                self.ups.append(nn.Sequential(nn.Conv2d(c, c * 2, 1, bias=False), nn.PixelShuffle(2)))
                c //= 2
                self.decoders.append(nn.Sequential(*[NAFBlock(c) for _ in range(n)]))
            self.padder = 2 ** len(enc)

        def forward(self, inp):
            _, _, H, W = inp.shape
            ph = (self.padder - H % self.padder) % self.padder
            pw = (self.padder - W % self.padder) % self.padder
            inp = F.pad(inp, (0, pw, 0, ph))
            x = self.intro(inp)
            skip = []
            for e, d in zip(self.encoders, self.downs):
                x = e(x)
                skip.append(x)
                x = d(x)
            x = self.middle_blks(x)
            for dec, up, s in zip(self.decoders, self.ups, skip[::-1]):
                x = dec(up(x) + s)
            x = self.ending(x) + inp
            return x[:, :, :H, :W]

    return NAFNet()


def scarica_modello(progress=None):
    if MODELLO_FILE.exists() and MODELLO_FILE.stat().st_size > 200_000_000:
        return
    MODELLO_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = MODELLO_FILE.with_suffix(".parziale")
    print(f"Scarico il modello AI (circa 270 MB) da:\n  {MODELLO_URL}")
    try:  # certificati aggiornati: evita l'errore SSL tipico di Python su Mac
        import certifi
        contesto = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        contesto = None
    with urllib.request.urlopen(MODELLO_URL, timeout=60, context=contesto) as r, open(tmp, "wb") as f:
        totale = int(r.headers.get("Content-Length") or 0)
        letti = 0
        while True:
            blocco = r.read(1 << 20)
            if not blocco:
                break
            f.write(blocco)
            letti += len(blocco)
            if progress is not None and totale:
                progress(letti / totale, desc=f"Scarico il modello AI: {letti >> 20} / {totale >> 20} MB")
    tmp.replace(MODELLO_FILE)


def carica_rete(progress=None):
    global _rete, _dispositivo
    if _rete is not None:
        return _rete, _dispositivo
    import torch
    scarica_modello(progress)
    rete = _costruisci_nafnet()
    stato = torch.load(MODELLO_FILE, map_location="cpu", weights_only=True)
    if isinstance(stato, dict) and "params" in stato:
        stato = stato["params"]
    rete.load_state_dict(stato, strict=True)
    rete.eval()
    if torch.backends.mps.is_available():
        _dispositivo = torch.device("mps")
    else:
        _dispositivo = torch.device("cpu")
        torch.set_num_threads(max(os.cpu_count() or 1, 1))
    _rete = rete.to(_dispositivo)
    return _rete, _dispositivo


def nafnet_foto(img: Image.Image, avanzamento=None) -> Image.Image:
    """Applica NAFNet a pezzi sovrapposti (cosi' anche foto da 24+ MP entrano
    in memoria) e fonde i pezzi con pesi graduali, senza giunture visibili."""
    import torch
    rete, disp = carica_rete()
    a = np.asarray(img, dtype=np.float32) / 255.0
    H, W, _ = a.shape
    x = torch.from_numpy(a).permute(2, 0, 1).unsqueeze(0)
    out = torch.zeros_like(x)
    pesi = torch.zeros((1, 1, H, W))

    passo = TILE - SOVRAPPOSIZIONE
    ys = list(range(0, max(H - TILE, 0) + 1, passo))
    xs = list(range(0, max(W - TILE, 0) + 1, passo))
    if ys[-1] + TILE < H:
        ys.append(H - TILE)
    if xs[-1] + TILE < W:
        xs.append(W - TILE)
    ys = [max(v, 0) for v in ys]
    xs = [max(v, 0) for v in xs]

    def rampa(n):
        r = torch.ones(n)
        s = min(SOVRAPPOSIZIONE, n // 2)
        if s > 0:
            g = torch.linspace(0.02, 1.0, s)
            r[:s] = g
            r[-s:] = g.flip(0)
        return r

    totale, fatti = len(ys) * len(xs), 0
    with torch.no_grad():
        for y0 in ys:
            for x0 in xs:
                pezzo = x[:, :, y0:y0 + TILE, x0:x0 + TILE]
                h, w = pezzo.shape[2:]
                ris = rete(pezzo.to(disp)).float().cpu().clamp_(0, 1)
                m = (rampa(h)[:, None] * rampa(w)[None, :])[None, None]
                out[:, :, y0:y0 + h, x0:x0 + w] += ris * m
                pesi[:, :, y0:y0 + h, x0:x0 + w] += m
                fatti += 1
                if avanzamento:
                    avanzamento(fatti / totale)
    out = (out / pesi.clamp_min(1e-6))[0].permute(1, 2, 0).numpy()
    return Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8))


# --------------------------------------------------------------------------
# Elaborazione comune
# --------------------------------------------------------------------------

def elabora_immagine(img: Image.Image, metodo: str, forza: str, intensita: float,
                     stile=None, intensita_stile=100, avanzamento=None, rif=None) -> Image.Image:
    ris = riduci(img, metodo, forza, intensita, avanzamento)
    if stile:
        ris = stili.applica_stile(ris, stile, intensita_stile, rif)
    return ris


def riduci(img, metodo, forza, intensita, avanzamento=None):
    if metodo == METODO_NESSUNO:
        return img
    if metodo == METODO_RL:
        ris = richardson_lucy_foto(img, forza)
    elif metodo == METODO_USM:
        ris = maschera_contrasto(img, forza)
    else:
        ris = nafnet_foto(img, avanzamento)
    if intensita < 100:
        ris = Image.blend(img, ris, intensita / 100.0)
    return ris


def elenco_foto(origine, cartella, file_caricati):
    if origine == "Cartella del Mac":
        if not cartella:
            raise gr.Error("Scegli prima una cartella.")
        c = Path(cartella.strip().strip("'\"")).expanduser()
        if not c.is_dir():
            raise gr.Error(f"Non trovo la cartella: {c}")
        foto = sorted(p for p in c.iterdir()
                      if p.is_file() and p.suffix.lower() in ESTENSIONI and not p.name.startswith("._"))
        if not foto:
            raise gr.Error("In questa cartella non ci sono foto JPEG, PNG o TIFF.")
        return foto, c
    percorsi = [Path(f if isinstance(f, str) else f.name) for f in (file_caricati or [])]
    foto = [p for p in percorsi if p.suffix.lower() in ESTENSIONI and not p.name.startswith("._")]
    if not foto:
        raise gr.Error("Carica almeno una foto (JPEG, PNG o TIFF).")
    return sorted(foto, key=lambda p: p.name.lower()), None


def scegli_cartella_finder():
    """Apre la finestra del Finder per scegliere una cartella (solo su Mac)."""
    if sys.platform != "darwin":
        raise gr.Error("La finestra di scelta funziona solo su Mac: scrivi il percorso a mano.")
    r = subprocess.run(
        ["osascript", "-e",
         'POSIX path of (choose folder with prompt "Scegli la cartella delle foto")'],
        capture_output=True, text=True)
    if r.returncode != 0:
        return gr.update()
    return r.stdout.strip()


def aggiorna_campioni(origine, cartella, file_caricati):
    try:
        foto, _ = elenco_foto(origine, cartella, file_caricati)
    except gr.Error:
        return gr.update(choices=[], value=None), "Nessuna foto selezionata."
    nomi = [p.name for p in foto]
    return gr.update(choices=nomi, value=nomi[0]), f"{len(foto)} foto pronte."


def ritaglio_significativo(img: Image.Image, lato=1000):
    """Ritaglio a risoluzione piena della zona con piu' dettagli (di solito il
    soggetto): e' li' che si giudica la nitidezza, ingrandendo al 100%."""
    W, H = img.size
    if W <= lato and H <= lato:
        return img
    g = np.asarray(img.convert("L").resize((max(W // 8, 1), max(H // 8, 1))), dtype=np.float32)
    lap = np.abs(cv2.Laplacian(g, cv2.CV_32F))
    k = max(lato // 8, 1)
    mappa = cv2.blur(lap, (k, k))
    yy, xx = np.unravel_index(np.argmax(mappa), mappa.shape)
    cx = min(max(xx * 8, lato // 2), W - lato // 2)
    cy = min(max(yy * 8, lato // 2), H - lato // 2)
    l2 = lato // 2
    return img.crop((max(cx - l2, 0), max(cy - l2, 0), min(cx + l2, W), min(cy + l2, H)))


VISTA_RITAGLIO = "Ritaglio al 100% (nitidezza)"
VISTA_INTERA = "Foto intera (stile)"


def anteprima(origine, cartella, file_caricati, campione, metodo, forza, intensita,
              vista, intensita_stile, *valori_stile, progress=gr.Progress()):
    foto, _ = elenco_foto(origine, cartella, file_caricati)
    scelta = next((p for p in foto if p.name == campione), foto[0])
    if metodo == METODO_AI:
        progress(0, desc="Preparo il modello AI (la prima volta lo scarica)...")
        carica_rete(progress)
    img, _ = apri_foto(scelta)
    if vista == VISTA_INTERA:
        pezzo = img.copy()
        pezzo.thumbnail((1600, 1600), Image.LANCZOS)
    else:
        pezzo = ritaglio_significativo(img)
    t = time.time()
    progress(0, desc="Elaboro l'anteprima...")
    ris = elabora_immagine(pezzo, metodo, forza, intensita, stile_da_valori(valori_stile),
                           intensita_stile, lambda f: progress(f, desc="Elaboro l'anteprima..."),
                           rif=img)
    secondi = time.time() - t
    megapixel = img.size[0] * img.size[1] / 1e6
    stima = secondi * megapixel / (pezzo.size[0] * pezzo.size[1] / 1e6)
    if vista == VISTA_INTERA:
        dove = (f"foto intera ridotta a {pezzo.size[0]}x{pezzo.size[1]} px: serve a giudicare "
                f"lo stile. La nitidezza si giudica meglio con il ritaglio al 100%.")
    else:
        dove = (f"ritaglio di {pezzo.size[0]}x{pezzo.size[1]} px al 100% (la zona con piu' "
                f"dettagli). Per vedere stile e vignettatura usa 'Foto intera'.")
    nota = (f"**{scelta.name}**: {dove} Trascina il cursore per confrontare.\n\n"
            f"Tempo stimato per foto intera ({megapixel:.0f} MP): circa **{stima:.0f} secondi**.")
    return (pezzo, ris), nota


def elabora_tutte(origine, cartella, file_caricati, metodo, forza, intensita, formato,
                  cartella_uscita, crea_zip, intensita_stile, *valori_stile,
                  progress=gr.Progress()):
    stile = stile_da_valori(valori_stile)
    foto, base = elenco_foto(origine, cartella, file_caricati)

    if cartella_uscita and cartella_uscita.strip():
        dest = Path(cartella_uscita.strip().strip("'\"")).expanduser()
    elif base is not None:
        dest = base / NOME_USCITA
    else:
        dest = Path.home() / "Pictures" / f"{NOME_USCITA}_{datetime.now():%Y-%m-%d_%H%M}"
    if base is not None and dest.resolve() == base.resolve():
        raise gr.Error("La cartella di output deve essere diversa da quella degli originali.")
    dest.mkdir(parents=True, exist_ok=True)

    if metodo == METODO_AI:
        progress(0, desc="Preparo il modello AI (la prima volta lo scarica)...")
        carica_rete(progress)

    righe, salvati, t0 = [], [], time.time()
    for i, p in enumerate(foto):
        def avanz(f, i=i, p=p):
            progress((i + f) / len(foto), desc=f"[{i + 1}/{len(foto)}] {p.name}")
        avanz(0)
        try:
            img, meta = apri_foto(p)
            ris = elabora_immagine(img, metodo, forza, intensita, stile, intensita_stile, avanz)
            salvati.append(salva_foto(ris, meta, dest, p.name, formato))
            righe.append(f"OK   {p.name}")
        except Exception as e:  # una foto difettosa non blocca le altre
            righe.append(f"ERRORE {p.name}: {e}")
        trascorsi = time.time() - t0
        mancano = trascorsi / (i + 1) * (len(foto) - i - 1)
        yield ("\n".join(righe[-200:]) +
               f"\n\n{i + 1}/{len(foto)} fatte - mancano circa {mancano / 60:.1f} minuti", None)

    zip_path = None
    if crea_zip and salvati:
        progress(1.0, desc="Creo il file ZIP...")
        zip_path = dest.parent / f"{dest.name}.zip"
        n = 2
        while zip_path.exists():
            zip_path = dest.parent / f"{dest.name}_{n}.zip"
            n += 1
        # le foto sono gia' compresse: ZIP "senza compressione" = veloce e identico
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as z:
            for s in salvati:
                z.write(s, s.name)

    if sys.platform == "darwin":
        subprocess.run(["open", str(dest)])
    minuti = (time.time() - t0) / 60
    riepilogo = (f"\n\nFATTO: {len(salvati)} copie salvate in {dest} ({minuti:.1f} minuti)."
                 + (f"\nZIP: {zip_path}" if zip_path else "")
                 + "\nGli originali non sono stati toccati.")
    yield "\n".join(righe[-200:]) + riepilogo, (str(zip_path) if zip_path else None)


# --------------------------------------------------------------------------
# Stili (preset fotografici): pronti + salvati dall'utente in stili_utente.json
# --------------------------------------------------------------------------

FILE_STILI = CARTELLA_APP / "stili_utente.json"


def stile_da_valori(valori):
    return dict(zip(stili.CAMPI, valori))


def applica_preset_stile(nome):
    p = stili.tutti_gli_stili(FILE_STILI).get(nome)
    if not p:
        return [gr.update()] * len(stili.CAMPI)
    return [p.get(k, stili.NEUTRO[k]) for k in stili.CAMPI]


def salva_stile(nome, *valori):
    nome = (nome or "").strip()
    if nome.startswith(stili.PREFISSO_MIO):
        nome = nome[len(stili.PREFISSO_MIO):]
    if not nome:
        raise gr.Error("Scrivi un nome per il tuo stile.")
    mie = stili.stili_utente(FILE_STILI)
    mie[nome] = stile_da_valori(valori)
    FILE_STILI.write_text(json.dumps(mie, ensure_ascii=False, indent=2), encoding="utf-8")
    gr.Info(f"Stile '{nome}' salvato.")
    return gr.update(choices=list(stili.tutti_gli_stili(FILE_STILI)),
                     value=stili.PREFISSO_MIO + nome), ""


def elimina_stile(nome):
    if not nome or not nome.startswith(stili.PREFISSO_MIO):
        raise gr.Error("Puoi eliminare solo i tuoi stili (quelli che iniziano con [Mio]).")
    mie = stili.stili_utente(FILE_STILI)
    mie.pop(nome[len(stili.PREFISSO_MIO):], None)
    FILE_STILI.write_text(json.dumps(mie, ensure_ascii=False, indent=2), encoding="utf-8")
    gr.Info("Stile eliminato.")
    return gr.update(choices=list(stili.tutti_gli_stili(FILE_STILI)),
                     value="Nessuno (foto originale)")


# --------------------------------------------------------------------------
# Interfaccia
# --------------------------------------------------------------------------

SPIEGAZIONE = """
# Riduci la sfocatura - tante foto insieme
Gli **originali non vengono mai modificati**: le copie vanno in una cartella a parte,
stessa risoluzione, stessi dati EXIF, JPEG qualita' 98 oppure TIFF senza perdita.

**Quale metodo?**
- **Deconvoluzione** - foto *appena morbide* (fuoco di poco mancato). Circa 10-20 s per foto.
- **Maschera di contrasto avanzata** - la piu' rapida (1-3 s per foto): aumenta la nitidezza percepita senza aloni.
- **AI NAFNet** - addestrata sul *mosso* (mano che trema, soggetto in movimento). Molto piu' lenta
  (vedi stima nell'anteprima); la prima volta scarica il modello (270 MB).

Nessun metodo ricrea dettagli che la fotocamera non ha registrato: le foto molto sfocate restano sfocate.

**Stile:** dopo la riduzione della sfocatura puoi dare a tutte le foto uno stile (bianco e nero, vintage,
caldo, cinematografico...) e salvare i tuoi. Per applicare solo lo stile scegli "Nessuna riduzione".
"""


def costruisci_app():
    with gr.Blocks(title="Riduci la sfocatura") as app:
        gr.Markdown(SPIEGAZIONE)
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### 1. Quali foto")
                origine = gr.Radio(["Cartella del Mac", "Carica file"], value="Cartella del Mac",
                                   label="Origine")
                with gr.Group(visible=True) as gruppo_cartella:
                    btn_scegli = gr.Button("Scegli cartella...", variant="secondary")
                    cartella = gr.Textbox(label="Cartella delle foto",
                                          placeholder="/Users/.../Foto da SD")
                with gr.Group(visible=False) as gruppo_file:
                    file_caricati = gr.File(label="Trascina qui le foto (anche tante)",
                                            file_count="multiple", file_types=["image"],
                                            type="filepath")
                stato_foto = gr.Markdown("Nessuna foto selezionata.")

                gr.Markdown("### 2. Riduzione della sfocatura")
                metodo = gr.Radio(METODI, value=METODO_RL, label="Metodo")
                forza = gr.Radio(["lieve", "media", "forte"], value="media",
                                 label="Forza (solo metodi veloci)")
                intensita = gr.Slider(10, 100, value=100, step=5,
                                      label="Intensita' (%) - abbassala se vedi aloni o grana")

                gr.Markdown("### 3. Stile della foto (preset)")
                nomi_stili = list(stili.tutti_gli_stili(FILE_STILI))
                preset_stile = gr.Dropdown(nomi_stili, value=nomi_stili[0], label="Preset di stile")
                intensita_stile = gr.Slider(0, 100, value=100, step=5,
                                            label="Intensita' dello stile (%)")
                with gr.Accordion("Regola lo stile a mano / crea il tuo", open=False):
                    c_base = gr.Radio(stili.BASI, value="Colore", label="Base")
                    c_esp = gr.Slider(-100, 100, value=0, step=5, label="Esposizione")
                    c_con = gr.Slider(-100, 100, value=0, step=5, label="Contrasto")
                    c_sat = gr.Slider(-100, 100, value=0, step=5, label="Saturazione")
                    c_tem = gr.Slider(-100, 100, value=0, step=5, label="Temperatura (freddo / caldo)")
                    c_vir = gr.Slider(0, 100, value=0, step=5,
                                      label="Viraggio cinema (ombre azzurre, luci arancio)")
                    c_dis = gr.Slider(0, 100, value=0, step=5, label="Dissolvenza (neri sbiaditi)")
                    c_vig = gr.Slider(0, 100, value=0, step=5, label="Vignettatura")
                    c_gra = gr.Slider(0, 100, value=0, step=5, label="Grana pellicola")
                    c_omb = gr.Slider(0, 100, value=0, step=5,
                                      label="Ombre (schiarisce le zone scure)")
                    c_chi = gr.Slider(0, 100, value=0, step=5,
                                      label="Chiarezza (dettaglio di fango, terra, maglie)")
                    c_ver = gr.Slider(-100, 100, value=0, step=5, label="Verdi (erba, bosco)")
                    c_ist = gr.Slider(0, 100, value=0, step=5,
                                      label="Correzione da istogramma (neri, bianchi, dominante)")
                    with gr.Row():
                        nome_stile = gr.Textbox(placeholder="Nome del mio stile", show_label=False,
                                                scale=3)
                        btn_salva_stile = gr.Button("Salva stile", scale=1, size="sm")
                        btn_elimina_stile = gr.Button("Elimina", scale=1, size="sm")
                campi_stile = [c_base, c_esp, c_con, c_sat, c_tem, c_vir, c_dis, c_vig, c_gra,
                               c_omb, c_chi, c_ver, c_ist]

                gr.Markdown("### 4. Anteprima")
                campione = gr.Dropdown([], label="Foto campione", allow_custom_value=True)
                vista = gr.Radio([VISTA_RITAGLIO, VISTA_INTERA], value=VISTA_RITAGLIO,
                                 label="Cosa mostrare")
                btn_anteprima = gr.Button("Mostra anteprima prima/dopo")

            with gr.Column(scale=2):
                confronto = gr.ImageSlider(label="Prima | Dopo", type="pil", format="png",
                                           interactive=False)
                nota = gr.Markdown()

                gr.Markdown("### 5. Salva tutte")
                with gr.Row():
                    formato = gr.Radio(["JPEG", "TIFF"], value="JPEG",
                                       label="Formato (JPEG qualita' 98 / TIFF senza perdita)")
                    crea_zip = gr.Checkbox(value=False, label="Crea anche un file ZIP")
                with gr.Row():
                    cartella_uscita = gr.Textbox(
                        label="Cartella di output (vuoto = sottocartella 'Elaborate')", scale=4)
                    btn_uscita = gr.Button("Scegli...", scale=1)
                with gr.Row():
                    btn_via = gr.Button("Elabora tutte le foto", variant="primary")
                    btn_stop = gr.Button("Ferma", variant="stop")
                registro = gr.Textbox(label="Avanzamento", lines=12, max_lines=20)
                file_zip = gr.File(label="File ZIP da scaricare")

        def cambia_origine(o):
            return gr.update(visible=o == "Cartella del Mac"), gr.update(visible=o == "Carica file")

        preset_stile.change(applica_preset_stile, preset_stile, campi_stile)
        btn_salva_stile.click(salva_stile, [nome_stile] + campi_stile, [preset_stile, nome_stile])
        btn_elimina_stile.click(elimina_stile, preset_stile, preset_stile)
        origine.change(cambia_origine, origine, [gruppo_cartella, gruppo_file])
        ingressi = [origine, cartella, file_caricati]
        btn_scegli.click(scegli_cartella_finder, None, cartella)
        btn_uscita.click(scegli_cartella_finder, None, cartella_uscita)
        for comp in (cartella, file_caricati, origine):
            comp.change(aggiorna_campioni, ingressi, [campione, stato_foto])

        btn_anteprima.click(anteprima, ingressi + [campione, metodo, forza, intensita, vista,
                                                   intensita_stile] + campi_stile,
                            [confronto, nota])
        lavoro = btn_via.click(elabora_tutte,
                               ingressi + [metodo, forza, intensita, formato, cartella_uscita, crea_zip,
                                           intensita_stile] + campi_stile,
                               [registro, file_zip])
        btn_stop.click(None, None, None, cancels=[lavoro])
    return app


if __name__ == "__main__":
    app = costruisci_app()
    app.queue().launch(server_name="127.0.0.1", inbrowser=True, show_error=True,
                       allowed_paths=[str(Path.home()), tempfile.gettempdir()])
