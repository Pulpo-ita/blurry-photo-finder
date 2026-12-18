# -*- coding: utf-8 -*-
"""
stili.py - Stili fotografici (preset) per app_riduci_sfocatura.py.

Ogni stile e' una combinazione di regolazioni, come i preset di Lightroom:
  base          "Colore", "Bianco e nero" oppure "Seppia"
  esposizione   -100..100   (+-1 stop, con alte luci "morbide")
  contrasto     -100..100   (curva a S)
  saturazione   -100..100
  temperatura   -100..100   (freddo / caldo)
  viraggio         0..100   (ombre verde-azzurre, luci arancio: look "cinema")
  dissolvenza      0..100   (neri sollevati, look pellicola / matte)
  vignettatura     0..100   (bordi piu' scuri)
  grana            0..100   (grana da pellicola)
  ombre            0..100   (schiarisce le zone scure, es. volti sotto il casco)
  chiarezza        0..100   (contrasto locale: fango, terra, muscoli, maglie)
  verdi         -100..100   (intensita' dei soli verdi: erba, bosco)
  istogramma       0..100   (correzione automatica dall'istogramma: punto del nero e del
                             bianco per canale, dominante di colore, luminosita' media)
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

BASI = ["Colore", "Bianco e nero", "Seppia"]
CAMPI = ["base", "esposizione", "contrasto", "saturazione", "temperatura",
         "viraggio", "dissolvenza", "vignettatura", "grana", "ombre", "chiarezza", "verdi",
         "istogramma"]

NEUTRO = dict(base="Colore", esposizione=0, contrasto=0, saturazione=0, temperatura=0,
              viraggio=0, dissolvenza=0, vignettatura=0, grana=0, ombre=0, chiarezza=0, verdi=0, istogramma=0)


def _s(**kw):
    d = dict(NEUTRO)
    d.update(kw)
    return d


STILI_PRONTI = {
    "Nessuno (foto originale)": _s(),
    "Correzione automatica (istogramma)": _s(istogramma=100),
    "Vivido": _s(contrasto=25, saturazione=35),
    "Caldo (luce dorata)": _s(temperatura=40, saturazione=10, contrasto=5),
    "Freddo (luce invernale)": _s(temperatura=-40, saturazione=-5),
    "Bianco e nero classico": _s(base="Bianco e nero", contrasto=15),
    "Bianco e nero drammatico": _s(base="Bianco e nero", contrasto=55, vignettatura=40, grana=15),
    "Seppia": _s(base="Seppia", contrasto=10, dissolvenza=15, vignettatura=20),
    "Vintage pellicola": _s(temperatura=20, saturazione=-25, contrasto=-10, dissolvenza=35,
                            vignettatura=25, grana=30),
    "Cinematografico": _s(viraggio=60, contrasto=20, saturazione=-10, vignettatura=20),
    "Pastello morbido": _s(esposizione=15, contrasto=-45, saturazione=-25, dissolvenza=25),
    "Matte moderno": _s(dissolvenza=40, contrasto=10, saturazione=-10),
    # --- sport ---
    "MTB - fango e terra": _s(temperatura=20, contrasto=30, chiarezza=60, saturazione=10,
                              ombre=20, vignettatura=25),
    "MTB - bosco e sentiero": _s(chiarezza=50, verdi=30, contrasto=20, ombre=30, temperatura=5,
                                 vignettatura=20),
    "MTB - azione grintosa": _s(chiarezza=70, contrasto=40, saturazione=-20, viraggio=25,
                                vignettatura=35, ombre=15),
    "Calcio - erba vivida": _s(verdi=50, saturazione=15, contrasto=20, chiarezza=30, ombre=10),
    "Calcio - notturna (riflettori)": _s(ombre=35, temperatura=-10, contrasto=25, chiarezza=35,
                                         saturazione=10, vignettatura=15),
    "Calcio - giornata grigia o pioggia": _s(esposizione=10, contrasto=30, chiarezza=40,
                                             saturazione=20, ombre=20, verdi=20),
}


def _lum(a):
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


def livelli_istogramma(img: Image.Image):
    """Legge l'istogramma della foto e calcola la correzione automatica.

    Per ogni canale (R, G, B) trova il punto del nero e del bianco (scartando lo 0,5%
    dei pixel piu' scuri e piu' chiari), cosi' la foto usa tutta la gamma tonale e
    la dominante di colore (es. luce gialla dei riflettori) si riduce. Poi sceglie una
    gamma che porta la luminosita' mediana a meta' scala (foto scure o slavate).
    Restituisce (nero[3], bianco[3], gamma).
    Lo stesso calcolo e' nell'app per iPhone (index.html, funzione livelli).
    """
    pic = img.convert("RGB")
    pic.thumbnail((400, 400), Image.BILINEAR)
    a = np.asarray(pic, dtype=np.uint8).reshape(-1, 3)
    n = len(a)

    def perc(h, q):
        return float(np.searchsorted(np.cumsum(h), q * n)) / 255.0

    hs = [np.bincount(a[:, c], minlength=256) for c in range(3)]
    Lv = np.clip((a[:, 0] * 0.299 + a[:, 1] * 0.587 + a[:, 2] * 0.114 + 0.5).astype(int), 0, 255)
    hL = np.bincount(Lv, minlength=256)
    nL, bL = perc(hL, 0.005), perc(hL, 0.995)
    nero, bianco = [], []
    for h in hs:
        # 70% per canale (toglie la dominante), 30% comune (non esagera coi colori)
        nc = 0.7 * perc(h, 0.005) + 0.3 * nL
        bc = 0.7 * perc(h, 0.995) + 0.3 * bL
        nc = min(nc, 0.25)                 # non "mangia" piu' di un quarto dei toni
        bc = max(bc, nc + 0.3)             # non stira all'infinito le foto piattissime
        nero.append(nc)
        bianco.append(bc)
    # mediana della luminosita' dopo lo stiramento -> gamma che la avvicina a 0,46
    # (solo in parte: un campo innevato o una notturna restano chiari o scuri)
    lut = [np.clip((np.arange(256) / 255.0 - nero[c]) / (bianco[c] - nero[c]), 0, 1) for c in range(3)]
    Ls = lut[0][a[:, 0]] * 0.299 + lut[1][a[:, 1]] * 0.587 + lut[2][a[:, 2]] * 0.114
    hm = np.bincount(np.clip((Ls * 255 + 0.5).astype(int), 0, 255), minlength=256)
    med = min(max(perc(hm, 0.5), 0.02), 0.98)
    gamma = float(np.clip((np.log(0.46) / np.log(med)) ** 0.6, 0.65, 1.2))
    return nero, bianco, gamma


def applica_stile(img: Image.Image, p: dict, intensita: float = 100,
                  rif: Image.Image = None) -> Image.Image:
    """Applica lo stile p all'immagine. intensita (0-100) lo mescola con l'originale.

    rif: foto intera da cui leggere l'istogramma quando img e' solo un ritaglio."""
    p = {k: p.get(k, NEUTRO[k]) for k in CAMPI}   # stili salvati con versioni precedenti
    if intensita <= 0 or all(p[k] == NEUTRO[k] for k in CAMPI):
        return img
    orig = np.asarray(img, dtype=np.float32) / 255.0
    a = orig.copy()
    H, W = a.shape[:2]

    hi = p["istogramma"] / 100.0
    if hi:
        nero, bianco, gamma = livelli_istogramma(rif if rif is not None else img)
        nero = np.array(nero, dtype=np.float32)
        bianco = np.array(bianco, dtype=np.float32)
        corr = np.clip((a - nero) / (bianco - nero), 0, 1) ** np.float32(gamma)
        a += hi * (corr - a)

    e = p["esposizione"] / 100.0
    if e:
        a *= 2.0 ** e
        alte = a > 0.8                               # alte luci che "sfumano", non bruciate
        a[alte] = 0.8 + 0.2 * np.tanh((a[alte] - 0.8) / 0.2)

    o = p["ombre"] / 100.0
    if o:
        L = np.clip(_lum(a), 1e-4, 1)
        nuovo = L + o * 0.22 * (1 - L) ** 3
        a *= (nuovo / L)[..., None]

    t = p["temperatura"] / 100.0
    if t:
        a[..., 0] *= 1 + 0.18 * t
        a[..., 1] *= 1 + 0.02 * t
        a[..., 2] *= 1 - 0.22 * t

    if p["base"] in ("Bianco e nero", "Seppia"):
        L = np.clip(_lum(a), 0, 1)
        if p["base"] == "Seppia":
            a = L[..., None] * np.array([1.07, 0.92, 0.72], dtype=np.float32) + \
                np.array([0.02, 0.01, 0.0], dtype=np.float32)
        else:
            a = np.repeat(L[..., None], 3, axis=2)
    s = p["saturazione"] / 100.0
    if s and p["base"] == "Colore":
        L = _lum(a)[..., None]
        a = L + (a - L) * (1 + s)

    vg = p["verdi"] / 100.0
    if vg and p["base"] == "Colore":
        verde = np.clip((a[..., 1] - np.maximum(a[..., 0], a[..., 2])) / 0.08, 0, 1)
        L = _lum(a)[..., None]
        a = L + (a - L) * (1 + vg * 0.9 * verde[..., None])

    np.clip(a, 0, 1, out=a)
    ch = p["chiarezza"] / 100.0
    if ch:
        L = np.clip(_lum(a), 1e-4, 1)
        sfocata = gaussian_filter(L, max(max(H, W) / 3000.0 * 20, 3))
        nuovo = L + ch * 0.7 * (L - sfocata) * (4 * L * (1 - L) + 0.2)
        a *= (np.clip(nuovo, 0, 1) / L)[..., None]
        np.clip(a, 0, 1, out=a)

    c = p["contrasto"] / 100.0
    if c > 0:
        a = a + c * (a * a * (3 - 2 * a) - a) * 1.6
    elif c < 0:
        a = a + (-c) * ((0.5 + (a - 0.5) * 0.55) - a)

    v = p["viraggio"] / 100.0
    if v:
        L = np.clip(_lum(a), 0, 1)[..., None]
        ombre = (1 - L) ** 2
        luci = L ** 2
        a += v * 0.2 * (ombre * np.array([-0.5, 0.15, 0.4], dtype=np.float32) +
                         luci * np.array([0.45, 0.12, -0.4], dtype=np.float32))

    f = p["dissolvenza"] / 100.0
    if f:
        a = f * 0.12 + a * (1 - f * 0.16)

    g = p["vignettatura"] / 100.0
    if g:
        yy = (np.arange(H, dtype=np.float32) - H / 2) / (H / 2)
        xx = (np.arange(W, dtype=np.float32) - W / 2) / (W / 2)
        r = np.sqrt(yy[:, None] ** 2 + xx[None, :] ** 2) / np.sqrt(2)
        m = np.clip((r - 0.35) / 0.65, 0, 1)
        a *= (1 - g * 0.5 * m * m * (3 - 2 * m))[..., None]

    n = p["grana"] / 100.0
    if n:
        rng = np.random.default_rng(1234)
        rumore = rng.standard_normal((H, W)).astype(np.float32)
        sigma = max(max(H, W) / 3000.0 * 0.7, 0.4)   # grana proporzionata alla foto
        rumore = gaussian_filter(rumore, sigma)
        rumore /= rumore.std() + 1e-6
        L = np.clip(_lum(a), 0, 1)
        a += (n * 0.045 * rumore * (4 * L * (1 - L) + 0.25))[..., None]

    np.clip(a, 0, 1, out=a)
    if intensita < 100:
        k = intensita / 100.0
        a = orig + (a - orig) * k
    return Image.fromarray((a * 255.0 + 0.5).astype(np.uint8))


# ---- stili salvati dall'utente ----

PREFISSO_MIO = "[Mio] "


def stili_utente(file: Path) -> dict:
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def tutti_gli_stili(file: Path) -> dict:
    d = dict(STILI_PRONTI)
    d.update({PREFISSO_MIO + k: v for k, v in stili_utente(file).items()})
    return d
