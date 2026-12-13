# Case di Desk Buddy (stampa 3D)

Case in orizzontale per la Freenove ESP32 Display 2,4" (FNK0114A), fatto per la batteria **LiPo 103450**
(3,7 V, 2000 mAh, 10 × 34 × 50 mm), con tre modi per farlo stare in piedi.
Misure esterne **79,6 × 59,9 × 26,8 mm** (senza supporto).

![I tre supporti](anteprima_supporti.png)
![Esploso](anteprima_esploso.png)

Le misure della scheda vengono dal disegno ufficiale (`../freenove/misure_scheda.pdf`).
Il modello è stato controllato al computer (nessun pezzo tocca la scheda o un altro pezzo),
**ma non è ancora stato stampato**: stampa prima la cornice e prova la scheda.

## Pezzi

| File | Quanti | Cos'è |
|---|---|---|
| `stl/1_cornice.stl` | 1 | davanti: finestra sullo schermo, colonnine per la scheda, apertura USB-C a destra |
| `stl/2_separatore.stl` | 1 | lastrina tra scheda e batteria (la batteria non tocca i componenti) |
| `stl/3A_coperchio_piede_fisso.stl` | 1 | **A** – coperchio + piede inclinato di 18° con coda dietro |
| `stl/3B_coperchio_piedini_girevoli.stl` + `stl/3B_piedino_x2.stl` | 1 + **2** | **B** – coperchio con pattino e due piedini che ruotano verso dietro |
| `stl/3C_coperchio_semplice.stl` + `stl/3C_supporto_separato.stl` | 1 + 1 | **C** – coperchio liscio + supporto inclinato di 18° a parte |

Per ogni case serve **un solo coperchio** (A, B o C). Si possono stampare tutti e tre e cambiarli:
si svitano quattro viti.

## Viteria

- 4 viti **M3 × 6** (autofilettanti, o normali M3 che si fanno il filetto nella plastica): scheda → cornice
- 4 viti **M3 × 10**: coperchio → cornice (si avvitano da dietro, dentro le colonne)
- solo per **B**: 2 pezzetti di **filamento da 1,75 mm** lunghi ~7 mm come perni dei piedini

Fori pilota da 2,5 mm. Se le viti entrano troppo dure o troppo lente cambia `VITE_SCHEDA_FORO` e
`VITE_CASE_FORO` in `case_deskbuddy.py` e rigenera.

## Stampa

PLA o PETG, strato 0,2 mm, 3 perimetri, riempimento 20 %. Gli STL sono già orientati.

| Pezzo | Appoggio sul piatto | Supporti |
|---|---|---|
| Cornice | faccia davanti in giù | no |
| Separatore, piedini | piatti | no |
| Coperchio B e C | retro in giù | no |
| Coperchio A | sulla base, come starà sulla scrivania | **sì, solo dentro il vano batteria** (sotto la parete in alto) |
| Supporto C | sulla base | no |

## Montaggio

1. Salda il cavetto con il connettore MX1.25 alla batteria: filo rosso = +, polarità della presa in
   `../img/polarita_batteria.png`. **Controlla col tester prima di collegare.**
2. Appoggia la scheda nella cornice con lo schermo verso la finestra e l'USB-C verso l'apertura a
   destra. Avvita le 4 viti M3 × 6 nei fori della scheda.
3. Collega la batteria. Il cavo passa nell'intaglio del separatore (in basso, vicino a BAT).
4. Metti la batteria nel coperchio, dentro i bordini al centro, con i fili verso destra (dove il bordino
   è aperto). Resta 1 mm sopra la batteria: non schiacciarla, le LiPo col tempo si gonfiano un po'.
   Poi il separatore, appoggiato sul gradino.
5. Chiudi con le 4 viti M3 × 10 da dietro.
6. Solo B: metti il piedino nel suo incavo, infila il perno di filamento dal basso fino in fondo al
   foro, taglialo a filo e schiaccia la punta con il saldatore dentro l'incavetto sotto il piedino
   (fa da testa e il piedino non cade quando sollevi il case). Una goccia di colla nel foro in alto
   lo tiene fermo.

## I tre supporti

Il case è profondo meno di 3 cm e la batteria sta dietro: senza niente dietro, basta una spinta di circa
25 g in alto sullo schermo per ribaltarlo all'indietro, e il touch è resistivo (va premuto).
Per questo tutti i supporti allungano l'appoggio dietro il case. Stime con la 103450 (~38 g):

| | Inclinazione | Ingombro sul tavolo (profondità) | Si ribalta con una spinta di |
|---|---|---|---|
| A – piede fisso | 18° | ~61 mm | ~110 g |
| B – piedini girevoli aperti | dritto | ~53 mm | ~80 g |
| B – piedini chiusi | dritto | 27 mm | ~25 g |
| C – supporto separato | 18° | ~66 mm | ~130 g |

Il "piedino ribaltabile" che avevamo pensato all'inizio (una gamba che si apre dietro come una
cornice da foto) su un case così spesso non funziona: il peso lo farebbe ripiegare o il case
cadrebbe in avanti. I piedini di B girano invece sul piano del tavolo, attorno a un perno verticale:
il peso non li fa chiudere e non serve nessun fermo.

## Cose da sapere

- I tasti **BOOT** e **RESET** restano dentro (sono dietro la scheda, verso la batteria). Non servono
  per caricare il firmware via USB; per premerli si apre il coperchio.
- La microSD non è raggiungibile da fuori.
- La spina USB-C deve passare nell'apertura (12,6 × 7,3 mm): vanno bene quasi tutti i cavi, non
  quelli con la spina molto grossa.
- In orizzontale con l'USB a destra il lato antenna è a sinistra. Nel firmware si usa l'ambiente
  `freenove_fnk0114a_landscape`; se l'immagine esce capovolta va cambiata la rotazione (1 ↔ 3).

## Modificare il modello

`case_deskbuddy.py` genera tutti gli STL (Python 3 con `pip install manifold3d trimesh numpy`):

```
python case_deskbuddy.py stl
```

In cima al file ci sono i parametri: batteria (`BATTERIA`, `BATT_L`, `BATT_W`), inclinazione (`ANGOLO`),
giochi, fori delle viti, lunghezza della coda (`CODA`).
