#!/bin/bash
# Avvio con doppio clic su Mac dell'app "Riduci la sfocatura" (interfaccia nel browser).
# La prima volta installa da solo cio' che serve (serve Internet, 5-10 minuti, circa 1 GB).

cd "$(dirname "$0")" || exit 1
clear
echo "=============================================="
echo "     RIDUCI LA SFOCATURA - app nel browser"
echo "=============================================="
echo

# Serve Python 3.10 o piu' recente: cerco la versione migliore installata.
PYBASE=""
for c in python3.13 python3.12 python3.11 python3.10 python3 /opt/homebrew/bin/python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then
    PYBASE="$c"; break
  fi
done
if [ -z "$PYBASE" ]; then
  echo "Serve Python 3.10 o piu' recente, e su questo Mac non l'ho trovato."
  echo "Scaricalo da https://www.python.org/downloads/ , installalo e riprova."
  read -r -p "Premi Invio per chiudere."
  exit 1
fi

# Ambiente separato da quello degli altri programmi (contiene PyTorch, che e' grande).
if [ ! -x ".venv_app/bin/python" ]; then
  echo "Preparo l'ambiente con $("$PYBASE" --version)..."
  "$PYBASE" -m venv .venv_app || { read -r -p "Errore. Premi Invio per chiudere."; exit 1; }
fi
PY=".venv_app/bin/python"

if ! "$PY" -c "import gradio, torch, cv2, scipy, PIL, numpy" >/dev/null 2>&1; then
  echo "Primo avvio: installo i componenti (circa 1 GB, serve Internet: 5-10 minuti)..."
  "$PY" -m pip install --quiet --upgrade pip
  if ! "$PY" -m pip install --quiet gradio pillow numpy scipy "opencv-python-headless>=4.8,<5" torch; then
    echo
    echo "Installazione non riuscita. Controlla la connessione e riprova."
    read -r -p "Premi Invio per chiudere."
    exit 1
  fi
  echo "Fatto!"
  echo
fi

echo "Avvio l'app: tra pochi secondi si apre il browser."
echo "Se non si apre, vai a questo indirizzo:  http://127.0.0.1:7860"
echo
echo ">>> Lascia aperta questa finestra mentre usi l'app."
echo ">>> Per chiudere l'app: chiudi questa finestra (oppure premi Ctrl+C)."
echo
"$PY" app_riduci_sfocatura.py
echo
read -r -p "App chiusa. Premi Invio per chiudere la finestra."
