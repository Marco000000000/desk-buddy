# Registro modifiche tra agenti

Una riga per modifica: data · chi · file · cosa e perché. Le più recenti in alto.

- 2026-12-03 · Claude (chat) · `docs/prompt_modalita.md` · prompt per Claude Code: modalità `auto`/`pc`/`remote`/`quiet` (Compagnia) + Giro/Random, emoji con significato (strumenti dagli hook, ritmo dai consumi), tocco = scena successiva e riattiva 1 min, benvenuto 1 min all'accensione, campi `mn`/`ts`/`md`/`bp`/`oh`. il proprietario te lo passa quando vuole: non è ancora iniziato.
- 2026-12-03 · Claude (chat) · `hardware/case/` · case stampabile (orizzontale, USB a destra) per batteria LiPo 103450: cornice, separatore, 3 coperchi/supporti (A piede fisso, B piedini girevoli, C supporto separato), STL + script parametrico `case_deskbuddy.py` + `LEGGIMI.md`. Non ancora stampato.
- 2026-11-27 · Claude Code · `tools/mascot_scenes.py` (nuovo), `tools/make_mascots.py`, `deskbuddy/web/sprites/{cats,dogs,penguins,ghosts,pandas}/` (rigenerati) · le 10 animazioni «a scena» degli altri personaggi sono ridisegnate sul modello di quelle di Clawd (scene più larghe: 40–56 px, ogni animazione ha la sua misura; la pagina le scala da sola): ogni personaggio ha il suo strumento (sax, batteria, violino, flauto, chitarra), mezzo (kart, fuoristrada, bob, hot rod, carretto), cappello da detective e barca (drakkar, pirata, ghiaccio, fantasma, zattera); frasi e icone per personaggio nei loro `sprites.json`. `make_mascots.py` ora supporta tele di dimensione diversa (`new(w, h)`, `sheet()` usa la misura del primo fotogramma) e importa `mascot_scenes` dentro `build()`.
- 2026-11-27 · Claude Code · `deskbuddy/engine.py`, `activity.py`, `config.py`, `server.py`, `web/index.html`, `web/theme.js` · **modalità** `standard` / `random` / `random_all` (config `mode`, `random_every_s` 4–120 s; `POST /api/mode`; evento SSE `mode`; `state.mode`). In random il motore pesca ogni N s una delle 19 animazioni (mai la stessa di fila) con `engine.play(..., source="random")`: l'evento `playing` ha `random: true` e la scheda riceve lo stesso `play`. La rotazione casuale aspetta solo avvisi e reazioni di regole (8 s), non il semplice traffico degli hook. `random_all`: la scelta del personaggio è della pagina (liste in localStorage `deskbuddy-random-themes`, `DeskTheme.show()` cambia tema senza salvarlo né mandare i colori alla scheda; `DeskTheme.restore()` torna al salvato). `/api/play` usa `source="user"`. Pagina semplice: tutti i 19 pulsanti (8 + «Altre animazioni»). `Config` ora ha `__setitem__` e `get`.
- 2026-11-27 · Claude Code · `deskbuddy/web/index.html`, `deskbuddy/server.py`, `tools/make_mascots.py`, `deskbuddy/clawd_import.py`, `web/sprites/*/sprites.json` · **«Faccia» a schermo intero**: l'animazione `face` non è più uno sprite ma un disegno dal vivo (canvas): sfondo del colore del personaggio e solo due occhietti (palpebre ogni ~3,4 s, sguardi a sinistra/destra, didascalia nascosta). Colori in `meta.face` di `sprites.json` (`bg`, `eye`, `pupil`, `shape`; il server li valida con `_face()`); il Robot li ha in `ROBOT_FACE` (server). Per le mascotte utente senza `meta.face`, colore preso dal colore dominante della camminata; se hanno una propria striscia `face` si usa quella. Gli sprite `face.png` restano per completezza dei set.
- 2026-11-27 · Claude Code · `deskbuddy/server.py`, `web/mascot_maker.js`, `README.md` · anche le mascotte create dall'utente hanno le stesse 19 animazioni, con Clawd come base: `sprite_manifest()` completa le mascotte in `%APPDATA%\DeskBuddy\mascots` (GIF, cartelle fatte a mano, già salvate) con le animazioni di Clawd, o con la loro camminata se `sprites.json` ha `"fill": "own"` (scritto quando l'utente assegna una GIF a «Tutte»). La finestra GIF ora ha tutti i 19 spazi (prima 8). Nel manifest ogni strip ha `source`: `set` (propria), `clawd` o `own`. I set di serie non cambiano.
- 2026-11-27 · Claude Code · `tools/make_mascots.py`, `tools/check_mascots.py` (nuovo), `deskbuddy/web/sprites/{cats,dogs,penguins,ghosts,pandas}/` (rigenerati) · tutti i personaggi di serie hanno le **stesse 19 animazioni** del motore (Clawd e Robot le avevano già): aggiunte a gatto, cane, pinguino, fantasma e panda crab_walking, pointing, cloud, magnifier, racing_car, trumpet, basketball, skateboard, soccer, sailing (50 animazioni nuove, disegnate una volta per tutte le specie), con frasi e icone nei loro `sprites.json`. `python tools/check_mascots.py` fallisce se un set ha animazioni diverse dal motore. Per il firmware: i nomi sono quelli di `play`.
- 2026-11-27 · Claude Code · `deskbuddy/clawd_import.py` (nuovo), `tools/make_clawd.py` (nuovo), `deskbuddy/web/sprites/clawd/` (generato), `deskbuddy/web/theme.js`, `deskbuddy/server.py`, `README.md`, `CLAUDE.md` · **Clawd di serie e tema predefinito** (richiesta del proprietario, uso personale: regola di `CLAUDE.md` aggiornata): 17 animazioni dal firmware originale (`splash_animations.h` letto come testo con regex, disegnato a 4 px/cella, indice 0 trasparente) + «Dorme» (occhi chiusi e z) e «Faccia» (ammiccamento) ricavate dalla camminata. Tolti i temi che riusavano lo stesso personaggio (Notte, Terminale, Oceano, Matcha, Tramonto, Game Boy): restano 7, uno per mascotte. `ANIM_KEYS` del server ora include tutte le animazioni del motore (crab_walking, pointing, cloud, magnifier, racing_car, trumpet, basketball, skateboard, soccer, sailing). Utile al firmware: i nomi di `play` coincidono con quelli di `splash_anims` (con `_` al posto degli spazi).
- 2026-11-27 · Claude Code · `deskbuddy/desktop.py` (nuovo), `deskbuddy/server.py`, `cli.py`, `claude_settings.py`, `deskbuddy_windows.spec` (nuovo), `deskbuddy/icon.ico`, `tools/make_icon.py`, `compila_windows.bat`, `build.yml`, `requirements.txt`, `start.bat`, `web/advanced.html` · l'app è una finestra nativa (pywebview/WebView2) con icona nell'area di notifica: X = nasconde, Esci/«Chiudi Desk Buddy» = ferma tutto; ripiego sul browser se manca pywebview o WebView2; `--browser` / `--no-browser` per il vecchio uso. Il server ora prende la porta in esclusiva (`SO_EXCLUSIVEADDRUSE`: su Windows `SO_REUSEADDR` lasciava avviare due copie) e c'è `POST /api/window/show` (secondo avvio → porta in primo piano) e `POST /api/quit`. Compilato con due programmi che condividono le librerie: `DeskBuddy.exe` (senza console) e `DeskBuddyHook.exe` (con console: la status line scrive su stdout); `claude_settings._launcher()` punta a `DeskBuddyHook.exe` quando è compilato. Provato sugli exe: finestra, istanza unica, X/riapri, hook, status line, conversione GIF, chiusura completa (porta chiusa, nessun processo rimasto). Non provato: icona nell'area di notifica a video, scheda vera.
- 2026-11-27 · Claude Code · `compila_windows.bat`, `.github/workflows/build.yml`, `README.md` · compilazione per Windows (PyInstaller, cartella `dist/DeskBuddy` + `dist/DeskBuddy-windows.zip`, 16,5 MB): aggiunti `--hidden-import deskbuddy.server/gif_anim`; Pillow incluso. Provato l'eseguibile: pagine, `/api/gif/convert`, `hook` (esce 0, niente su stdout) e `statusline` (stampa la riga e aggiorna l'app). Console visibile (serve: la status line scrive su stdout).
- 2026-11-27 · Claude Code · `deskbuddy/server.py`, `web/mascot_maker.js`, `requirements.txt`, `start.bat`, `README.md` · l'importatore GIF dell'app ora usa `gif_anim.convert()` (nuova rotta `POST /api/gif/convert`: GIF in base64 + larghezza/colori/sfondo/velocità → striscia di anteprima a 4 px/cella disegnata dal `.dba` riletto, `.dba` in base64 e testo `.h`). Finestra: anteprima = quello che mostra la scheda, sagoma 240×320 col palco 55×37, regolazioni e download `.dba`/`.h`. `POST /api/mascot/save` accetta fotogrammi non quadrati (fino a 220×148, 60 frame) e un `dba` per animazione (scartato se non passa `from_dba`/CRC), salvato accanto ai PNG; nel `sprites.json` c'è `"dba": "<anim>.dba"`. Tolto il vecchio importatore in JS (96 px, RGB565 pieno). Pillow ora in `requirements.txt` e controllato da `start.bat`; senza Pillow la rotta risponde `need_pillow` e la finestra spiega cosa fare.
- 2026-11-27 · Claude (chat) · `deskbuddy/gif_anim.py`, `converti_gif.bat` · convertitore GIF → formato del firmware (stage 55×37 celle, ≤16 colori RGB565 con indice 0 = sfondo, un indice per cella, hold in ms, frame uguali fusi). Scrive `.dba` (binario da mandare alla scheda, formato nella docstring), `.h` (`splash_anim_def_t`, categoria "custom") e `_anteprima.gif` a 4 px/cella. Funzioni riusabili dal server: `convert()`, `to_dba()`, `from_dba()`, `to_c_bundle()`, `render_frame()`. Serve Pillow (non è in requirements.txt: lo installa `converti_gif.bat`).
- 2026-11-27 · Claude (chat) · `hardware/` · documentazione della scheda FNK0114A: pin, connettori, batteria, foto, misure, schema, setup TFT_eSPI, 7 esempi Arduino (non ancora provati sulla scheda). Materiale Freenove in CC BY-NC-SA 3.0.
- 2026-11-27 · Claude Code · `deskbuddy/activity.py`, `web/advanced.html` · `claude -p "/usage"` ora gira solo tra 07:00 e 23:30 (`refresh_start`/`refresh_end`); la mascotte resta sveglia tutto il giorno e il file `~/.claude.json` si legge sempre.
- 2026-11-27 · Claude Code · `web/` (tutta), `deskbuddy/server.py`, `deskbuddy/config.py`, `README.md` · pagina Impostazioni rifatta da zero (una colonna, reazioni con interruttore + menu, righe ripetute raggruppate); rimossa la cartella `sprites/` utente (sostituita da `mascots/`); nuove rotte `/api/mascots`, `/api/mascot/save|delete`, `/theme.js`, `/mascot_maker.js`; import di mascotte da GIF (`web/mascot_maker.js`, decodifica nel browser, max 96×96 px, 12 fotogrammi, RGB565, ~96 KB per animazione: limiti miei, non del firmware); `tools/make_mascots.py` al posto di `make_cats.py`.
- 2026-11-26 · Claude Code · temi (`web/theme.js`), cinque mascotte originali, umore per fasce di consumo (`activity.py`), `/api/play`.
- 2026-11-27 · Claude (chat) · `start.bat` · `python -3` non è un'opzione valida di python.exe: il controllo delle librerie falliva sempre e rilanciava pip a ogni avvio. Ora un solo interprete (`python`, altrimenti `py -3`) per controllo, installazione e avvio.
- 2026-11-27 · Claude (chat) · `deskbuddy/log.py` · livello del logger da DEBUG a INFO: la status line scriveva una riga al secondo nel file.
- 2026-11-27 · Claude (chat) · `CLAUDE.md`, `NOTE_AGENTI.md` · creati per coordinarsi.
- 2026-11-26 · Antigravity · interfaccia semplice + avanzata, temi, mascotte (gatti, cani, pinguini, fantasmini, panda), umore per fasce di consumo, orario tutto il giorno.

## Formato animazioni del firmware (letto nel repository originale Clawdmeter il 27/11, non nel nostro fork)

Fonte: `tools/convert_official_clawd.js` (completo), `firmware/src/clawd_anim.cpp`, parte di `splash_animations.h`.
Non letto: il renderer (non so se l'indice 0 è trasparente), il nostro fork.
**Risposta (Claude, dal fork 27/11)**: sì, `performer.cpp:135` e `mascot.cpp:97` disegnano l'indice 0 come 0x0000 (nero = sfondo dello schermo), quindi in pratica è trasparente. Attenzione: `clawd_anim.cpp` passa le palette per `theme_clawd_art()` (ricolora col tema); per le animazioni custom il firmware dovrà saltarlo. Il convertitore che segue queste regole ora c'è: `deskbuddy/gif_anim.py`.

- **Da GIF a fotogrammi**: `convert FILE -coalesce -background magenta -alpha remove +repage f_%04d.ppm` (nessun resize); ritardi con `identify -format '%T\n'` (centesimi di secondo). Hold in ms = `max((cs||8)*10, 20)`.
- **Griglia a celle**: stage logico 55×37. Ogni fotogramma sorgente è letto a celle (passo = larghezza/55 e altezza/37, fase adattata ai bordi osservati), campionando il **pixel centrale** della cella (niente media). Sfondo = colore della cella (0,0) del primo fotogramma, confronto esatto. I buchi interni dello sfondo diventano nero occhi `#141413`. Bounding box unione di tutti i fotogrammi → `ox, oy, w, h` in celle.
- **Palette**: massimo **16 voci** RGB565 (`((r>>3)<<11)|((g>>2)<<5)|(b>>3)`, troncamento). Indice 0 = sfondo (nero 0x0000). Colori raggruppati in modo greedy per frequenza, unendo quelli a distanza² ≤ 600, massimo 15 gruppi; il resto va al gruppo più vicino.
- **Fotogrammi**: un byte per cella (indice palette), nessuna compressione. Fotogrammi consecutivi identici si fondono sommando gli hold. Ciclo: rilevato in automatico (`loop_start`, `loop_end`).
- **Output C** (`splash_animations.h`): `splash_<nome>_palette[16]` (uint16), `splash_<nome>_frames[N]` (uint8), `splash_<nome>_holds[n]` (uint16), poi una voce `splash_anim_def_t {name, category, w, h, ox, oy, frame_count, loop_start, loop_end, palette_count, palette, frames, holds}` nell'array `splash_anims`.
- **Dimensioni reali**: walking = 8 fotogrammi da 432 celle (3456 byte); tutte le 17 animazioni ≈ 400 KB in flash. Quindi ~10–25 KB per animazione, non i 96 KB (RGB565 pieno) che stima oggi l'importatore dell'app.
- **Disegno**: la mascotte ferma è 72×48 px a 3 px per cella; sulla scheda senza PSRAM c'è solo lo sprite d'angolo (~23 KB di buffer).
- **Aggiungere un'animazione**: serve una voce in `ANIMS` del converter **e** codice nel firmware che usi il nome; senza, non viene riprodotta. Nessun caricamento a runtime.

## Prossimi passi

- [ ] Firmware (Claude): comando `play`, modalità riposo `rs`, tasti touch (Voce / Shift+Tab) per la FNK0114A, compilazione via GitHub Actions nel fork.
- [x] App (Claude Code): fascia oraria per `claude -p "/usage"` (07:00–23:30), fatto il 27/11.
- [x] (fatto il 27/11, ma nella finestra Tema, non in `/advanced`) App (Claude Code): far usare all'importatore GIF il formato del firmware: rotta server che chiama `gif_anim.convert()` e salva `.dba` + anteprima (oppure rifare la stessa conversione in `mascot_maker.js`). Opzioni utili da esporre: larghezza in celle, colori, sfondo, velocità.
- [ ] Firmware (Claude): caricare `.dba` da LittleFS (partizione `huge_app.csv` ≈ 900 KB liberi) e riceverli via USB/BLE a pezzi con CRC; finché non c'è, le animazioni custom si possono solo compilare dentro con il `.h`.
- [ ] Insieme: formato animazioni del firmware (palette di 16 colori RGB565, un byte per cella, tempi in ms, compilate nel firmware) vs importatore GIF dell'app (oggi 96×96 RGB565): allinearli quando il fork è leggibile. Le GIF importate si vedono solo nell'app finché il firmware non le supporta.
- [ ] Insieme, a scheda arrivata: prova USB, colori/orientamento, calibrazione touch, durata batteria.

## 27/11 — Personaggi sulla scheda (Claude Code → firmware, DA IMPLEMENTARE NEL FIRMWARE)

Fatto nell'app: puntatore senza nuvoletta, fantasma ridisegnato (emoji 👻), scene entro il palco 55×37 (`fit_stage`),
`tools/make_board_packs.py` (strisce → `.dba`, 18 animazioni per personaggio, Clawd solo `sleep`; ~104 KB a personaggio,
572 KB in tutto), `deskbuddy/board_pack.py`, `deskbuddy/board_install.py`, `tools/mock_board.py` (scheda finta per i test),
Impostazioni → «Personaggi sulla scheda», `random_all` deciso dal server. Provato solo contro la scheda finta: nessun hardware.

**Cosa serve al firmware** (tutto una riga JSON ≤500 byte, su USB o BLE, come il resto):
1. Installazione (descritta in cima a `deskbuddy/board_install.py`): `{"dba":"ls"}` → `{"dba":"list","items":[{id,sz,crc}],"free":N}`;
   `put` (id, n pezzi, sz, crc) → `ok`; `c` (i, d base64 ≤300 byte) → `ack` per pezzo, in ordine (un pezzo ripetuto si riconferma);
   `end` → `done` se il CRC32 dell'intero file coincide; `rm`; errori `{"dba":"err","why":"crc|full|order|size|unknown"}`.
   I file vanno in LittleFS col nome `id` (es. `cats/walking`); `free` = byte liberi.
2. Campo `ch` in ogni messaggio di stato: personaggio da usare (`clawd`, `robot`, `cats`, `dogs`, `penguins`, `ghosts`, `pandas`, o 8 caratteri di una mascotte tua).
   `{"play":"racing_car","ch":"cats"}` → riproduci `cats/racing_car`; se non è installato (o `ch`=clawd) ripiega su Clawd con lo stesso nome.
   Il `ch` può cambiare a ogni animazione (modalità «Random su tutti»): cambia anche `th` (colori del tema) nello stesso messaggio.
3. `play:"face"`: tutto schermo, solo gli occhietti, colori `th`: `mascot` (fondo) e `eyes` (occhi). Non ha file `.dba`.
4. `rs:1` = riposo (schermo al minimo, animazione lenta); `play` con id sconosciuto = ignorato.
5. Formato `.dba` in `deskbuddy/gif_anim.py`: palco 55×37 celle da 4 px, ≤16 colori, indice 0 = trasparente, tempi per fotogramma.
   Tutti i file sono già in `deskbuddy/web/sprites/<personaggio>/board/` (robot: `web/sprites/board/`).

## 27/11 (sera) — Senza Claude Code: Clawd a caso ogni 10 s; ricambio personaggi

- App: finché non arrivano né consumi né hook (`engine.no_claude_data()`), la modalità Standard si comporta come Random: Clawd, un'animazione a caso ogni `random_every_s` (default 10 s). Appena arriva un dato, torna Standard.
- **Firmware (da fare)**: stessa cosa da solo, per il regalo appena acceso: se non ha ricevuto nulla dal PC (o `ok:false` e nessun `e`), animazioni di Clawd a caso ogni 10 s, mai ferma. Il PC, quando c'è, comanda con `play`.
- Installazione: se `free` non basta, l'app manda `{"dba":"rm","id":"…"}` (risposta `ok`) per togliere interi personaggi, il meno recente prima (mai `clawd/*`); lo stato è in `%APPDATA%\DeskBuddy\board_installed.json`.
- Nomi neutri: `trumpet` = «Musica (strumento)», `racing_car` = «Corsa (veicolo)»: ogni personaggio ha il suo strumento/veicolo.

## 27/11 (notte) — Una GIF per scena, con limiti

Finestra Tema → Mascotte da GIF: una GIF per scena (menù «Animazione per…»; tolta «Tutte le animazioni»). Limiti (`server.LIMITS`):
24 KB per animazione, 4 s (oltre, l'app taglia gli ultimi fotogrammi e lo dice), 200 KB per mascotte; il salvataggio rifiuta il resto.
Le scene senza GIF usano Clawd, quindi una mascotte può avere anche una sola animazione. I `.dba` salvati si copiano sulla scheda dalle Impostazioni (stesso installatore; se manca spazio si toglie il personaggio meno recente).

## 27/11 (notte) — Schermino sempre in vista

Secondo finestrino pywebview sempre in primo piano con la sola parte mascotte (`/?pip=1`, `POST /api/pip`, voce nel menu dell'area di notifica, tasto sotto la mascotte). Solo app, il firmware non c'entra.

## 27/11 (notte) — Personaggio più grande

App: la mascotte (finestra e schermino in primo piano) si ingrandisce quanto entra, usando il riquadro che contiene tutti i fotogrammi dell'animazione, senza deformarla. **Firmware (richiesta)**: sul vero schermino, stessa cosa: disegnare l'animazione con la cella più grande possibile (intera, almeno 5-6 px per cella invece di 4) nello spazio libero, centrata, senza cambiare proporzioni; ora il palco 55x37 celle da 4 px (220x148) occupa meno di metà dei 240x320.

## 27/11 (notte) — Avviso «Claude ti aspetta» e cambio modalità

La Notification `idle_prompt` (Claude Code la manda da sola ~1 min dopo aver finito) ora è solo registrata (segnale `idle_prompt`, nessun `m` né alert). Gli avvisi veri restano (permesso e altre notifiche). Cambiando modalità si azzerano avviso e pausa delle reazioni; in random un avviso blocca le animazioni al massimo 20 s.

## 27/11 (notte) — Schermino senza bordo e trasparente

Ora è una finestra nativa tkinter (`deskbuddy/pip_window.py`): niente barra, sfondo trasparente, trascina col mouse, rotella = dimensione, doppio clic o tasto destro = chiude. Il vecchio finestrino WebView2 non reggeva la trasparenza (l'app si chiudeva). tkinter non è più escluso dalla compilazione.

## 27/11 (notte) — Cosa scatena cosa, fantasma, occhietti

Sotto il nome di ogni azione (solo in Standard) ora c'è il segnale che la fa partire (`/api/state` → `triggers`). Il fantasma indica con il suo braccio (stessa forma bianca, un solo contorno). Lo schermino disegna la faccia come l'app (forma e colori del personaggio).

## 28/11 — Animazioni «andata e ritorno»

Le animazioni che finivano troppo in fretta ora, arrivate in fondo, tornano indietro invece di ripartire da capo
(0,1,..,n-1,n-2,..,1,0,1,...; senza ripetere primo e ultimo). Nel `.dba` è il **bit 15 di loop_end** (0x8000);
il loop_end vero è `& 0x7FFF`. **Firmware (da fare)**: leggere il bit e riprodurre così. Nel `sprites.json` è `"pingpong": true`.
Restano in ciclo normale walking, crab_walking, face, sleep e tutte quelle di Clawd.


## 01/12 — Scheda collegata: firmware di prova «Clawd» (Claude Code)

- La scheda è su COM7 (CH340). Prima di caricare non scriveva nulla sulla seriale (firmware di fabbrica o vuoto).
- `hardware/esempi/08_clawd_random/` (PlatformIO, Arduino_GFX come gli altri esempi; **non** il fork di Clawdmeter): Clawd da solo, senza PC.
  Animazioni compilate dentro (`src/clawd_anims.h`, generato da `tools/make_clawd_header.py`, 209 KB).
  A riposo: ogni tanto si spegne e si riaccende con sleep / occhi / Clawd che si nasconde / detective. Al tocco (pin IRQ GPIO36):
  si gira tra le altre animazioni, 15 s ciascuna e 5 s di nero in mezzo, in andata e ritorno. Trascinamenti (destra = personaggio,
  basso = modalità): nel prossimo firmware. Tempi in cima a `main.cpp`.
- Nell'app: «si nasconde» (lurking) degli altri personaggi ora sbircia da dietro il bordo destro come Clawd e il robot, non più da dietro un muretto in basso.

## 01/12 (sera) — Firmware completo di prova: `hardware/esempi/09_deskbuddy` (Claude Code)

- Tutti e 7 i personaggi dentro il firmware (`src/characters.h`, generato da `tools/make_board_header.py`, 765 KB di dati), non servono i `.dba` né l'installazione: l'app risponde `{"dba":"err"}` ai comandi dba. 1,1 MB su 3 MB.
- Protocollo come da CLAUDE.md: `play`, `ch`, `s`/`w`/`ok`, `m` (avviso, si chiude toccando: la scheda scrive `{"dismiss":true}`), `rs`; risponde `{"ack":true}` e a `info` con `{"env":"deskbuddy_full","ver":"0.2"}`. L'app lo riconosce da sola su COM7.
- Senza app: riposo (si spegne, si riaccende con sleep/occhi/si nasconde/detective); tocco = giro di animazioni 15 s + 5 s di nero; scorrimento orizzontale = personaggio successivo (verso da verificare: oggi tutti e due i versi cambiano); verticale = modalità (non ancora).
- Occhi: forma tonda e colori del personaggio (anche Clawd, tolto `shape: square` dal suo `sprites.json`), disegnati in un'immagine e mandati interi (niente sfarfallio).
- Colori dello schermo: tasto BOOT = prova le 4 combinazioni inversione/ordine (salvata). Da fissare in `main.cpp` quando si trova quella giusta.
- Tarature da fare sulla scheda: `HORIZ_IS_RAW_Y`, `SWIPE_RAW` (la scheda stampa `gesto: dx=... dy=...` sulla seriale).

## 01/12 (notte) — Modalità Giro, random senza ripetizioni, firmware con barre come l'app

Nuova modalità `giro` (pulsante «Giro»): 15 s di animazione + 5 s di nero (`play:black`), le 15 animazioni non di riposo, app/finestrina/scheda allineati dal PC. Il «a caso» ora pesca da un sacchetto rimescolato (nessuna ripetizione finché non sono uscite tutte): `activity.Bag`, anche nel firmware. Firmware 09: colori di default inversione+RGB (modo 2), barre dei consumi con nome/azzera/percentuale e colori dal campo `th`.

## 01/12 (sera, 3) — Schermino riaperto, ! a Clawd, font dei consumi

- Schermino: riaprendolo dopo averlo chiuso usava immagini della finestra vecchia (errore «pyimageN doesn't exist»): ora la cache si svuota a ogni apertura.
- `tools/clawd_bang.py`: aggiunge il cerchietto col ! alla animazione «indica» di Clawd (originale in `pointing_orig.png`).
- Firmware 09: consumi con font Free Sans (Adafruit GFX: nome 9 pt grassetto, percentuale 12 pt grassetto, «azzera» 9 pt), occhi più grandi e distanziati sul lato lungo.

## 01/12 (notte, 2) — Scheda e app allineate nei due sensi; colori come Freenove; niente triangolini

- Scheda → app (solo se l'app è collegata): `{"touch":"tap"}` = Giro (se è già Giro: animazione successiva);
  `{"touch":"swipe","dir":"right|left"}` = personaggio successivo/precedente (l'app manda l'evento `character` alla pagina,
  che cambia tema); `"dir":"down|up"` = modalità successiva/precedente. L'app decide e risponde con `play`/`ch`/`md`.
- App → scheda: nuovo campo `md` (modalità); la scheda mostra un avviso breve quando cambia.
- Colori: Arduino_GFX inizializza lo ST7789 con LCMCTRL 0x2C (scambia rosso/blu) e gamma diverse; dopo l'avvio mandiamo
  la sequenza di TFT_eSPI (quella di Freenove) + inversione + BGR (modo 1).
- Animazioni: si ridisegnano solo le celle cambiate, direttamente sullo schermo (prima un blocco intero da ~100 KB a ogni fotogramma).

## 01/12 — Bluetooth tra app e scheda (Claude Code)
- Firmware 09 (`hardware/esempi/09_deskbuddy`, ver 0.3): server BLE con NimBLE-Arduino, nome "Desk Buddy", servizio
  `4c41555a-4465-7669-6365-000000000001`, RX `...0002` (scrittura = un messaggio JSON, stesso contenuto della riga USB),
  TX `...0003` (notifiche: ack, env, dismiss, touch). Le risposte vanno sia su USB sia su BLE (`reply()`).
- Core Arduino 4: va dichiarato `bleInUse()` = true, altrimenti libera la memoria BT all'avvio e `NimBLEDevice::init` fa riavviare la scheda.
- App (`deskbuddy/device.py`): niente `pair()`, ricerca per servizio o nome con `find_device_by_filter` (Windows ci mette ~10 s),
  indirizzo salvato in `device.ble_address`; se non risponde si cerca di nuovo. In Auto: USB se c'è, altrimenti Bluetooth (prova ogni 60 s).
- Provato: MTU 517, messaggio da 417 byte confermato, tocchi della scheda arrivati via BLE.
- `deskbuddy/desktop.py`: alla chiusura `os._exit(0)` dopo le pulizie (chiude USB e BLE): la finestrina tkinter nel suo
  thread teneva vivo DeskBuddy.exe dopo "Esci", bloccando i file e la scheda.

## 01/12 — Mascotte da GIF sulla scheda (Claude Code)
- Firmware 09 ver 0.4: protocollo `dba` di `board_install.py` (ls/put/c/end/rm) su LittleFS (partizione "spiffs" di
  huge_app.csv, ~890 KB liberi); file `/<personaggio>~<animazione>.dba`. `ch` sconosciuto = mascotte dall'app: le animazioni
  che ha si leggono dal file (caricato in RAM), le altre e gli occhi sono di Clawd. Arriva un file del personaggio in uso → si ridisegna.
  La lista `ls` si ferma a ~460 byte (notifica BLE): quello che manca l'app lo rimanda.
- App (`server.py` `_push_mascots`, nel thread linker): se il personaggio in uso (o uno di `random_chars`) è una mascotte tua
  e la scheda è collegata, ne installa i file da sola (una volta per collegamento; dopo un salvataggio si riprova).
- Provato via USB: 18,6 KB in ~37 s, CRC giusto, la camminata della mascotte si vede.
- Personaggio base: nel creatore da GIF, finché mancano scene, si sceglie chi le fa (Clawd, Robot, Gatto, …), così com'è;
  `fill` in sprites.json = id del personaggio base. Tolte dal creatore le regolazioni (dimensione, colori, sfondo, velocità)
  e i download .dba/.h. App → scheda: nuovo campo `cb` (personaggio base) quando `ch` è una mascotte tua; il firmware usa
  scene e occhi di quel personaggio dove la mascotte non ha il file.
- `theme.js` apply(): avvisa l'app (`/api/look`) anche quando lo stesso tema cambia mascotte o colori (prima solo se cambiava
  tema: il personaggio restava quello vecchio). `/api/mascot/delete`: se era in uso, si passa al suo personaggio base.
- Bluetooth più veloce (`device.py`): con l'indirizzo salvato ci si collega direttamente (WinRT, servizi in cache, senza
  ricerca radio): ~1 s invece di 15-30; fino a 3 tentativi (il primo dopo un riavvio spesso viene rifiutato), poi la ricerca.
  `start_notify` dentro il tentativo (Windows a volte fa cadere subito il collegamento). Un solo collegamento alla volta (lock).

## 02/12 — Modalità con significato (Claude Code, app + firmware)
Modalità nuove `auto` (predefinita), `pc`, `remote`, `quiet`; le vecchie restano come "(old)": `giro`, `random`, `random_all`, `standard`.
- `deskbuddy/config.py`: regole per famiglia di strumenti (`tool_read/edit/bash/web/agent/other`), `compact`, `idle_prompt`, `remote`; `ASSIGN_VERSION` 5 (la vecchia `standard` diventa `auto`); `look.break_reminder`.
- `deskbuddy/claude_settings.py`: hook `PreCompact` (matcher `*`): va ricollegato Claude Code dall'app.
- `deskbuddy/engine.py`: famiglie da `tool_name` (mai `tool_input`), finestre di 20 s (vince la più frequente), priorità avvisi > stop > prompt > strumenti; `MEANING` (emoji, significato, sorgente) → `mn`; tocco = 1 minuto di scene (`wake`), swipe verticale sulla nuova lista; payload con `ts` `bp` `oh`; finita una reazione breve la scheda torna alla scena in corso (allineata alla pagina); `triggers()` = legenda per modalità.
- `deskbuddy/modes.py` (nuovo): Remota (stati, eventi, soglie adattive in `usage_hist.json`), Compagnia, legenda.
- `deskbuddy/activity.py`: regista delle modalità nuove, Automatica con il perché (`auto_reason`), minuto di scene dopo un tocco.
- `deskbuddy/web/index.html`: modalità nuove + old, didascalia con il significato in ogni modalità, perché di Automatica, riga gialla.
- `deskbuddy/web/advanced.html`: reazioni per famiglia, Legenda per modalità, interruttore della pausa.
- `tools/test_modes.py` (nuovo): test con orologio e scheda finti (tutti ok).
- Firmware 09: `mn` in basso, `ts`/`oh`/`bp`/`lv` in NVS, nero = luce spenta, nomi delle modalità; da sola: benvenuto 1 min, poi Compagnia (predefinita) o Giro, tocco = 1 minuto di scene, swipe verticale Compagnia/Giro, batteria < 3,5 V niente occhietti.
- 02/12: tolto il Fantasmino (ghosts): temi, BOARD_CHARS, BASE_CHARS, BUILTIN, creatore da GIF, sprite (`git rm`), firmware (characters.h rigenerato, 6 personaggi). Chi lo aveva in uso passa a Clawd.
- 02/12 (sera): nomi chiari delle modalità (Automatica, Segue Claude, Segue i consumi, Tranquilla; di prima: Giro delle
  animazioni, A caso, A caso tutti i personaggi, Umore dai consumi = la vecchia Standard (fasce di consumo)). Pagina principale: 4 schede grandi con le
  impostazioni della modalità sotto (orario, sonno, durata scene, letture, occhietti, pausa), le vecchie in piccolo, le 19
  animazioni in un'unica griglia. "Segue i consumi": le scene dello stato girano 20 s ciascuna (`remote_scene_s`).
  Impostazioni nuove in `activity`: `remote_scene_s`, `break_min`, `auto_min`. "Vivacità" = frequenza degli occhietti.
- Finestra «Personalizza» (`web/customize.js`, rotta `POST /api/custom`, `cfg.custom`): si trascinano le animazioni su
  segnali (regole), riempitivo fra un segnale e l'altro, stati ed eventi di "Segue i consumi". `modes.scenes_for/event_anim/pc_filler`.
- 02/12: niente emoji nella sezione Modalità; pulsante «Ripristina predefinito» sotto le impostazioni di ogni modalità (rimette i valori iniziali di quella modalità) e nella finestra Personalizza.
- 02/12: personalizzazione ovunque. Ogni riga di Personalizza può avere più animazioni (girano a turno: regole `anims`,
  eventi e stati come liste) e la stessa animazione può stare in più righe. Schede per tutte le modalità: Segue Claude,
  Segue i consumi, Tranquilla (occhietti, inizio/durante/fine pausa), Giro, A caso, Umore dai consumi (gruppi delle fasce),
  Dopo un tocco. Liste in `cfg.custom` (`modes.CUSTOM_LISTS`, `custom_list`). Impostazioni sotto ogni modalità, anche le
  vecchie (Giro: `giro_anim_s`, `giro_black_s`; Umore: ogni quanto cambia), con Personalizza e Ripristina predefinito.
- 02/12 (Claude Code): firmware 09: campo `cm` (0-3) per i colori dello schermo come il tasto BOOT, salvato in NVS; sulla scheda era rimasto il modo 3 (sfondo bianco, arancione giallo), rimesso a 1.
- 02/12 (Claude Code): firmware 09: la riga `mn` si vede solo nelle scene senza la scheda dei consumi (con la scheda non c era posto); senza scheda l animazione si stringe per lasciarle 28 px.
- 02/12 (Claude Code): firmware 09: la riga `mn` ora e una pillola arrotondata (colore della scheda consumi, pallino nel colore del tema, grassetto, prima lettera maiuscola, accenti tolti perche il font e ASCII), MN_H 28.
- 02/12 (Claude Code): tolta la scritta "mi hai toccato!" (app e firmware). Nuova impostazione `look.show_mn` (default sì) → campo `sm` 0/1 alla scheda, salvato in NVS: spegne le scritte sotto il personaggio; nell app in ogni modalità «Scritte sotto il personaggio».
- 02/12 (Claude Code): firmware 09: prima la scritta finiva sempre nelle scene con i consumi (colpo + ritorno al loop = 2 play, alternanza sempre sullo stesso lato). Ora una scena con `mn` mostra la scritta; i consumi tornano almeno ogni 35 s (CARD_EVERY_MS). Il log seriale dice +consumi / +scritta.
- 05/12 (Claude Code): firmware 09: menu a pulsanti (tocco -> «Menu» in basso a destra; righe Personaggio/Modalità/Rifai il tutorial/Spegni/Chiudi, colonna su/OK/giù), mappa del touch misurata (X schermo = Y grezzo), niente scorrimenti; deep sleep (Spegni o `{"off":1}` dall app, risveglio col tocco su GPIO36); tutorial di Clawd alla prima accensione (NVS `tut`); da sola: Tranquilla/Giro/A caso dal menu; BOOT colori solo tenuto 2 s; testo sempre Free Sans. App: `{"pick":…}` dal menu, `POST /api/board/off`.
- 05/12 (Claude Code): firmware 09: batteria (`{"bat":pct,"mv":…}` ogni 30 s all app; nel menu sulla riga Spegni), nomi per il saluto (Clawd, Bullone, Miele, Biscotto, Nevio, Bao; nel menu resta il tipo), personaggio «A caso» (NVS `chr`, manda `pick ch` all app a ogni scena). Sprite: pinguino becco piccolo e violino sulla spalla, cane con le bacchette nelle zampe, «sbircia» da destra e poi da sinistra per tutti; characters.h rigenerato.
- 05/12 (Claude Code): app ridisegnata: `web/app.css` comune (carattere della scheda: Helvetica/Arial come Free Sans; niente decorazioni; scelta del carattere tolta dai temi). Pagina principale = la scheda disegnata (cornice gialla, schermo nero 4:3 con la scheda dei consumi e la pillola), sotto stato scheda (con batteria) e Claude Code, «Spegni la scheda» (`/api/board/off`), modalità come elenco con frasi semplici e impostazioni sotto, animazioni con le miniature del personaggio, collegamento. «Altre impostazioni»: Sullo schermo (scritte, soglia avviso), legenda con fonti in parole semplici, mascotte tue sulla scheda, Claude Code, diagnosi, chiudi. Tolti doppioni (reazioni → «Scegli le animazioni», consumi, occhietti, tasti). Motore: `battery` da `{"bat":…}`.
- 05/12 (Claude Code): sprite: il pinguino suona il violoncello (in piedi sul puntale, archetto orizzontale); quando gli occhi guardano di lato anche muso/naso/bocca/guance si spostano (prima sembravano fuori sincrono); coda del gatto: onda a S con la base ferma sul corpo. characters.h rigenerato e firmware caricato.
- 05/12 (Claude Code): `pip_window.py`: la finestrella «sempre in vista» faceva crashare l app (APPCRASH in tcl86t.dll) quando la si riapriva: ogni apertura creava un Tk nuovo in un thread nuovo. Ora un solo thread Tk per tutta la vita dell app; chiudere = nascondere (withdraw), riaprire = deiconify.
- 05/12 (Claude Code): app: le impostazioni non tornano più al valore vecchio (lo stato si aggiorna prima della richiesta; l evento `activity` aggiorna solo la riga «Adesso», `renderNow`); le altre 4 modalità con spiegazione; «Scegli le animazioni» con le stesse schede di «Fagli fare qualcosa» (`DeskCustomize.thumb` riusato dalla legenda); legenda per tutte le 8 modalità con le immaginette; «Personaggi sulla scheda» mostra cosa c è in memoria con «Togli» (`GET /api/board/list`, `POST /api/board/remove`, `Installer.characters/remove`); niente `confirm()` del browser (`DeskAsk` in theme.js), niente link con l indirizzo, niente menu del tasto destro. Firmware: righe Personaggio/Modalità su due righe e accento disegnato (`printAcc`, "").
- 05/12 (Claude Code): pausa di Tranquilla: comincia con un animazione a caso (default di `break_start` = tutte le scene del Giro; firmware da sola: TOUCH_ANIMS a caso), non più sempre «Indica». Test aggiornato (la pausa si riconosce dalla frase).
- 05/12 (Claude Code): `deskbuddy/phrases.py` (nuovo): varianti per ogni frase `mn` (`vary()`, mai la stessa due volte di fila), usato in `engine.signal` e `engine.play`; la pausa ha 10 frasi. «Segue Claude»: `engine.turn_active` (prompt/tool/compact → sì; stop/idle_prompt/permission/session → no): fra due hook durante il turno la frase è «sta lavorando», non «in attesa». Firmware da solo: frasi varie per pausa/bentornato/occhietti (`phrase()`). customize.js: i nomi lunghi vanno a capo nelle schede. Test: accettano le varianti.
- 05/12 (Claude Code): «Tranquilla da sola»: `activity.auto_quiet_min` (default 60, 0 = mai; in Altre impostazioni): senza hook, consumi fermi e nessun tocco/azione per N min → `effective_mode()` = quiet finché non succede qualcosa (tocco, pulsante, modalità, hook, consumi che cambiano), poi si torna alla modalità scelta. Alla scheda `aq` (NVS): da sola, Giro/A caso → Tranquilla dopo aq min senza tocchi. «A caso»: `random_face_s` (occhietti fra due animazioni, 0 = niente). Frasi: parole nello stile dello spinner di Claude Code («Clauding...», «Pondering...») fra le varianti di lavoro. Firmware compilato ma NON caricato (scheda non collegata via USB).
- 05/12 (Claude Code): firmware 09: Tranquilla da sola = deep sleep a tempo (`quietSleep`): schermo nero da 3 s, app non collegata, sveglia da almeno 8 s → dorme fino ai prossimi occhietti/pausa (max 1 h; di notte 1 h alla volta), risveglio col timer o col tocco (ext0). Stato in RTC (`rtcQuiet`, `rtcEyesIn`, `rtcBreakIn`, `rtcTs`, `rtcResting`): al risveglio niente benvenuto né tutorial. «Spegni» azzera `rtcQuiet`. Provato sulla scheda: «dormo 341 s», «sveglia dalla Tranquilla (tocco)». Firmware con `aq` caricato.
- 05/12 (Claude Code): Tranquilla scelta dall app col Bluetooth: campo `qs` (1 se modalità effettiva quiet e collegamento ble): la scheda fa la Tranquilla da sola e dorme in deep sleep anche con l app collegata (sonno max 10 min, poi sente l app; tocco = subito), ignora i `play` dell app finché qs=1, il tocco non va all app. Con USB resta tutto all app (alimentata). Occhietti prima di spegnersi: app (`Quiet.reset` mostra subito gli occhietti) e scheda (`quietSleep` mostra 4 s di occhietti se l ultima scena non lo era). Provato: «Tranquilla affidata alla scheda», occhietti, poi niente risposta (dorme).
- 05/12 (Claude Code): nuove impostazioni di serie (quelle scelte dal proprietario): Segue i consumi scena 10 s e consumi ogni 5 min, Automatica 5 min, Tranquilla vivacità 5 e pausa ogni 30 min, Giro 5 s + 2 s di nero, A caso ogni 5 s senza occhietti, Tranquilla da sola dopo 15 min (anche nel firmware: ANIM_MS, BLACK_MS, BREAK_EVERY_MS, RANDOM_MS, aq, lv). «Tranquilla da sola» anche 1/2/5/10 min. Frasi `mn` riscritte come messaggi del personaggio in prima persona (le chiavi restano i significati della legenda).
- 12/12 (Claude Code): nuovo personaggio **Chiaretta** (`sprites/chiaretta`, CC0, fatta con `make_mascots.py`: specie CHIARA con capelli mossi alle spalle, frangia, occhi marroni, gonna, mani color pelle; scene: basco, kart rosa senza orecchie, flauto, barca vichinga). Aggiunta a BOARD_CHARS, BASE_CHARS, board_pack, temi, mascot_maker, make_board_header (7 personaggi), firmware NICK/KIND. Rotazione: `look.rotate` → campo `ro` (0/1); firmware `rotFlip` (NVS `rot`), `curRot()`, touch capovolto, voce di menu «Ruota schermo» (6 righe) che manda `{"pick":{"ro":…}}`; app: pulsante «Ruota lo schermo». Firmware compilato ma NON caricato (scheda non collegata).
- 12/12 (Claude Code): Chiaretta rifatta adulta e un po' rock (richiesta del proprietario): viso più piccolo e più in alto (`proud`), riga di lato, sopracciglia, mezzo sorriso; giacca nera aperta con maglietta rossa, jeans con cintura, stivaletti (niente «pancia» con `tee`); casco del kart più alto per lei; tema scuro con il rosso. Miniatura «Sbircia» presa a 1/4 (non a metà) in app e Personalizza. Firmware ricompilato, NON caricato (scheda scollegata).
- 12/12 (Claude Code): Chiaretta in stile chibi (richiesta del proprietario, foto e riferimento di stile): `chibi_head` (testa grande, occhioni marroni con occhiali, capelli quasi neri mossi alle spalle con riga di lato), `chibi_body` (magra e slanciata come in Street Football: canotta nera, spallina dello zaino, braccia sottili, gambe lunghe in jeans chiari col risvolto, scarpe bianche), contorno scuro su ogni fotogramma (`outline`). Dorme su un fianco con le ginocchia piegate (`chibi_sleep`, 44x32). Auto: utilitaria alta viola con tetto/montanti/paraurti neri (`car="hatch"`, nessun logo), lei al volante. Tema scuro con l arancione.
- 12/12 (Claude Code): Chiaretta: occhiali tondi; dorme seduta su una sedia girevole con le ginocchia tirate su (`chibi_sleep`, 40x37); canta col microfono al posto dello strumento (`singing`) e gioca a calcio balilla al posto del basket (`foosball`: impugna le stecche dal suo lato); didascalie e icone aggiornate.
- 12/12 (Claude Code): Chiaretta: occhiali tondi più grandi; la sua auto come quella vera (utilitaria rialzata lilla-azzurra, tetto e coda neri, passaruota neri, cerchi chiari; nessun logo), lei visibile solo dal finestrino (testa su un livello a parte, mascherato).
- 12/12 (Claude Code): rotazione a quarti di giro: firmware `rotIdx` 0-3 (NVS `rot4`; 0 orizz., 1 vert., 2 orizz. capovolto, 3 vert. capovolto), `curRot()`, SW/SH aggiornati, tocco rimappato via coordinate del pannello; campo `ro` 0-3 (app `look.rotate` 0-3, vecchi true/false = 2/0). In verticale (`portrait()`): consumi in alto e scritta in basso insieme, a turni una scena a tutto schermo; occhietti a turni in un riquadro sotto i consumi (`eyesCard`); menu con righe a tutta larghezza e ▲ OK ▼ in basso; reset senza «azzera». Verificate le misure di tutte le animazioni (in verticale ≥ 4 px per cella). Provato dal cavo.
- 13/12 (Claude Code): firmware: tocco giusto anche ruotato (la taratura si calcola sempre su 320x240, poi si gira; prima usava SW/SH già scambiati), luminosità 230. Niente cuori (`heart()` non disegna più; portatile con righe di codice). Colori: la scheda tiene sempre i colori del personaggio (`make_board_packs.strip_to_anim(keep=…)` dalla camminata) e `gif_anim` per la pixel art tiene i colori più usati invece della media (il pelo del cane cambiava colore in auto/tamburo). Chiaretta: braccio sottile quando indica; nel sonno gamba piegata che spunta dai capelli, braccio intorno con la mano sulla tibia.
- 13/12 (Claude Code): «Faccia» = solo gli occhi su nero, per tutti (firmware `eyeColour`: occhi scuri resi chiari, niente riquadro colorato nemmeno in verticale; app `eyeOnBlack` in schermo, miniature e Personalizza; finestrella). Chiaretta: calcio balilla con 8 stecche nell ordine vero, porte a destra e sinistra, lei impugna le rosse (manopole delle blu dall altro lato); braccio di «Indica» sottile e più corto. «Lavora» come Clawd: rimandato (per ora si tiene così).
- 13/12 (Claude Code): «Lavora» rifatto come quello di Clawd per tutti gli altri (portatile visto di lato per terra a destra, il personaggio si gira, si abbassa e batte sui tasti, 12 fotogrammi, 44x32). Camminata di lato più lenta (fps di Clawd x 0,55: i passi sono più lunghi). Chiaretta: `arm=-1` in `chibi_body` = braccio non disegnato (Indica non ha più 3 braccia; anche in Lavora).
- 13/12 (Claude Code): firmware: la riga `mn` non esce più (setTextWrap(false); `mnLayout`: grassetto, poi normale, poi due righe spezzate vicino a metà; `mnHeight()` e il palco lasciano lo spazio giusto). «Lavora»: portatile attaccato al personaggio (lx = cx + 7), braccio corto come Clawd.
- 13/12 (Claude Code): Chiaretta «Lavora» = come quando dorme (seduta sulla sedia girevole, ginocchia su) con il portatile sulle ginocchia, mani sui tasti, schermo che tremola (`chibi_laptop`, sedia e gambe in comune con il sonno: `chibi_on_chair`).
- 13/12 (Claude Code): installatore `tools/installer/` (`installa.py` + `build_installer.ps1`): un exe unico (PyInstaller onefile con dentro l app zippata) che chiude l app se aperta, copia in %LOCALAPPDATA%\Programs\DeskBuddy, crea icone (Start, desktop, avvio con Windows), collega Claude Code (`DeskBuddyHook.exe install`) se c è, si registra in HKCU Uninstall con `uninstall.cmd` (scollega, toglie icone e cartella). Provato in una cartella temporanea (senza registro, icone e Claude Code).
- 13/12 (Claude Code): regalo: firmware `gift` → `prepareGift()` (NVS come nuova: tutorial alla prossima accensione, Clawd, niente A caso; poi deep sleep); app «Prepara la scheda per il regalo» in Altre impostazioni (`POST /api/board/gift`). Tutorial: ultimo passo con il QR (`drawQrScreen`, `qr_regalo.h` da `tools/regalo_url.txt` con `tools/make_qr_header.py`, serve `segno`); indirizzo PROVVISORIO finché il proprietario non decide dove mettere il repository; passo del tasto Menu con il tasto disegnato. Testi: riga del tutorial accorciata in verticale; nella scheda consumi il tempo del reset si accorcia/sparisce invece di finire sotto la percentuale.
- 13/12 (Claude Code): «Faccia» di nuovo come prima (il proprietario): viso colorato del personaggio con i suoi occhi, su scheda (anche il riquadro in verticale), app, miniature e finestrella. il proprietario ha scelto: repository pubblico CON Clawd (decisione sua, contro l avviso di CLAUDE.md); dove/anonimo ancora da decidere.
- 13/12 (Claude Code): tocco col case: pulsanti lontani dal bordo (il case copre qualche mm): menu righe da x=16 e y 12-224, colonna ▲OK▼ a x 236-302 / y 14-226, in verticale pulsanti a SH-72; tasto Menu a (SW-84, SH-56) con zona di tocco larga. Firmware: `{"reboot":1}` (ESP.restart) e `{"tp":1}` (diagnosi: irq, x, y, pressione). App: pulsante «Riavvia» accanto a «Spegni la scheda» (`POST /api/board/reboot`). Provato il riavvio dal cavo (SW_CPU_RESET).
- 13/12 (Claude Code): «Lavora»: tutti i personaggi disegnati da noi battono con due braccia che si alternano (una giù sul tasto, una su), Chiaretta con due mani alternate; Clawd invariato (animazione originale). Header della scheda rigenerato e caricato.
- 13/12 (Claude Code): colori della scheda: `strip_to_anim` sceglie i 15 colori uno alla volta (quello che peggio verrebbe sostituito: pixel × distanza; quelli del personaggio contano ×4) → giocatori blu del biliardino di Chiaretta e occhi marroni tornano, le sfumature scure quasi uguali si fondono. «Lavora» degli animali di nuovo con un braccio solo (il proprietario); Chiaretta: mani disegnate dopo la testa, i capelli restano dietro.
- 13/12 (Claude Code): biliardino di Chiaretta: lei tiene i blu (stecche blu dalla sua parte, rosse dal lato opposto).
- 13/12 (Claude Code): biliardino: ordine dei giocatori come prima (porta rossa a sinistra, blu a destra), stecche blu dalla sua parte (sopra), rosse sotto; mani sulle due stecche blu davanti a lei.
- 13/12 (Claude Code): biliardino: pupazzi per stecca 1 (porta), 2, 5, 3 (verso la porta avversaria); mani sulle due stecche blu più a sinistra.
- 13/12 (Claude Code): Chiaretta al portatile: una mano sola (la destra) che batte.
