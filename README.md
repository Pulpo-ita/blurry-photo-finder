# Blurry Photo Finder

**English** · [Italiano](README.it.md)

Tools to **detect, set aside and improve blurry photos**, built for people who
copy photos from their camera's SD card to a Mac (and for iPhone shooters).
Designed with sports photography in mind (mountain biking, football), they work
with any JPEG photo.

**Originals are never deleted or modified**: blurry photos are only moved to a
folder for review, and every edit produces a new copy at the same resolution,
with the same EXIF data and the same color profile.

> The user interface, the program messages and the detailed guides
> (`*_LEGGIMI.md`) are in Italian.

![Before and after example](esempio_prima_dopo.jpg)

## What's inside

| Tool | What it does | How to launch |
|---|---|---|
| **Find blurry** (`trova_sfocate.py`) | Gives each photo a sharpness score and moves the blurry ones to `Sfocate_da_rivedere`. Writes a CSV report. Optional: retouched copies (white balance, exposure, contrast, sharpening) in `Migliorate`. | `Avvia_Trova_Sfocate.command` |
| **Blurry faces** (`volti_sfocati.py`) | Measures sharpness only on faces in the foreground: rejects photos where the subject is out of focus even if the background is sharp. Dry run by default. | `Avvia_Volti_Sfocati.command` |
| **Reduce blur** (`riduci_sfocatura.py`) | Makes slightly out-of-focus photos sharper (Richardson-Lucy deconvolution), copies in `Meno_sfocate`. | `Avvia_Riduci_Sfocatura.command` |
| **Desktop app** (`app_riduci_sfocatura.py` + `stili.py`) | Runs in the browser but entirely on your Mac: batch blur reduction (two fast methods or AI with NAFNet), 17 Lightroom-style photo styles (including sports ones), before/after preview, JPEG/TIFF export and ZIP. | `Avvia_App_Sfocatura.command` |
| **iPhone app "Scatto nitido"** (`iphone/`) | Web page that runs entirely on the phone: sharpness score, face check, blur reduction and styles, saves a full-quality copy. | open `iphone/index.html` in the browser |

Detailed step-by-step guides (in Italian):
[LEGGIMI.md](LEGGIMI.md) (Find blurry) ·
[VOLTI_LEGGIMI.md](VOLTI_LEGGIMI.md) ·
[MENO_SFOCATE_LEGGIMI.md](MENO_SFOCATE_LEGGIMI.md) ·
[APP_LEGGIMI.md](APP_LEGGIMI.md) (desktop app and styles).

## Installation

### Easy way (Mac)

1. Download the repository (green **Code → Download ZIP** button) and unzip it.
2. Make sure you have **Python 3.10 or newer**: in Terminal type
   `python3 --version`. If it's missing, install it from <https://www.python.org/downloads/>.
3. **Right-click** the `.command` file of the tool you want → **Open** →
   confirm **Open** (only needed the first time).

On first launch each launcher creates its own Python environment (`.venv`, or
`.venv_app` for the desktop app) and installs what it needs. The desktop app
needs about 1 GB (PyTorch), 5-10 minutes; after that it starts in a few seconds.

If macOS says "permission denied":

```bash
chmod +x Avvia_*.command
```

### From Terminal

```bash
git clone https://github.com/Pulpo-ita/blurry-photo-finder.git
cd blurry-photo-finder
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then, for example:

```bash
python3 trova_sfocate.py ~/Pictures/Race --prova       # list only, moves nothing
python3 trova_sfocate.py ~/Pictures/Race --soglia 80   # move blurry photos (threshold 80)
python3 trova_sfocate.py ~/Pictures/Race --ripristina  # put them back
python3 volti_sfocati.py ~/Pictures/Race --soglia 60   # face check (dry run)
python3 riduci_sfocatura.py ~/Pictures/Race --forza media
python3 app_riduci_sfocatura.py                        # desktop app in the browser
```

If you only need the command-line tools,
`pip install pillow numpy scipy "opencv-python-headless>=4.8,<5"` is enough.

### iPhone app

The `iphone/` folder is a static web page: you can publish it on any static
host (for example GitHub Pages) and open it in Safari. Photos stay on the
phone; Internet is only needed to load the fonts and the face library
(face-api, from jsDelivr).

## How the sharpness score works

1. The photo is resized to a standard size (1600 px), so the result doesn't
   depend on the camera's megapixels.
2. It is split into an 8×8 grid, and in each cell the **variance of the
   Laplacian** is measured (how many sharp edges there are).
3. The score is the average of the **4 sharpest cells**: a portrait with the
   subject in focus and an intentionally blurred background is not rejected.

Default threshold: **100** (60 for faces). Calibrate it for your camera: the
CSV report helps you pick the right value.

## Tech stack

- **Python 3.10+**
- **Pillow** and **NumPy**: JPEG/TIFF read and write with EXIF and ICC
  profile, scoring, automatic retouching
- **SciPy**: Richardson-Lucy deconvolution, filters for the styles
- **OpenCV 4.x**: face detection (Haar Cascade), multi-scale unsharp mask
- **Gradio**: browser-based user interface (runs locally)
- **PyTorch** + **NAFNet** (Chen et al., ECCV 2022, `NAFNet-REDS-width64`
  weights): AI deblurring, on Apple silicon (MPS) or CPU
- **iPhone app**: plain HTML/CSS/JavaScript with no build step, Canvas API,
  [face-api](https://github.com/vladmandic/face-api) (Tiny Face Detector),
  [jpeg-js](https://github.com/jpeg-js/jpeg-js) for full-quality JPEG
- **`.command`** launchers (macOS shell scripts) that set up the virtual
  environment automatically

## Limitations

- JPEG only (no RAW).
- Photos with little detail (sky, fog, night shots) may score low even when
  they are in focus.
- Blur reduction works well on slight blur; strong motion blur can't really be
  recovered.
- The iPhone app can't delete photos from the Camera Roll: it shows which ones
  are blurry, and you delete them from the Photos app.
