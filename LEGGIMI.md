# Trova foto sfocate (versione 2) - istruzioni per Mac

Il programma guarda tutte le foto JPEG di una cartella, dà a ognuna un
**punteggio di nitidezza** e **sposta** quelle sfocate in una sottocartella
chiamata `Sfocate_da_rivedere`. **Non cancella mai niente**: decidi tu cosa buttare.
Se vuoi, poi crea anche **copie ritoccate** delle foto nitide, nella cartella
`Migliorate`, lasciando intatti gli originali.

## 1. Installazione (una volta sola)

1. Scarica `TrovaSfocate.zip` e fai doppio clic: si crea la cartella `TrovaSfocate`.
2. Spostala dove preferisci (per esempio in Documenti). Dentro ci sono:
   - `Avvia_Trova_Sfocate.command` → è il programma da avviare
   - `trova_sfocate.py` → il "motore" (non serve aprirlo)
   - `LEGGIMI.md` → queste istruzioni
3. Serve **Python 3**. Per controllare: apri l'app **Terminale** e scrivi
   `python3 --version` e premi Invio.
   - Se compare un numero (es. `Python 3.12.4`) sei a posto.
   - Se il Mac propone di installare gli "strumenti per sviluppatori", accetta,
     oppure scarica Python da <https://www.python.org/downloads/> e installalo.

## 2. Primo avvio

1. **Clic destro** su `Avvia_Trova_Sfocate.command` → **Apri** → conferma **Apri**.
   (Solo la prima volta il Mac avvisa che il file viene da Internet. Se non
   compare il pulsante Apri: Impostazioni di Sistema → Privacy e sicurezza →
   in fondo "Apri comunque".)
2. Si apre una finestra del Terminale. La prima volta il programma scarica da solo
   due componenti (serve Internet, 1-2 minuti). Le volte dopo parte subito.

> Se compare "permesso negato": apri il Terminale, scrivi `chmod +x ` (con lo
> spazio finale), trascina dentro il file `Avvia_Trova_Sfocate.command`, premi Invio
> e riprova.

## 3. Uso normale

1. Copia le foto dalla scheda SD in una cartella del Mac, come fai di solito.
2. Doppio clic su `Avvia_Trova_Sfocate.command`.
3. **Trascina la cartella delle foto dentro la finestra** del Terminale e premi Invio.
4. Il programma mostra l'elenco con punteggio ed esito (`ok` / `SFOCATA`).
   **In questa fase non sposta ancora niente.** Poi chiede:
   - `s` → sposta le sfocate in `Sfocate_da_rivedere` (la cartella si apre da sola);
   - un numero, es. `60` o `150` → rifà l'analisi con un'altra soglia;
   - `n` → esce senza toccare niente.
5. Apri `Sfocate_da_rivedere`: butta nel Cestino quelle davvero da eliminare, e
   rimetti nella cartella di partenza quelle buone.

6. Alla fine il programma chiede se vuoi le **copie ritoccate** delle foto rimaste:
   - `j` → copie JPEG alla massima qualità;
   - `t` → copie TIFF, senza nessuna perdita (file 5-6 volte più grandi);
   - `n` → nessun ritocco.

Nella cartella delle foto trovi anche `rapporto_nitidezza.csv` (si apre con
Numbers o Excel) con tutte le foto ordinate dalla meno alla più nitida.

## 4. Regolare la soglia

- Soglia predefinita: **100**.
- Scarta **troppe** foto buone? Prova una soglia più **bassa** (es. 60).
- Lascia passare foto sfocate? Prova una soglia più **alta** (es. 150).
- Trucco: guarda nel rapporto il punteggio della foto sfocata "più alta" e
  della buona "più bassa", e scegli un numero in mezzo. Con la stessa
  fotocamera la soglia giusta resta quasi sempre la stessa.

## Il ritocco automatico

Su ogni foto nitida il programma corregge, in modo leggero:
- **bilanciamento del bianco** (toglie le dominanti di colore, es. troppo giallo);
- **esposizione e livelli** (schiarisce le foto scure, ravviva quelle "slavate");
- **contrasto e colore** (un filo più vivaci, senza effetto finto);
- **nitidezza** (leggera, proporzionata alla risoluzione).

**Qualità delle copie:** stessa risoluzione dell'originale, stessi dati
(data, fotocamera, obiettivo) e stesso profilo colore. In JPEG si usa la qualità
98 senza riduzione del colore: ogni salvataggio JPEG comporta una perdita minima,
ma a questo livello non si vede. Se vuoi zero perdita assoluta scegli `t` (TIFF).
Gli originali restano sempre come sono.

## Come funziona (in breve)

Ogni foto viene ridotta a una dimensione standard e divisa in 64 zone (8×8).
In ogni zona si misura quanti contorni netti ci sono (varianza del Laplaciano).
Il punteggio è la media delle 4 zone più nitide: così un ritratto con il
soggetto a fuoco e lo sfondo volutamente sfocato **non** viene scartato.

## Limiti di questa prima versione

- Legge solo JPEG (non i file RAW).
- Le foto con pochissimi dettagli (cielo, nebbia, mare liscio, notturni scuri)
  possono avere punteggi bassi anche se sono a fuoco: controllale nella cartella.
- Il mosso in una sola direzione a volte non viene riconosciuto.
- Il ritocco è automatico e prudente: non sostituisce un ritocco a mano (non
  raddrizza, non ritaglia, non toglie il rumore).

## Per esperti: uso da Terminale

```
python3 trova_sfocate.py CARTELLA --prova          # solo elenco
python3 trova_sfocate.py CARTELLA --soglia 80      # sposta con soglia 80
python3 trova_sfocate.py CARTELLA --ripristina     # rimette a posto le foto spostate
python3 trova_sfocate.py CARTELLA --migliora       # copie ritoccate in JPEG
python3 trova_sfocate.py CARTELLA --migliora --tiff  # copie ritoccate in TIFF
```
(richiede `pip install pillow numpy`)
