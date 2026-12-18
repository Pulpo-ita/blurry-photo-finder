#!/bin/bash
# Avvio con doppio clic su Mac per "volti_sfocati.py".
# La prima volta installa OpenCV da solo (serve Internet, 1-2 minuti).

cd "$(dirname "$0")" || exit 1
clear
echo "=============================================="
echo "      TROVA FOTO CON I VOLTI SFOCATI"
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

if ! "$PY" -c "import cv2, numpy" >/dev/null 2>&1; then
  echo "Primo avvio: installo OpenCV (serve Internet, attendi)..."
  "$PY" -m pip install --quiet --upgrade pip
  if ! "$PY" -m pip install --quiet "opencv-python>=4.8,<5"; then
    echo
    echo "Installazione non riuscita. Controlla la connessione e riprova."
    read -r -p "Premi Invio per chiudere."
    exit 1
  fi
  echo "Fatto!"
  echo
fi

echo "Trascina qui dentro la CARTELLA con le foto, poi premi Invio:"
read -r CARTELLA
CARTELLA="$(printf '%s' "$CARTELLA" | sed -e 's/[[:space:]]*$//' -e "s/^'//" -e "s/'$//" -e 's/\\\(.\)/\1/g')"
if [ ! -d "$CARTELLA" ]; then
  echo "Non trovo la cartella: $CARTELLA"
  read -r -p "Premi Invio per chiudere."
  exit 1
fi

SOGLIA=60
while true; do
  echo
  # Prova (dry run): nessun file viene modificato
  "$PY" volti_sfocati.py "$CARTELLA" --soglia "$SOGLIA"
  echo
  echo "Cosa vuoi fare?"
  echo "  s  = sposta le foto con i volti sfocati nella cartella 'sfocate'"
  echo "  un numero (es. 40 o 90) = riprova con un'altra soglia"
  echo "       (piu' basso = scarta meno foto, piu' alto = piu' severo)"
  echo "  n  = esci senza toccare niente"
  read -r -p "Scelta: " SCELTA
  case "$SCELTA" in
    s|S|si|SI|Si)
      "$PY" volti_sfocati.py "$CARTELLA" --soglia "$SOGLIA" --esegui
      open "$CARTELLA/sfocate" 2>/dev/null
      break ;;
    n|N|no|NO)
      echo "Ok, nessuna foto spostata."
      break ;;
    *[!0-9.,]*|"")
      echo "Scelta non valida." ;;
    *)
      SOGLIA="${SCELTA/,/.}" ;;
  esac
done

echo
read -r -p "Finito. Premi Invio per chiudere."
