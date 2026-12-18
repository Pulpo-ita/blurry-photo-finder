#!/bin/bash
# Avvio con doppio clic su Mac per "riduci_sfocatura.py".
# La prima volta installa da solo cio' che serve (serve Internet, 1-2 minuti).

cd "$(dirname "$0")" || exit 1
clear
echo "=============================================="
echo "        RENDI MENO SFOCATE LE FOTO"
echo "=============================================="
echo

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 non e' installato su questo Mac."
  echo "Scaricalo da https://www.python.org/downloads/ , installalo e riprova."
  read -r -p "Premi Invio per chiudere."
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv || { read -r -p "Errore. Premi Invio per chiudere."; exit 1; }
fi
PY=".venv/bin/python"

if ! "$PY" -c "import PIL, numpy, scipy" >/dev/null 2>&1; then
  echo "Primo avvio: installo i componenti necessari (serve Internet, attendi)..."
  "$PY" -m pip install --quiet --upgrade pip
  if ! "$PY" -m pip install --quiet pillow numpy scipy; then
    echo
    echo "Installazione non riuscita. Controlla la connessione e riprova."
    read -r -p "Premi Invio per chiudere."
    exit 1
  fi
  echo "Fatto!"
  echo
fi

echo "Trascina qui dentro una CARTELLA (es. 'Sfocate_da_rivedere') o una singola FOTO,"
echo "poi premi Invio:"
read -r PERCORSO
PERCORSO="$(printf '%s' "$PERCORSO" | sed -e 's/[[:space:]]*$//' -e "s/^'//" -e "s/'$//" -e 's/\\\(.\)/\1/g')"
if [ ! -e "$PERCORSO" ]; then
  echo "Non trovo: $PERCORSO"
  read -r -p "Premi Invio per chiudere."
  exit 1
fi

echo
echo "Quanta sfocatura vuoi togliere?"
echo "  l = lieve   (foto appena morbide, risultato piu' naturale)"
echo "  m = media   (consigliata)"
echo "  f = forte   (foto piu' sfocate; puo' creare aloni)"
read -r -p "Scelta [m]: " F
case "$F" in l|L) FORZA=lieve ;; f|F) FORZA=forte ;; *) FORZA=media ;; esac

echo
echo "Formato delle copie:"
echo "  j = JPEG alla massima qualita' (consigliato)"
echo "  t = TIFF senza alcuna perdita (file molto piu' grandi)"
read -r -p "Scelta [j]: " FMT
EXTRA=""
case "$FMT" in t|T) EXTRA="--tiff" ;; esac

echo
"$PY" riduci_sfocatura.py "$PERCORSO" --forza "$FORZA" $EXTRA
if [ -d "$PERCORSO" ]; then open "$PERCORSO/Meno_sfocate" 2>/dev/null
else open "$(dirname "$PERCORSO")/Meno_sfocate" 2>/dev/null; fi

echo
read -r -p "Finito. Premi Invio per chiudere."
