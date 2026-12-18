# Blurry Photo Finder (Trova Sfocate)

[English](README.md) · **Italiano**

Strumenti per **riconoscere, mettere da parte e migliorare le foto sfocate**,
pensati per chi scarica le foto dalla scheda SD della fotocamera sul Mac
(e per chi scatta con l'iPhone). Nati per la fotografia sportiva (mountain bike,
calcio), funzionano con qualsiasi foto JPEG.

**Gli originali non vengono mai cancellati né modificati**: le foto sfocate
vengono solo spostate in una cartella da rivedere, e ogni ritocco produce una
copia nuova alla stessa risoluzione, con gli stessi dati EXIF e lo stesso
profilo colore.

![Esempio prima e dopo](esempio_prima_dopo.jpg)

## Cosa contiene

| Strumento | Cosa fa | Come si avvia |
|---|---|---|
| **Trova sfocate** (`trova_sfocate.py`) | Dà a ogni foto un punteggio di nitidezza e sposta le sfocate in `Sfocate_da_rivedere`. Scrive un rapporto CSV. Opzionale: copie ritoccate (bianco, esposizione, contrasto, nitidezza) in `Migliorate`. | `Avvia_Trova_Sfocate.command` |
| **Volti sfocati** (`volti_sfocati.py`) | Misura la nitidezza solo sui volti in primo piano: scarta le foto con il soggetto fuori fuoco anche se lo sfondo è nitido. Di default fa solo una prova (dry run). | `Avvia_Volti_Sfocati.command` |
| **Riduci sfocatura** (`riduci_sfocatura.py`) | Rende meno sfocate le foto leggermente fuori fuoco (deconvoluzione Richardson-Lucy), copie in `Meno_sfocate`. | `Avvia_Riduci_Sfocatura.command` |
| **App grafica** (`app_riduci_sfocatura.py` + `stili.py`) | App nel browser, ma tutta in locale: riduzione della sfocatura su tante foto insieme (due metodi veloci o AI con NAFNet), 17 stili fotografici tipo Lightroom (anche per sport), anteprima prima/dopo, esportazione JPEG/TIFF e ZIP. | `Avvia_App_Sfocatura.command` |
| **App iPhone "Scatto nitido"** (`iphone/`) | Pagina web che gira tutta sul telefono: punteggio di nitidezza, controllo dei volti, riduzione della sfocatura e stili, salvataggio di una copia in piena qualità. | apri `iphone/index.html` nel browser |

Istruzioni dettagliate, in linguaggio semplice:
[LEGGIMI.md](LEGGIMI.md) (Trova sfocate) ·
[VOLTI_LEGGIMI.md](VOLTI_LEGGIMI.md) ·
[MENO_SFOCATE_LEGGIMI.md](MENO_SFOCATE_LEGGIMI.md) ·
[APP_LEGGIMI.md](APP_LEGGIMI.md) (app grafica e stili).

## Installazione

### Modo semplice (Mac)

1. Scarica il repository (pulsante verde **Code → Download ZIP**) ed estrailo.
2. Controlla di avere **Python 3.10 o più recente**: nel Terminale scrivi
   `python3 --version`. Se manca, installalo da <https://www.python.org/downloads/>.
3. **Clic destro** sul file `.command` dello strumento che vuoi usare →
   **Apri** → conferma **Apri** (serve solo la prima volta).

Al primo avvio ogni launcher crea da solo un ambiente Python separato
(`.venv`, oppure `.venv_app` per l'app grafica) e installa i componenti che
servono. Per l'app grafica sono circa 1 GB (PyTorch), 5-10 minuti; le volte
dopo parte in pochi secondi.

Se il Mac dice "permesso negato":

```bash
chmod +x Avvia_*.command
```

### Da Terminale

```bash
git clone https://github.com/Pulpo-ita/blurry-photo-finder.git
cd blurry-photo-finder
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Poi, per esempio:

```bash
python3 trova_sfocate.py ~/Pictures/Gara --prova       # solo elenco, non sposta niente
python3 trova_sfocate.py ~/Pictures/Gara --soglia 80   # sposta le sfocate
python3 trova_sfocate.py ~/Pictures/Gara --ripristina  # rimette a posto
python3 volti_sfocati.py ~/Pictures/Gara --soglia 60   # controllo sui volti (dry run)
python3 riduci_sfocatura.py ~/Pictures/Gara --forza media
python3 app_riduci_sfocatura.py                        # app grafica nel browser
```

Se ti servono solo gli strumenti da riga di comando, bastano
`pip install pillow numpy scipy "opencv-python-headless>=4.8,<5"`.

### App iPhone

La cartella `iphone/` è una pagina web statica: si può pubblicare su qualsiasi
hosting statico (per esempio GitHub Pages) e aprire da Safari. Le foto restano
sul telefono; servono Internet solo per caricare i font e la libreria dei volti
(face-api, da jsDelivr).

## Come funziona il punteggio di nitidezza

1. La foto viene ridotta a una dimensione standard (1600 px), così il risultato
   non dipende dai megapixel della fotocamera.
2. Viene divisa in una griglia di 8×8 zone e in ogni zona si misura la
   **varianza del Laplaciano** (quanti contorni netti ci sono).
3. Il punteggio è la media delle **4 zone più nitide**: un ritratto con il
   soggetto a fuoco e lo sfondo volutamente sfocato non viene scartato.

Soglia predefinita: **100** (60 per i volti). Va calibrata sulla propria
fotocamera: il rapporto CSV aiuta a scegliere il valore giusto.

## Stack

- **Python 3.10+**
- **Pillow** e **NumPy**: lettura/scrittura JPEG e TIFF con EXIF e profilo ICC,
  calcolo del punteggio, ritocco automatico
- **SciPy**: deconvoluzione Richardson-Lucy, filtri per gli stili
- **OpenCV 4.x**: rilevamento volti (Haar Cascade), maschera di contrasto multi-scala
- **Gradio**: interfaccia grafica nel browser (in locale)
- **PyTorch** + **NAFNet** (Chen et al., ECCV 2022, pesi `NAFNet-REDS-width64`):
  riduzione della sfocatura con l'AI, su chip Apple (MPS) o processore
- **App iPhone**: HTML/CSS/JavaScript senza build, Canvas API,
  [face-api](https://github.com/vladmandic/face-api) (Tiny Face Detector),
  [jpeg-js](https://github.com/jpeg-js/jpeg-js) per JPEG in piena qualità
- Launcher **`.command`** (script shell per macOS) che preparano da soli
  l'ambiente virtuale

## Limiti

- Legge solo JPEG (niente RAW).
- Foto con pochi dettagli (cielo, nebbia, notturni) possono avere punteggi
  bassi anche se sono a fuoco.
- La riduzione della sfocatura funziona bene sulla sfocatura lieve; il mosso
  forte non si recupera davvero.
- L'app iPhone non può cancellare foto dal Rullino: indica quali sono sfocate,
  poi le cancelli tu dall'app Foto.
