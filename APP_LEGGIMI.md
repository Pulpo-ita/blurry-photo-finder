# App "Riduci la sfocatura" (con stili): tante foto insieme, nel browser

Un'app con finestra grafica (si apre nel browser, ma lavora **solo sul tuo Mac**:
le foto non vanno su Internet). Serve a rendere meno sfocate molte foto in una volta.

- Scegli una **cartella** del Mac oppure **carichi** le foto trascinandole.
- Scegli il **metodo**: due veloci oppure l'intelligenza artificiale (NAFNet).
- Dai a tutte uno **stile** (bianco e nero, vintage, cinematografico...) e salvi i tuoi.
- Guardi l'**anteprima prima/dopo** su una foto campione.
- Salvi tutte le copie in una **cartella** e, se vuoi, anche in un **file ZIP**.

**Gli originali non vengono mai modificati.** Le copie hanno la stessa
risoluzione, gli stessi dati EXIF (data, fotocamera, obiettivo...) e lo stesso
profilo colore, in JPEG qualità 98 (4:4:4) oppure in TIFF senza nessuna perdita.

## Primo avvio

1. Tieni insieme nella stessa cartella `Avvia_App_Sfocatura.command`,
   `app_riduci_sfocatura.py`, `riduci_sfocatura.py` e `stili.py`.
2. **Clic destro** su `Avvia_App_Sfocatura.command`, poi **Apri**, poi conferma **Apri**.
3. La prima volta installa da solo i componenti, tra cui PyTorch per l'AI:
   circa **1 GB**, **5-10 minuti**. Le volte dopo parte in pochi secondi.
4. Si apre il browser con l'app. **Lascia aperta la finestra del Terminale**
   finché usi l'app; quando hai finito, chiudila.

Serve Python 3.10 o più recente. Se manca, il programma te lo dice: scaricalo da
<https://www.python.org/downloads/>.

## Uso

1. **Quali foto**: premi **Scegli cartella...** e scegli la cartella nel Finder.
   In alternativa seleziona "Carica file" e trascina le foto.
2. **Riduzione della sfocatura**: scegli metodo, forza e intensità (vedi sotto).
   Se vuoi solo cambiare lo stile, scegli "Nessuna riduzione (solo stile)".
3. **Stile**: scegli un preset di stile (vedi sotto) e regola l'intensità.
4. **Anteprima**: scegli una foto campione e premi **Mostra anteprima prima/dopo**.
   Con "Ritaglio al 100%" vedi la zona con più dettagli, utile per la nitidezza.
   Con "Foto intera" vedi tutta la foto, utile per lo stile e la vignettatura.
   Trascina il cursore per confrontare. Sotto trovi il **tempo stimato per foto** su questo Mac.
5. **Salva tutte**: scegli JPEG o TIFF, se vuoi spunta "Crea anche un file ZIP",
   premi **Elabora tutte le foto**. Se lasci vuota la cartella di output, le
   copie vanno nella sottocartella `Elaborate`, che si apre da sola alla fine.
   Il pulsante **Ferma** interrompe il lavoro; le foto già fatte restano salvate.

## Stili (preset)

Lo stile si applica dopo la riduzione della sfocatura, a tutte le foto.
Nel file `esempio_stili.jpg` vedi gli stili pronti su una stessa foto.

| Stile pronto | Effetto |
|---|---|
| Correzione automatica (istogramma) | sistema da sola ogni foto guardando il suo istogramma (vedi sotto) |
| Vivido | più contrasto e colori più intensi |
| Caldo (luce dorata) | toni più caldi, da tramonto |
| Freddo (luce invernale) | toni più azzurri |
| Bianco e nero classico | B/N con un po' di contrasto |
| Bianco e nero drammatico | B/N molto contrastato, bordi scuri, un filo di grana |
| Seppia | toni marroni da foto antica |
| Vintage pellicola | colori spenti e caldi, neri sbiaditi, grana, bordi scuri |
| Cinematografico | ombre azzurre e luci arancio, come nei film |
| Pastello morbido | foto chiara, poco contrasto, colori tenui |
| Matte moderno | neri sbiaditi, look "Instagram" |

**Stili per lo sport** (esempio in `esempio_stili_sport.jpg`):

| Stile | Quando usarlo |
|---|---|
| MTB - fango e terra | percorsi asciutti o fangosi: toni caldi, dettaglio di terra, schizzi e bici |
| MTB - bosco e sentiero | sotto gli alberi: schiarisce le ombre, verdi più ricchi |
| MTB - azione grintosa | salti e discese: molto dettaglio, colori spenti, bordi scuri |
| Calcio - erba vivida | partite di giorno: erba verde brillante, maglie nitide |
| Calcio - notturna (riflettori) | sotto i fari: schiarisce le ombre, corregge la luce gialla |
| Calcio - giornata grigia o pioggia | cielo coperto: più luce, contrasto e colore |

Gli stili sportivi usano tre cursori in più: **Ombre** (schiarisce le zone scure,
per esempio i volti sotto il casco), **Chiarezza** (contrasto locale: fango,
muscoli, maglie) e **Verdi** (rende più o meno intensa solo l'erba o il bosco).
Ogni foto è diversa: parti dal preset e ritocca i cursori guardando l'anteprima.

**Correzione automatica (istogramma)** (esempio in `esempio_istogramma.jpg`):
legge l'istogramma di ogni foto e la corregge come i "Livelli automatici" di
Photoshop. Per ogni colore (rosso, verde, blu) porta i pixel più scuri al nero e i
più chiari al bianco, così le foto slavate o scure riprendono contrasto e le
dominanti di colore (luce gialla dei riflettori, azzurro dell'ombra) si riducono.
Poi aggiusta un po' la luminosità media. È diversa per ogni foto: in un lotto con
luce che cambia, ognuna viene corretta per conto suo. Una foto già buona cambia poco.
La trovi anche come cursore **Correzione da istogramma**: puoi aggiungerla a
qualsiasi altro stile (per esempio istogramma 100 + "Calcio - erba vivida").
Se una scena è volutamente colorata (tramonto, luce calda) e la correzione la
"spegne", abbassa il cursore o l'intensità.

- **Intensità dello stile**: al 50% lo stile è a metà strada tra la foto e il preset.
- **Regola lo stile a mano / crea il tuo**: apre i cursori (base colore, B/N o
  seppia; esposizione, contrasto, saturazione, temperatura, viraggio cinema,
  dissolvenza, vignettatura, grana, ombre, chiarezza, verdi, correzione da
  istogramma). Quando scegli un preset, i cursori si
  posizionano da soli: puoi partire da lì e ritoccare.
- **I tuoi stili**: scrivi un nome e premi **Salva stile**. Lo ritrovi nel menu
  come "[Mio] nome", anche le volte dopo (resta nel file `stili_utente.json`).
  **Elimina** cancella lo stile "[Mio]" selezionato; quelli pronti non si cancellano.

## Quale metodo scegliere

| Metodo | Per cosa | Tempo per foto da 24 MP |
|---|---|---|
| Deconvoluzione (Richardson-Lucy) | foto **appena morbide**, fuoco di poco mancato | 10-20 secondi |
| Maschera di contrasto avanzata (OpenCV) | più nitidezza percepita, senza aloni | 1-3 secondi |
| AI: NAFNet | foto **mosse** (mano che trema, soggetto che si muove) | da circa 1 minuto a vari minuti |

- **Forza** (lieve / media / forte) vale solo per i due metodi veloci.
- **Intensità finale**: mescola il risultato con l'originale. Se vedi aloni
  attorno ai contorni o troppa grana, abbassala (per esempio al 60-70%).

## L'AI (NAFNet), onestamente

- È una rete neurale pubblicata nel 2022 da ricercatori di Megvii (articolo
  "Simple Baselines for Image Restoration"). L'app usa il modello ufficiale
  `NAFNet-REDS-width64`, che si scarica da solo la prima volta (**circa 270 MB**)
  nella cartella `modelli`.
- È stata **addestrata sul mosso** (fotogrammi video sfocati dal movimento),
  **non** sulla sfocatura da messa a fuoco sbagliata. Su una foto solo fuori
  fuoco può migliorare poco: in quel caso la deconvoluzione spesso fa meglio.
  Prova entrambi i metodi nell'anteprima.
- Sul Mac con chip Apple (M1, M2, M3, M4...) usa la scheda grafica integrata
  (Metal). È comunque **lenta**: la foto viene elaborata a pezzi di 512x512
  pixel, e una foto da 24 MP ne ha oltre 100. Calcola **circa 1 minuto o più per
  foto**, a seconda del Mac. 200 foto possono richiedere ore: conviene lasciarlo
  lavorare di sera. L'anteprima ti dà la stima vera per il tuo Mac.
- Non ho potuto provarla con i pesi veri su un Mac reale. L'ho verificata qui con
  la stessa architettura (67,9 milioni di parametri, identica a quella ufficiale).
  Se all'avvio dell'AI compare un errore, mandami il testo.

## Limiti di tutti i metodi

Nessun programma ricrea dettagli che la fotocamera non ha registrato. Le foto
appena sfocate migliorano in modo visibile. Quelle sfocate in modo evidente
diventano più leggibili, ma non come una foto a fuoco. Quelle **molto** sfocate
restano da buttare.

## Problemi comuni

- **"Impossibile aprire, sviluppatore non identificato"**: clic destro, poi Apri.
  Oppure Impostazioni di Sistema, poi Privacy e sicurezza, poi "Apri comunque".
- **"Permesso negato"**: apri il Terminale, scrivi `chmod +x ` (con lo spazio),
  trascina dentro il file `.command` e premi Invio.
- **Il browser non si apre**: vai a <http://127.0.0.1:7860>.
- **Foto HEIC o RAW**: non sono supportate. Vanno bene JPEG, PNG e TIFF.
