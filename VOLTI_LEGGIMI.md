# volti_sfocati.py: foto con i volti sfocati

Lo script cerca i volti in ogni foto e misura la nitidezza **solo sul ritaglio del
volto** (varianza del Laplaciano, `cv2.Laplacian`). Così un ritratto con lo sfondo
sfocato resta tra le buone, mentre una foto con lo sfondo nitido e il volto
fuori fuoco viene scartata.

**Solo i volti in primo piano.** Vengono valutati solo i volti grandi almeno
la metà del volto più grande della foto (`PRIMO_PIANO = 0.5`). Le persone
piccole sullo sfondo, che è normale siano sfocate, non contano. Quindi:
- soggetto a fuoco e passanti sfocati dietro → la foto **resta**;
- soggetto sfocato e qualcuno a fuoco sullo sfondo → la foto **viene scartata**.

Per cambiare questo comportamento usa `--primo-piano 0.7`, che è più selettivo
e considera solo i volti quasi grandi come il principale, oppure
`--primo-piano 0`, che valuta tutti i volti.

## Installazione (Mac)

Apri il Terminale nella cartella dello script e scrivi:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install "opencv-python>=4.8,<5"
```

Perché `<5`: dalla versione 5 OpenCV ha tolto gli Haar Cascade dal pacchetto
base. La serie 4.x li include già, quindi non devi scaricare nessun modello.
Le volte successive basta `source .venv/bin/activate` prima di usare lo script.

## Uso

Le impostazioni sono in cima al file (`INPUT_DIR`, `OUTPUT_DIR`, `THRESHOLD`,
`DRY_RUN`, `AZIONE`, `PRIMO_PIANO`, `CRITERIO`). In alternativa le passi da riga di comando:

```bash
python3 volti_sfocati.py ~/Pictures/Gita                   # dry run: mostra soltanto
python3 volti_sfocati.py ~/Pictures/Gita --soglia 80       # altra soglia
python3 volti_sfocati.py ~/Pictures/Gita --esegui          # sposta davvero in Gita/sfocate/
python3 volti_sfocati.py ~/Pictures/Gita --esegui --elimina  # elimina (chiede conferma)
python3 volti_sfocati.py ~/Pictures/Gita --criterio peggiore # basta un volto sfocato (tra quelli in primo piano)
python3 volti_sfocati.py ~/Pictures/Gita --primo-piano 0     # valuta anche i volti sullo sfondo
```

Con `DRY_RUN = True` (impostazione predefinita) nessun file viene toccato:
lo script stampa il punteggio di ogni foto e l'elenco di quelle che sposterebbe.
Scrive anche `rapporto_volti.csv` nella cartella, che si apre con Numbers o Excel.

**Le foto senza volti vengono sempre ignorate.** Per quelle usa `trova_sfocate.py`.

## Come scegliere la soglia

1. Prendi una cartella di prova con 20-30 foto, alcune buone e alcune con i volti sfocati.
2. Lancia lo script in dry run e guarda i punteggi stampati (oppure apri il CSV
   e ordinalo per punteggio).
3. Trova il punteggio più **alto** tra le foto sfocate e quello più **basso**
   tra le buone. Come soglia scegli un numero **a metà** tra i due.
4. Riprova sulla stessa cartella. Se scarta foto buone, abbassa la soglia. Se
   lascia passare foto sfocate, alzala.

Valori indicativi dei miei test (la soglia predefinita è **60**):

| volto | punteggio |
|---|---|
| a fuoco | 85-185 |
| leggermente morbido | 30-55 |
| chiaramente sfocato | sotto 25 |

Con la stessa fotocamera e luce simile la soglia giusta resta stabile. Con
ISO alti (foto al chiuso, di sera) il rumore alza un po' i punteggi, quindi
conviene una soglia un po' più alta.

## Limiti

- Gli Haar Cascade trovano bene i volti frontali e di profilo, ma meno bene
  quelli inclinati, coperti (occhiali da sole, mani) o al buio.
- I volti più piccoli di 80 px vengono ignorati (`VOLTO_MIN_PX`): sono troppo
  piccoli per giudicare se sono a fuoco.
- Ogni tanto un oggetto viene scambiato per un volto. Con `CRITERIO = "migliore"`
  questo non fa scartare una foto buona.
