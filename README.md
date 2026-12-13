# Desk Buddy

> **Benvenuta!** Questo è tutto quello che serve per il tuo Desk Buddy: l'app per il PC, il firmware della schedina
> e tutto il codice, così puoi cambiarlo come vuoi (anche facendotelo modificare dal tuo Claude Code: apri questa
> cartella con `claude` e chiedigli quello che vuoi; le regole del progetto sono in `CLAUDE.md`).
>
> **Per cominciare**
> 1. Scarica **[`scarica/Installa Desk Buddy.exe`](scarica/)** e aprilo (Windows potrebbe avvisarti che non è firmato:
>    «Ulteriori informazioni» → «Esegui comunque»). Installa l'app, la collega a Claude Code e la fa partire con Windows;
>    si disinstalla da «Impostazioni → App installate».
> 2. Collega la schedina al PC con il cavo USB (o accendila vicino al PC: va anche in Bluetooth). L'app la trova da sola.
> 3. Dall'app scegli personaggio, modalità, orientamento, colori…
>
> **Il firmware** (se mai servisse ricaricarlo): `scarica/deskbuddy-firmware.bin`, da scrivere all'indirizzo `0x0`,
> per esempio dal browser con <https://espressif.github.io/esptool-js/> (Chrome o Edge, cavo USB, 115200 → «Connect»,
> indirizzo `0x0`, «Program»). Il codice del firmware è in `hardware/esempi/09_deskbuddy` (PlatformIO:
> `pio run -t upload`). La scheda è una Freenove ESP32 Display 2,4" (FNK0114A): pin, batteria e misure in `hardware/README.md`;
> il case stampato in 3D in `hardware/case/`.

Un piccolo schermo da scrivania che segue Claude Code: quanto hai usato della sessione e della settimana, e una mascotte che reagisce a quello che succede (un prompt, un turno finito, una richiesta di permesso).

Questo repository contiene **l'app per il computer**. Il firmware della scheda è un fork di [Clawdmeter](https://github.com/HermannBjorgvin/Clawdmeter) con il supporto per la Freenove ESP32 Display 2,4" (FNK0114A).

L'app funziona anche **senza la scheda**: mostra uno schermo virtuale con quello che la scheda riceverebbe.

## Cosa fa

- **Pagina semplice**: i due consumi in grande, la mascotte, otto pulsanti per farle fare qualcosa, il collegamento della scheda. Tutto il resto è in *Impostazioni* (link in fondo).
- **Temi**: pulsante 🎨 *Tema*. Sei temi di serie, uno per personaggio (**Clawd** è il predefinito), più quelli che crei tu (colori, mascotte, tinta, carattere, decorazione), condivisibili con un codice. Una **mascotte** cambia tutto: disegno, nome, frasi e icone (Clawd, Robot, Gatto, Cagnolino, Pinguino, Panda, e le tue).
- **Mascotte da GIF**: in *Tema → Crea il tuo → ＋ Mascotte da GIF* importi una o più GIF animate. L'app le ritaglia e le adatta ai limiti dello schermo della scheda (vedi sotto).
- **Umore dai consumi**: quando non arrivano hook la mascotte scorre un gruppo di animazioni scelto da quanto hai consumato: cinque fasce (Fresco, Di buon umore, Al lavoro, Sotto sforzo, Quasi al limite). Gli hook hanno sempre la precedenza.
- **Impostazioni**: poche righe, ognuna con un interruttore e un menu: cosa fa la mascotte per ogni evento, ogni quanto aggiornare i consumi, vivacità e tasti della scheda, collegamento con Claude Code e un controllo se qualcosa non va.

## Privacy

Desk Buddy usa solo funzioni **documentate** di Claude Code:

- gli **hook** (`UserPromptSubmit`, `Stop`, `PreToolUse`, `Notification`, `SessionStart`), per sapere *quando* succede qualcosa;
- la **status line**, a cui Claude Code passa i limiti di utilizzo (`rate_limits`).

Per l'**Attività** legge da `~/.claude.json` solo la chiave `cachedUsageUtilization`, dove Claude Code salva da sé i consumi dell'account, e per tenerla aggiornata lancia ogni tanto `claude -p "/usage"` in una cartella vuota. Questa chiave non è documentata da Anthropic e potrebbe cambiare: se succede, la sezione Attività lo segnala.

Non legge mai le credenziali di Claude Code e **non legge né inoltra il testo dei prompt**. Dagli hook prende solo nome dell'evento, cartella, nome dello strumento e testo della notifica. Tutto resta sul tuo computer: dentro l'app c'è una porta interna, raggiungibile solo da questo PC (`127.0.0.1`), che serve alla finestra e agli hook per parlare con l'app; chiudendo l'app sparisce.

## Requisiti

- Windows 10 o 11 (funziona anche su Mac e Linux).
- **Claude Code installato e con il login fatto** su questo PC, con lo stesso account che usi altrove. Serve anche se lavori soprattutto su un server remoto: è da qui che si leggono i consumi dell'account.
- L'app deve restare aperta (va bene ridotta a icona).

## Avvio rapido (Windows)

**Con l'eseguibile (non serve Python):** scarica `DeskBuddy-windows.zip` dalle [Release](../../releases), oppure crealo tu con `compila_windows.bat` (finisce in `dist\DeskBuddy-windows.zip`). Estrailo in una cartella che non sposterai (per esempio `Documenti\DeskBuddy`) e fai doppio clic su `DeskBuddy.exe`: si apre **una finestra dell'app** (niente browser, niente finestra nera) e compare l'icona in basso vicino all'orologio. Dentro ci sono già USB, Bluetooth e importazione GIF. L'unica cosa che resta fuori è il comando `claude` di Claude Code, che deve essere installato e con il login fatto. Windows potrebbe avvisarti che l'app non è firmata: «Ulteriori informazioni» → «Esegui comunque».

- **Chiudere**: la X nasconde la finestra e Desk Buddy resta attivo vicino all'orologio (serve, perché gli hook lo chiamano). Per chiuderlo del tutto: tasto destro sull'icona → **Esci**, oppure *Impostazioni → Chiudi Desk Buddy*. Chiudendolo si ferma tutto.
- **Riaprire**: doppio clic sull'icona, o un nuovo avvio di `DeskBuddy.exe` (non ne apre mai due).
- **Due programmi nella cartella**: `DeskBuddy.exe` è l'app; `DeskBuddyHook.exe` lo usa solo Claude Code per gli hook e la status line (deve avere la console, perché Claude Code legge quello che scrive).
- Serve il runtime **WebView2** (c'è già in Windows 11 e nella maggior parte dei Windows 10). Se manca, l'app si apre nel browser.

**Con Python (3.10 o più recente):** scarica il repository e fai doppio clic su `start.bat` (apre la stessa finestra; se `pywebview` non è installato usa il browser su http://127.0.0.1:47321). Dalla riga di comando: `--browser` per il browser, `--no-browser` per avviare solo il programma.

Poi:

1. Apri **Impostazioni → Claude Code → Collega**. Prima di modificare `~/.claude/settings.json` l'app ne salva una copia lì accanto.
2. **Riapri Claude Code.** Dal primo prompt la mascotte reagisce, e i consumi arrivano appena Claude Code aggiorna la sua status line.
3. Per provare una reazione senza Claude Code, scegli un'animazione nel menu della riga in *Impostazioni → Reazioni*: parte subito.

Se avevi già una status line tua, continua a funzionare: Desk Buddy la esegue e mostra il suo testo. **Scollega** rimette `settings.json` com'era.

> L'app deve restare aperta mentre usi Claude Code. Se è chiusa, gli hook non fanno niente e Claude Code funziona normalmente.

## I segnali

| Segnale | Da dove arriva |
|---|---|
| Prompt inviato | hook `UserPromptSubmit` |
| Claude ha finito il turno | hook `Stop` |
| Claude usa uno strumento | hook `PreToolUse` (spento di default) |
| Richiesta di permesso / Altra notifica | hook `Notification` |
| Sessione avviata | hook `SessionStart` |
| Sessione oltre la soglia | `rate_limits.five_hour` dalla status line |
| Finestra di 5 ore azzerata | due letture della status line |
| Uso intenso | velocità con cui sale la sessione |
| Nessuna attività | timer dell'app |
| Appuntamento settimanale | orario (di default venerdì alle 18:00) |

| Cambio di fascia di consumo | percentuale della sessione, da status line o `~/.claude.json` |

I consumi arrivano da due fonti: la status line quando usi Claude Code su questo PC (in tempo reale), e la lettura periodica della sezione Attività (ogni N minuti, per tutto l'account). L'app usa sempre il dato più recente.

## La scheda

- **USB**: collega la scheda, poi in **Scheda** scegli *Automatico* o *USB*. L'app cerca da sola le porte con chip CH340, CP210x o CH9102.
- **Bluetooth**: scegli *Bluetooth*. La prima volta Windows può chiedere di abbinare la scheda.

Per USB e Bluetooth servono le librerie `pyserial` e `bleak`, che `start.bat` installa da solo la prima volta.

## Modalità e pulsanti

Nella pagina principale, **Modalità** decide chi sceglie le animazioni:
- **Standard**: come sempre, seguono i consumi (le cinque fasce), gli hook e i permessi di Claude Code.
- **Random**: ogni qualche secondo (5, 10, 20, 30 secondi o 1 minuto, a scelta) parte a caso una delle 19 animazioni del personaggio che hai. Non ne ripete mai due di fila. Gli hook che fanno scattare una reazione (una regola, un avviso) la lasciano finire.
- **Random su tutti**: come Random, ma cambia anche personaggio, a caso tra quelli che selezioni (Clawd, Robot, Gatto, Cagnolino, Pinguino, Panda e i temi creati da te). Cambia il personaggio per quella schermata senza cambiare il tuo tema salvato: tornando a Standard o a Random ritrovi il tuo.

La modalità è nell'app (vale anche per la scheda: riceve la stessa animazione), quindi resta anche se chiudi e riapri.

**Fai fare qualcosa** ora ha tutti e 19 i pulsanti: otto in vista (saluta, balla, salta felice, cammina, lavora, dormi, sbircia, faccia) e gli altri undici sotto *Altre animazioni* (di lato, salta, indica, nuvola, lente, auto, tromba, basket, skate, calcio, barca).

## Le stesse animazioni per tutti

Ogni personaggio di serie (Clawd, Robot, Gatto, Cagnolino, Pinguino, Panda) ha **le stesse 19 animazioni**, quelle del motore: camminata, camminata di lato, saluto, salto, salto felice, indica, balla, portatile, nuvola, lente, auto da corsa, tromba, basket, skateboard, calcio, barca a vela, sbirciata, dorme, faccia. Così i comandi (`play`, le reazioni, le fasce di consumo) sono identici e cambiando tema cambia solo il personaggio. `python tools/check_mascots.py` controlla che sia vero.

Le dieci animazioni «a scena» (di lato, indica, nuvola, lente, auto da corsa, strumento, basket, skateboard, calcio, barca a vela) sono ispirate a quelle di Clawd, ma ogni personaggio le fa a modo suo: stesso comando, mezzo e strumento diversi.

| | strumento | auto da corsa | detective (lente e cappello) | barca |
|---|---|---|---|---|
| Gatto | sassofono | kart rosso, casco con le orecchie | basco | drakkar a righe rosa |
| Cane | batteria con bacchette d'osso | fuoristrada verde, orecchie al vento | berretto alla Sherlock | barca pirata (benda e bandana) |
| Pinguino | violino | bob azzurro con occhialoni | bombetta | barca di ghiaccio, cappello da capitano |
| Fantasma | flauto | hot rod viola con fiamme e occhiali scuri | cilindro | veliero fantasma con la lanterna |
| Panda | chitarra | carretto di bambù | cappello di paglia | zattera di bambù |

Anche la nuvola (colore diverso, temporalesca per il fantasma) e lo skateboard (colori della tavola) cambiano. Si rigenerano con `python tools/make_mascots.py` (disegni in `tools/mascot_scenes.py`). Le animazioni dei cinque personaggi originali si rigenerano con `python tools/make_mascots.py`.

**Faccia** è un caso a parte: l'intero schermo prende il colore del personaggio e restano solo gli occhietti, che sbattono le palpebre e guardano in giro (Clawd ha due occhi quadrati neri, il gatto occhi ovali con il riflesso, il pinguino occhi bianchi con la pupilla…). È disegnata dal vivo dall'app, quindi è uguale per tutti e vale anche per le mascotte tue: il colore lo prende dalla mascotte. Se a «Faccia» assegni una tua GIF, usa quella.

Anche le mascotte che crei tu hanno le stesse 19, con **Clawd come base**: quelle a cui non dai una GIF vengono prese da Clawd (oppure dalla tua GIF «Tutte», se l'hai scelta). Vale anche per le cartelle fatte a mano e per quelle già salvate.

## Clawd

Clawd, la mascotte del repository originale ([Clawdmeter](https://github.com/HermannBjorgvin/Clawdmeter)), è una mascotte di serie e il tema predefinito: le sue 17 animazioni (camminata, saluto, salti, balli, portatile, nuvola, lente, auto da corsa, tromba, basket, skateboard, calcio, barca a vela, sbirciata…) sono prese dal firmware originale; «Dorme» e «Faccia», che l'originale non ha, sono ricavate dalla sua camminata. Si rigenera con `python tools/make_clawd.py` (scarica `splash_animations.h` da GitHub).

> **Solo uso personale.** Clawd è una mascotte di Anthropic e il repository originale avverte che la sua grafica (e i suoi font) non è liberamente ridistribuibile. Qui è inclusa per uso amatoriale e non commerciale: se un giorno condividi l'app con altri o la pubblichi, rileggi prima quell'avviso o togli `deskbuddy/web/sprites/clawd/` e il tema «Clawd» da `theme.js`.

## Mascotte da GIF

In *Tema → Crea il tuo → ＋ Mascotte da GIF* importi una o più GIF animate (anche WebP o PNG animati). L'app le converte con `deskbuddy/gif_anim.py` nello **stesso formato delle animazioni del firmware**, quindi l'anteprima è quello che mostrerebbe la scheda:

| Cosa | Come |
|---|---|
| Palco | 55×37 celle da 4 px = 220×148 px sullo schermo 240×320 |
| Colori | al massimo 16 (RGB565), indice 0 = sfondo trasparente |
| Fotogrammi | un indice per cella; i fotogrammi uguali si fondono, i tempi sono in millisecondi |
| Sfondo | tolto in automatico (trasparente o a colore pieno) |
| Pixel art ingrandita | riportata alla griglia originale |
| Peso | in genere 2–15 KB per animazione |

Per ogni GIF scegli a quale animazione serve: *Tutte le animazioni* oppure una delle 19 (cammina, di lato, saluta, salta, salta felice, indica, balla, portatile, nuvola, lente, auto da corsa, tromba, basket, skateboard, calcio, barca a vela, sbircia, dorme, faccia). Le animazioni senza GIF usano quella «Tutte» se c'è, altrimenti quelle di Clawd, così tutte le mascotte hanno gli stessi comandi. L'anteprima mostra la mascotte a grandezza reale su una sagoma della scheda e il peso stimato. In *Regola e scarica* puoi cambiare dimensione, colori, sfondo e velocità, e scaricare:
- **`.dba`**: l'animazione da mandare alla scheda (formato nella docstring di `gif_anim.py`, con CRC);
- **`.h`**: la stessa animazione come codice C da compilare nel firmware.

La mascotte salvata (`%APPDATA%\DeskBuddy\mascots\<nome>\`) tiene anche il `.dba`. Per convertire senza l'app: trascina le GIF su `converti_gif.bat`.

Serve **Pillow** (`python -m pip install --user pillow`, lo installa `start.bat`). Senza, l'app funziona lo stesso ma l'importazione di GIF è spenta.

> **Sulla scheda vera**: finché il firmware non sa ricevere o salvare i `.dba`, le animazioni nuove si vedono solo nell'app, oppure compilando il `.h` dentro il firmware. Le altre mascotte di serie si rigenerano con `python tools/make_mascots.py`.

## Se qualcosa non torna

In **Impostazioni → Se qualcosa non va**: *Controlla*, poi *Copia*. Il rapporto dice da dove arrivano i consumi, cosa c'è in `~/.claude.json`, cosa ha risposto `claude -p "/usage"` e cosa sta mandando l'app alla scheda. Non contiene prompt né credenziali.

Il log completo è in `%APPDATA%\DeskBuddy\deskbuddy.log`.

## Da riga di comando

```
python deskbuddy_cli.py              avvia l'app (finestra)
python deskbuddy_cli.py install      collega a Claude Code
python deskbuddy_cli.py uninstall    scollega
python deskbuddy_cli.py diag         stampa la diagnosi
```

Le impostazioni sono in `%APPDATA%\DeskBuddy\config.json`.

## Licenza

MIT per il codice. Gli sprite di «Bit» e le altre mascotte originali (gatto, cane, pinguino, fantasma, panda) sono CC0. **Clawd e le sue animazioni sono di Anthropic**, dal repository Clawdmeter, e valgono solo per uso personale (vedi sopra). Questo progetto non è affiliato ad Anthropic. I materiali Freenove in `hardware/` sono CC BY-NC-SA 3.0.
