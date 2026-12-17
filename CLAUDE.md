# Desk Buddy — note per chi ci lavora (Claude Code, Claude, persone)

Regalo di Natale (Secret Santa): uno schermino da scrivania che segue Claude Code.
Scheda: **Freenove ESP32 Display 2.4" IPS (FNK0114A)**, ESP32 classico senza PSRAM, ST7789 240×320,
touch resistivo XPT2046, caricabatterie TP4054 (LiPo 3,7 V, connettore MX1.25, + a sinistra).

Due pezzi:
- **App per il PC** (questa cartella, Python 3.10+, solo libreria standard + pyserial/bleak opzionali).
- **Firmware**: fork di Clawdmeter (github.com/HermannBjorgvin/Clawdmeter) con la scheda
  `freenove_fnk0114a` e i dati via USB. Non sta in questa cartella.

## Chi fa cosa (per non pestarsi i piedi)

- **Claude Code sul PC**: app (`deskbuddy/`, `web/`, temi, mascotte, `start.bat`).
- **Claude (chat)**: firmware e protocollo verso la scheda. Tocca l'app solo per piccole correzioni,
  annotate in `NOTE_AGENTI.md`.
- Prima di modificare un file, leggi `NOTE_AGENTI.md`; dopo, aggiungi una riga lì.
- Consiglio: `git init` in questa cartella da Windows, così ognuno vede i diff dell'altro.

## Dove trovare cosa

- `tools/installer/`: «Installa Clawdy.exe» con Inno Setup (`clawdy.iss`; niente PowerShell nascosto né taskkill: Windows bloccava l installatore di prima): `build_installer.ps1` dopo aver compilato l app (lo fa anche GitHub Actions a ogni tag `v*`, con lo zip `Clawdy-windows.zip`); installa in `%LOCALAPPDATA%\Programs\Clawdy` (toglie il vecchio `Programs\DeskBuddy`), icone, avvio con Windows, collega Claude Code, si disinstalla da «App installate».
- `hardware/case/LEGGIMI.md`: case stampato in 3D (STL, montaggio, batteria 103450, tre supporti).
- `docs/prompt_modalita.md`: specifica delle modalità (auto/pc/remote/Compagnia) da implementare.
- `hardware/README.md`: la scheda (pin, connettori, batteria, librerie, misure, schema) ed esempi Arduino per ogni componente in `hardware/esempi/`.
- `deskbuddy/gif_anim.py`: GIF → animazione nel formato del firmware (`.dba` per la scheda, `.h` per compilarla dentro). Formato `.dba` nella docstring. L'app lo usa dalla finestra *Tema → ＋ Mascotte da GIF* (rotta `POST /api/gif/convert`); una mascotte salvata conserva i `.dba` in `%APPDATA%\DeskBuddy\mascots\<nome>\`.

## Regole che non cambiano

- Solo interfacce **documentate** di Claude Code: hook e status line (`rate_limits`).
  In più si legge da `~/.claude.json` **solo** la chiave `cachedUsageUtilization`
  (non documentata: gestire i due formati, `five_hour`/`seven_day` e la lista `limits`).
- **Mai** leggere le credenziali (`.credentials.json`) né chiamare `api.anthropic.com/api/oauth/usage`.
- **Mai** leggere, salvare o inoltrare il testo dei prompt. Dagli hook solo nome evento, cartella, strumento, testo notifica.
- Gli hook non scrivono su stdout (UserPromptSubmit lo aggiungerebbe al contesto) ed escono sempre con 0.
- Il server ascolta solo su 127.0.0.1:47321 (in esclusiva); i POST devono essere JSON con Host locale. L'app compilata è una finestra (`Clawdy.exe`, `deskbuddy/desktop.py`); gli hook usano `DeskBuddyHook.exe` (console; nome interno lasciato così: gli hook si riconoscono dalla parola «deskbuddy»).
- Clawd (mascotte di Anthropic) **è inclusa nell'app** (`deskbuddy/web/sprites/clawd/`, tema predefinito) per volontà del proprietario, **solo per uso personale**: non pubblicare né ridistribuire l'app (zip, release, repository pubblico) senza togliere Clawd o rileggere l'avviso del repository originale. Le altre mascotte sono originali (CC0).

## Contratto app → scheda (JSON, una riga su USB o una scrittura BLE, max 500 byte)

Campi di Clawdmeter (docs/protocol.md nel firmware): `s` `sr` `w` `wr` (percentuali e minuti al reset),
`ok`, `acct`, `a` (attività 0–3), `e`/`es` (evento p/s/b + contatore), `m` (testo avviso), `b` (suono),
`th` (66 cifre hex, 11 colori), `lv`, `aa`, `pm`, `k1` `k2` `k3`, `rp` (ripetizione).

Anche `ch` (personaggio) e i messaggi `{"dba":…}` per installare i personaggi: vedi `deskbuddy/board_install.py` e `NOTE_AGENTI.md` (27/11).

Campi **nuovi** che il firmware sta per imparare (l'app li manda già):
- `play`: id animazione da far partire subito (walking, crab_walking, waving, jumping, jumping_happy,
  pointing, dancing, laptop, cloud, magnifier, racing_car, trumpet, basketball, skateboard, soccer,
  sailing, lurking, face, sleep). Id sconosciuto = ignorato.
- `rs`: 1 = modalità riposo (schermo al minimo, animazione lenta) finché non arriva altro.

Campi delle modalità (02/12, tutti facoltativi, ignorati se sconosciuti; firmware `hardware/esempi/09_deskbuddy`):
- `play` anche `"black"` (schermo spento, retroilluminazione a 0) e `"face"` (occhietti).
- `mn`: riga di significato (≤ 32 caratteri) sotto il personaggio; un `play` senza `mn` la toglie.
- `ts`: ora attuale (epoch, ora locale); la scheda la tiene finché resta accesa.
- `md`: modalità (`auto` `pc` `remote` `quiet`; old: `giro` `random` `random_all` `standard`): la scheda ne mostra il nome per 2 s.
- `ro` (0–3 orientamento: 0 orizzontale, 1 verticale, 2 orizzontale capovolto, 3 verticale capovolto), `sm` (0/1 scritte `mn` sì/no), `cm` (0–3 colori dello schermo, come il tasto BOOT), `bp` (0/1 promemoria pausa), `lv` (vivacità 1–5), `oh` (orario attivo, es. `"08-20"`): salvati in NVS.
- `ch` + `cb`: personaggio; per una mascotte fatta dall'app, `cb` = personaggio base per le scene che mancano.

Dalla scheda: `{"touch":"tap"}`; dal menu della scheda `{"pick":{"ch":…}}` / `{"pick":{"md":…}}` (l'app applica e risponde);
`{"off":true}` quando va in deep sleep. All'app → scheda `{"off":1}` = spegni (si riaccende solo toccando lo schermo).
Il menu della scheda si apre col pulsante «Menu» dopo un tocco (pulsanti su/OK/giù: il touch resistivo non regge gli scorrimenti). Con l'app collegata decide l'app
(app, schermino del PC e scheda sempre allineati); da sola (nessun messaggio da 90 s) la scheda fa benvenuto,
Compagnia o Giro.

Risposte della scheda (USB e Bluetooth): `{"ack":true|false}`, `{"dismiss":true}`, e `{"env":...,"ver":...}` al comando `info`.

## Cose verificate sul PC (27/11)

- Status line: `rate_limits=null` prima del primo messaggio, poi i valori giusti.
- `claude -p "/usage"` (~3,5 s) aggiorna `cachedUsageUtilization.fetchedAtMs`; percentuali uguali prima e dopo
  → non sembra consumare limite (da confermare con più letture).
- Log: `%APPDATA%\DeskBuddy\deskbuddy.log`; diagnosi: `python deskbuddy_cli.py diag` (la sezione «Se qualcosa non va» è stata tolta dalle Impostazioni il 15/12).
