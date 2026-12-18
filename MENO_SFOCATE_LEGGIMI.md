# riduci_sfocatura.py: rendere meno sfocate le foto

Crea **copie meno sfocate** delle foto nella sottocartella `Meno_sfocate`.
Gli originali non vengono mai toccati. Le copie hanno la stessa risoluzione,
gli stessi dati EXIF e lo stesso profilo colore. Si salvano in JPEG qualità 98
(4:4:4) oppure in TIFF senza nessuna perdita.

## Cosa aspettarsi, onestamente

| Foto | Risultato |
|---|---|
| appena morbida, fuoco di poco mancato | miglioramento visibile, spesso torna "buona" |
| sfocata in modo evidente | più leggibile, ma non come una foto a fuoco |
| molto sfocata o **mossa** (con scie) | non recuperabile: si ottengono solo aloni e grana |

Nessun programma può ricreare dettagli che la fotocamera non ha registrato.
Lo script ricostruisce il più possibile quelli che la sfocatura ha solo
"spalmato". Nel file `esempio_meno_sfocate.jpg` trovi un prima/dopo.

## Come si usa (Mac)

1. Clic destro su `Avvia_Riduci_Sfocatura.command`, poi **Apri**. La prima volta
   installa da solo quello che serve (1-2 minuti).
2. Trascina nella finestra una cartella o una singola foto e premi Invio.
   Va bene anche la cartella `Sfocate_da_rivedere` creata dall'altro programma.
3. Scegli la forza: `l` lieve, `m` media (consigliata) oppure `f` forte.
4. Scegli il formato: `j` per JPEG oppure `t` per TIFF.
5. La cartella `Meno_sfocate` si apre da sola. Confronta le copie con gli
   originali ingrandendo al 100%.

Se vedi aloni chiari o scuri attorno ai contorni, oppure troppa grana, riprova
con una forza più bassa.

## Da Terminale

```bash
python3 riduci_sfocatura.py CARTELLA_O_FOTO              # forza media, JPEG
python3 riduci_sfocatura.py CARTELLA --forza lieve
python3 riduci_sfocatura.py CARTELLA --forza forte --tiff
```
(richiede `pip install pillow numpy scipy`)

## Come funziona

Lo script usa la deconvoluzione di Richardson-Lucy sulla sola luminosità, così
i colori non creano aloni. Poi applica un antirumore leggero solo nelle zone
uniformi, come il cielo e la pelle. Una foto da 24 megapixel richiede circa
10-20 secondi.
