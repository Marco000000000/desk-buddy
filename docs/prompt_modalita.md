Leggi prima `CLAUDE.md` e `NOTE_AGENTI.md` (regole del progetto, contratto app → scheda, chi fa cosa).
Questa volta il lavoro è tutto tuo: app **e** firmware. Il firmware non è in questa cartella: è il fork di
Clawdmeter, branch `freenove-fnk0114a` (scheda `freenove_fnk0114a`). Se non lo trovi sul PC, chiedi al proprietario
dove clonarlo prima di iniziare la parte 6; nel frattempo fai tutto il resto nell'app.

Prima di scrivere codice: leggi `deskbuddy/engine.py` (ANIMS, SIGNALS, `on_hook`, `signal`, `on_board_touch`,
MODES, `play_black`), `deskbuddy/activity.py` (bande, `Bag`, Giro, `hist`), `deskbuddy/config.py`
(DEFAULT_RULES, ASSIGN_VERSION), `deskbuddy/claude_settings.py` (HOOK_EVENTS), `tools/mock_board.py`.
Poi scrivi un piano breve (file toccati, ordine, rischi) e mostramelo prima di procedere.

# Obiettivo

Desk Buddy deve avere queste **modalità**, scelte dall'app (Impostazioni e swipe verticale sulla scheda).
In tutte, ogni emoji/animazione deve **significare qualcosa** e il significato si deve vedere.

| id | Nome nell'app | Cosa guida le animazioni |
|---|---|---|
| `auto` | Automatica (predefinita) | `pc` quando arrivano hook, `remote` quando non arrivano ma i consumi salgono |
| `pc` | Da PC (hook) | cosa fa Claude Code su questo computer |
| `remote` | Remota (consumi) | il ritmo dei consumi dell'account (tmux, server, Remote Control) |
| `quiet` | Compagnia | quasi niente: ti disturba poco, pausa ogni 50 min |
| `giro` | Giro | com'è oggi (15 s di animazione + 5 s di nero) |
| `random`, `random_all` | Random, Random su tutti | come oggi |

La vecchia `standard` diventa `auto` (migrazione della config esistente, alza `ASSIGN_VERSION`).

Vincoli che restano (da `CLAUDE.md`): dagli hook si usa **solo** `tool_name` (mai `tool_input`), mai il testo
dei prompt; hook senza stdout ed exit 0; server solo 127.0.0.1.

# 1. Modalità `pc`: un'emoji per tipo di strumento

Oggi `tool` (PreToolUse) fa sempre `magnifier`. Dividilo per famiglia in base a `tool_name`:

| Segnale | `tool_name` | Animazione | Significato (legenda e scheda) |
|---|---|---|---|
| `tool_read` | Read, Grep, Glob, LS, NotebookRead | `magnifier` 🔍 | sta leggendo il codice |
| `tool_edit` | Edit, MultiEdit, Write, NotebookEdit | `trumpet` 🎷 | sta scrivendo codice |
| `tool_bash` | Bash, BashOutput, KillShell | `basketball` 🏀 | esegue un comando |
| `tool_web` | WebSearch, WebFetch | `sailing` ⛵ | naviga sul web |
| `tool_agent` | Task, Agent | `soccer` ⚽ | lavora in squadra (sotto-agenti) |
| `tool_other` | tutto il resto (TodoWrite, `mcp__*`, sconosciuti) | `laptop` 💻 | è al lavoro |

Segnali nuovi:

| Segnale | Da dove | Animazione | Significato |
|---|---|---|---|
| `compact` | hook **PreCompact** (aggiungilo a `HOOK_EVENTS`, matcher `*`) | `skateboard` 🛹 | riassume la conversazione per far spazio |
| `idle_prompt` | esiste già (oggi `norule`): togli `norule` | `crab_walking` ↔️ | ha finito e ti aspetta (niente avviso) |
| `remote` | consumi in salita ≥ 1 punto fra due letture e nessun hook da 10 min | `lurking` 🙈 | qualcuno usa Claude da un'altra parte |

Invariati: `prompt`→`pointing`, `stop`→`waving`, `session`→`jumping`, `reset`→`jumping_happy`,
`heavy`→`racing_car`, `usage_high`→`cloud`, `idle`→`sleep`, `schedule`→`dancing`, `permission`/`notification`→`alert`.

Le famiglie sono regole normali (`DEFAULT_RULES`, `SIGNALS`, modificabili dall'utente).
**Anti-sfarfallio**: accumula le famiglie in finestre di 20 s e riproduci solo la più frequente; pausa 45 s per
famiglia. Priorità: avvisi > `stop` > `prompt` > famiglie strumenti > tutto il resto.
Fra un hook e l'altro, in `pc` girano solo animazioni senza significato proprio: `walking`, `face`, `laptop`;
dopo `idle_min` minuti `sleep`. Le scene con significato **non** devono uscire a caso in `pc`.

# 2. Modalità `remote`: le scene dal ritmo dei consumi

Dai consumi non si sa *cosa* fa Claude, solo *quanto*: le emoji raccontano il ritmo, e la legenda lo dice.
Usa le letture che ci sono già (`cachedUsageUtilization` ogni `every_min`, più la status line quando c'è).

Misure:
- `d` = aumento della sessione (5 h) fra le ultime due letture, in punti, riportato a 10 min.
- Soglie **adattive** (dipendono dal piano): con ≥ 20 aumenti positivi negli ultimi 7 giorni,
  Leggero / Al lavoro / A tutta = sotto il 33° percentile / 33°–66° / sopra il 66°; prima, 2 e 5 punti.
  Storia in `%APPDATA%\DeskBuddy\usage_hist.json` (7 giorni).
- Settimanale `w`, passo atteso = 100 × (tempo trascorso della settimana / 7 giorni).

**Stati** (durano fino alla lettura dopo). Le scene con oggetti sono le più belle e devono uscire spesso:
gli stati usano le scene a rotazione senza ripetizioni (`Bag`), una ogni 60–90 s, con un breve intermezzo
`face` o `walking` fra due scene.

| Stato | Quando | Scene | Legenda |
|---|---|---|---|
| Calma | `d = 0` da meno di 60 min, in orario | ⛵ `sailing`, ☁️ `cloud`, 🙈 `lurking` | tutto tranquillo |
| Leggero | `d` < 33° percentile | 🔍 `magnifier`, 🎷 `trumpet`, 🛹 `skateboard` | lavoro leggero |
| Al lavoro | 33°–66° | ⚽ `soccer`, 🏀 `basketball`, 💻 `laptop` | al lavoro |
| A tutta | > 66° | 🏎️ `racing_car`, 🏀 `basketball`, 🎷 `trumpet` | a tutta velocità |
| Riposo | fuori orario, o `d = 0` da > 60 min | 💤 `sleep` | riposo |
| Limite | sessione ≥ 98 % | 👀 `face` + orario del reset | limite raggiunto, reset alle HH:MM |

**Eventi** (una volta, poi si torna allo stato):

| Quando | Animazione | Significato |
|---|---|---|
| primo consumo del giorno | `jumping` | si comincia! |
| dopo ≥ 3 letture attive, 2 a zero | `waving` | pausa / ha finito |
| sessione azzerata dopo essere stata ≥ 50 % | `jumping_happy` | limite azzerato |
| lo stato sale di livello | `pointing` | si accelera |
| 0 e attivo alternati nelle ultime 4 letture | `crab_walking` | a singhiozzo |
| reset settimanale; venerdì dalle 18 | `dancing` | settimana nuova / buon weekend |
| sessione ≥ 80 % o settimana > atteso + 15 | solo didascalia gialla sopra lo stato | si consuma in fretta |

In `remote` le vecchie fasce di consumo non servono più: gli stati le sostituiscono.

# 3. Modalità `auto`

Parte in `pc`. Se non arriva nessun hook da 10 min ma i consumi salgono, passa a `remote`; al primo hook torna
`pc`. L'app mostra quale delle due sta usando e perché (es. «Remota: nessun hook da 12 min, consumi +3 %»).

# 4. Modalità `quiet` (Compagnia): per stare al lavoro senza distrarre

- Di base lo schermo è **spento** (nero, retroilluminazione a 0).
- Ogni **6–15 min** (a caso; con `lv`: 1 = 15–25 min, 3 = 6–15, 5 = 3–6) compaiono gli **occhietti** (`face`)
  per ~6 s, poi di nuovo spento. Nient'altro: se nessuno tocca, non disturba.
- **Pausa ogni 50 min** (in orario, se l'ora è nota; disattivabile, campo `bp`): **circa 1 minuto**:
  `pointing` con «Pausa? Alzati e bevi un po' d'acqua», poi una scena tranquilla (`sailing` o `cloud`) con la
  stessa frase in basso, poi `waving`, poi spento. È l'unica cosa che disturba per più di qualche secondo.
- Di notte (fuori orario, ora nota): niente occhietti e niente pause; il tocco funziona sempre.

# 5. Tocco e swipe (tutte le modalità, scheda e simulatore)

- **Tocco**: scena successiva subito; se lo schermo era spento, al minimo o in `sleep`, lo **riattiva per
  1 minuto** (scene a rotazione), poi torna a quello che faceva la modalità. Ogni tocco riparte da 1 minuto.
  (Oggi il tocco avvia il Giro: cambialo così.)
- **Swipe orizzontale**: cambia personaggio (come oggi) e riattiva per 1 minuto.
- **Swipe verticale**: cambia modalità (come oggi, con la nuova lista); la scheda mostra il nome per 2 s.

# 6. Firmware (fork Clawdmeter, scheda `freenove_fnk0114a`)

Contratto: tutti i campi nuovi sono facoltativi e ignorati se sconosciuti. Aggiungili alla sezione
«Contratto app → scheda» di `CLAUDE.md`.
- `play` (esiste) anche con `"black"` (schermo spento) e `"face"`.
- `mn`: riga di significato (≤ 32 caratteri), mostrata sotto la didascalia del personaggio.
- `ts`: ora attuale (epoch, ora locale); la scheda la tiene finché resta accesa.
- `md`: modalità attuale (id della tabella), per mostrarne il nome dopo lo swipe.
- `bp` (0/1 promemoria pausa), `lv` (esiste), `oh` (orario attivo, es. `"08-20"`): salvati in NVS.
- Dalla scheda all'app: `{"touch":"tap"}` e `{"touch":"swipe","dir":"left|right|up|down"}` (esistono).

**Scheda da sola** (nessun messaggio dall'app da 90 s, o mai collegata: è così che arriva il regalo):
1. **Benvenuto a ogni accensione, 1 minuto**: `waving` «Ciao! Sono Desk Buddy» (3 s), poi scene una dopo
   l'altra a luce piena, tutte diverse. Se l'app si collega, comanda l'app.
2. Poi la modalità offline salvata in NVS: **`quiet` (predefinita)** o `giro`, con la stessa logica delle
   sezioni 4 e 5 (tocco = 1 minuto di scene; swipe verticale alterna `quiet`/`giro`).
3. Sotto 3,5 V di batteria: niente occhietti periodici, solo il tocco e la pausa.

Compila con GitHub Actions del fork (non con PlatformIO locale se non c'è). Senza la scheda vera, prova la
logica con `tools/mock_board.py` e con il simulatore della pagina.

# 6b. Spegnimento senza interruttore (firmware)

Niente interruttore sulla batteria: «spento» = deep sleep dell'ESP32. La batteria resta collegata, quindi si
carica anche da spento (il caricatore TP4054 lavora da solo) e il regalo può viaggiare carico e spento.

- **Spegnere**: tocco lungo 5 s sullo schermo (o comando `{"off":true}` dall'app, con voce «Spegni Desk Buddy»
  nelle Impostazioni) → `waving` «Buonanotte!» 2 s → schermo in sleep (comando ST7789 `SLPIN` 0x10),
  retroilluminazione GPIO21 LOW, LED RGB spenti (HIGH), amplificatore spento (GPIO4 HIGH), touch XPT2046 in
  power-down con PENIRQ attivo → `esp_deep_sleep_start()`.
- **Riaccendere**: risveglio `ext0` su GPIO36 (IRQ del touch, LOW quando premi) e `ext1` ALL_LOW sul solo
  GPIO0 (BOOT). Al risveglio da touch il dito deve restare premuto 2 s, altrimenti si torna a dormire
  (niente accensioni per sbaglio quando si pulisce lo schermo). Poi il solito benvenuto di 1 minuto.
- **Batteria scarica**: sotto 3,40 V (media di 10 letture su GPIO34) → «Batteria scarica, collegami!» 3 s e
  deep sleep; al risveglio, se è ancora sotto 3,45 V, torna a dormire subito.
- Con l'USB collegato vale lo stesso: spento = deep sleep, e intanto carica.
- L'app, aprendo la seriale, non deve resettare la scheda (DTR/RTS già a False): non la sveglia.
- Da misurare quando c'è la scheda: corrente da spento (tester in serie sulla batteria). Atteso sotto 1 mA
  (pesa anche il partitore 100k+100k su GPIO34, ~20 µA); con 2000 mAh vuol dire mesi.
- `CLAUDE.md`: aggiungi `off` al contratto app → scheda.

# 7. Legenda (requisito del regalo: capire da dove vengono i segnali)

- App: in Impostazioni/Reazioni, per ogni modalità, ogni emoji con il suo significato e la sorgente
  (es. «⛵ naviga sul web — Claude Code, PreToolUse: WebSearch/WebFetch»; in remota «⛵ tutto tranquillo —
  consumi dell'account, nessun aumento»). `triggers()` espone `meaning` per modalità.
- Scheda: `mn` sotto ogni animazione partita da un segnale.

# 8. Test e chiusura

- Hook finti per ogni famiglia via `/api/hook` (come in `server.py`): raffica Read×5 + Edit×2 in 20 s → una
  sola `magnifier`; altra raffica di Read entro 45 s → niente. `tool_name` sconosciuto → `laptop`.
  Verifica che dal payload dell'hook non si legga nessun campo oltre a quelli ammessi.
- `remote`: storie di letture costruite per ogni riga delle tabelle; in una giornata simulata ogni scena esce
  almeno una volta.
- `auto`: niente hook e consumi in salita → `remote`; primo hook → `pc`.
- `quiet`: con orologio finto, occhietti a 6–15 min, pausa a 50 min lunga ~1 min, niente di notte; tocco →
  1 minuto di scene.
- `python tools/check_mascots.py` deve passare; le animazioni restano le stesse 19.
- Alla fine: una riga per file toccato in `NOTE_AGENTI.md`, contratto aggiornato in `CLAUDE.md`, e dimmi cosa
  non hai potuto provare (scheda vera, firmware se il fork non c'era).
