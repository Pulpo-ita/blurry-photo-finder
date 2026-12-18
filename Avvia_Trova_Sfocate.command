#!/bin/bash
# Avvio con doppio clic su Mac per "Trova foto sfocate".
# La prima volta prepara da solo quello che serve (serve Internet, 1-2 minuti).

cd "$(dirname "$0")" || exit 1
clear
echo "=============================================="
echo "        TROVA FOTO SFOCATE - versione 2"
echo "=============================================="
echo

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 non e' installato su questo Mac."
  echo "Scaricalo da https://www.python.org/downloads/ , installalo e riprova."
  read -r -p "Premi Invio per chiudere."
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "Primo avvio: preparo il programma (serve Internet, attendi)..."
  python3 -m venv .venv && .venv/bin/python -m pip install --quiet --upgrade pip \
    && .venv/bin/python -m pip install --quiet pillow numpy
  if [ $? -ne 0 ]; then
    rm -rf .venv
    echo
    echo "Qualcosa e' andato storto nella preparazione. Controlla la connessione e riprova."
    read -r -p "Premi Invio per chiudere."
    exit 1
  fi
  echo "Fatto!"
  echo
fi

PY=".venv/bin/python"

echo "Trascina qui dentro la CARTELLA con le foto, poi premi Invio:"
read -r CARTELLA
# Toglie gli spazi finali, le virgolette e le barre "\" che il Mac aggiunge
CARTELLA="$(printf '%s' "$CARTELLA" | sed -e 's/[[:space:]]*$//' -e "s/^'//" -e "s/'$//" -e 's/\\\(.\)/\1/g')"

if [ ! -d "$CARTELLA" ]; then
  echo "Non trovo la cartella: $CARTELLA"
  read -r -p "Premi Invio per chiudere."
  exit 1
fi

SOGLIA=100
while true; do
  echo
  "$PY" trova_sfocate.py "$CARTELLA" --soglia "$SOGLIA" --prova
  echo
  echo "Cosa vuoi fare?"
  echo "  s  = sposta le foto sfocate nella cartella 'Sfocate_da_rivedere'"
  echo "  un numero (es. 60 o 150) = riprova con un'altra soglia"
  echo "       (piu' basso = scarta meno foto, piu' alto = piu' severo)"
  echo "  n  = esci senza toccare niente"
  read -r -p "Scelta: " SCELTA
  case "$SCELTA" in
    s|S|si|SI|Si)
      "$PY" trova_sfocate.py "$CARTELLA" --soglia "$SOGLIA"
      open "$CARTELLA/Sfocate_da_rivedere" 2>/dev/null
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
echo "----------------------------------------------"
echo "Vuoi creare copie RITOCCATE delle foto rimaste (quelle nitide)?"
echo "Gli originali non vengono toccati: le copie vanno nella cartella 'Migliorate'."
echo "  j = si', copie JPEG alla massima qualita' (stessa risoluzione)"
echo "  t = si', copie TIFF senza alcuna perdita (file molto piu' grandi)"
echo "  n = no"
read -r -p "Scelta: " RITOCCO
case "$RITOCCO" in
  j|J) "$PY" trova_sfocate.py "$CARTELLA" --migliora && open "$CARTELLA/Migliorate" ;;
  t|T) "$PY" trova_sfocate.py "$CARTELLA" --migliora --tiff && open "$CARTELLA/Migliorate" ;;
  *) echo "Ok, nessun ritocco." ;;
esac

echo
read -r -p "Finito. Premi Invio per chiudere."
