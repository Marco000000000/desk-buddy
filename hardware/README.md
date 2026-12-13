# Scheda: Freenove ESP32 Display 2.4" IPS (FNK0114A)

Scheda madre di Desk Buddy. Venduta anche come **E32R24P** / "ESP32-32E 2.4inch LCD Display, Resistance Touch".
Tutto quello che c'è qui viene dalla documentazione Freenove (schema elettrico, disegni, esempi): vedi
[Fonti e licenze](#fonti-e-licenze) in fondo.

![Scheda vista di fronte (lato componenti)](img/scheda_fronte.png)

## In breve

| | |
|---|---|
| Modulo | ESP32-32E N4 (ESP32 classico, dual core 240 MHz, Wi-Fi + Bluetooth 4.2 LE) |
| Memoria | 4 MB flash, 520 KB SRAM, **niente PSRAM** |
| Schermo | 2,4" IPS 240×320, controller **ST7789P3**, SPI 4 fili, **inversione colori ON, ordine BGR** |
| Touch | resistivo, controller **XPT2046**, su pin suoi (non sullo stesso SPI dello schermo) |
| USB | USB-C, convertitore **CH340C**, reset automatico con DTR/RTS |
| Alimentazione | 5 V da USB → regolatore ME6217 3,3 V |
| Batteria | LiPo 3,7 V su connettore **MX1.25** (`BAT`), caricata da **TP4054** a circa 300 mA |
| Altro | LED RGB, tasti BOOT e RESET, slot microSD, amplificatore audio SC8002B per altoparlante |
| Misure | 42,89 × 74,33 mm, spessore 5,44 mm (+ componenti dietro fino a 4,63 mm) |

## Pin

| GPIO | Funzione | Note |
|---|---|---|
| 14 | Schermo SCK | HSPI |
| 13 | Schermo MOSI (SDA) | HSPI |
| 12 | Schermo MISO | **non serve** (schermo in sola scrittura). È un pin di *strapping*: non tirarlo su all'avvio |
| 15 | Schermo CS | strapping (log di avvio), già gestito |
| 2 | Schermo DC (RS) | strapping, già gestito |
| — | Schermo RESET | collegato al RESET della scheda (EN) |
| 21 | Retroilluminazione | **HIGH = accesa**, va bene il PWM (`ledcAttach` + `ledcWrite`) |
| 25 | Touch CLK | SPI del touch "a mano" (bit-bang) |
| 32 | Touch DIN (MOSI) | |
| 39 | Touch DOUT (MISO) | solo ingresso |
| 33 | Touch CS | |
| 36 | Touch IRQ (PEN) | solo ingresso, **LOW quando premi** (pull-up esterno 10 kΩ) |
| 18 | microSD CLK | VSPI, condiviso col connettore SPI |
| 19 | microSD MISO (D0) | VSPI |
| 23 | microSD MOSI (CMD) | VSPI |
| 5 | microSD CS | |
| 22 | LED rosso | **LOW = acceso** (anodo comune) |
| 16 | LED verde | LOW = acceso |
| 17 | LED blu | LOW = acceso |
| 0 | Tasto BOOT | `INPUT_PULLUP`, **LOW = premuto**. Tenuto premuto all'accensione = modalità download |
| EN | Tasto RESET | riavvia |
| 34 | Tensione batteria | solo ingresso, partitore 100k/100k: **V batteria = lettura × 2** |
| 26 | Audio (DAC2) → amplificatore | |
| 4 | Accensione amplificatore | **LOW = acceso** (pull-up 10 kΩ: di default spento) |
| 35 | Libero, sul connettore IO | solo ingresso, senza pull-up |
| 27 | Libero, sul connettore SPI (CS) | |
| 1 / 3 | TX0 / RX0 | seriale USB (CH340) e connettore UART |

Pin **solo ingresso** sull'ESP32: 34, 35, 36, 39 (niente pull-up interni).
Pin di **strapping**: 0, 2, 12, 15 — sono già usati dalla scheda nel modo giusto, non attaccarci altro.

## Connettori

Vista dalla foto qui sopra. Tutti i connettori piccoli sono **MX1.25** (passo 1,25 mm).

| Connettore | Pin (dal pin 1) | Note |
|---|---|---|
| `BAT` (in basso a sinistra) | BAT+, GND | **+ a sinistra**, filo rosso sul + (vedi foto sotto) |
| `UART` | 5V (commutato), GND, TX0, RX0 | stessa seriale dell'USB |
| `SPEAKER` (in alto) | SP+, SP− | altoparlante **8 Ω 1 W** (non incluso) |
| `SPI` (in alto) | IO23 MOSI, IO19 MISO, IO18 CLK, IO27 CS | **condiviso con la microSD** |
| `IO` (in alto a destra) | 3,3 V, IO35, GND | IO35 solo ingresso |

Questa versione da 2,4" non ha il connettore I2C delle versioni più grandi.

![Polarità del connettore batteria](img/polarita_batteria.png)

## Alimentazione e batteria

- Da USB-C: 5 V → diodo → regolatore ME6217 a 3,3 V. Un MOSFET (SL2305) sceglie da solo tra USB e batteria.
- **Ricarica**: TP4054 con resistenza PROG da 3,3 kΩ → circa **300 mA**. Una LiPo da 1000 mAh si ricarica in 3–4 ore.
- Il pin **CHRG** del TP4054 **non arriva a nessun GPIO**: il firmware non può sapere se sta caricando.
  Non c'è nemmeno un pin che dica se l'USB è collegato. L'unica misura è la tensione su GPIO 34.
- Tensione → percentuale (indicativa, LiPo): 4,20 V = 100 %, 3,70 V ≈ 40–50 %, sotto 3,40 V ≈ scarica.
- Freenove consiglia l'USB come alimentazione principale e la batteria solo quando serve.

## Schermo

- ST7789, 240×320 verticale, SPI fino a 80 MHz (Freenove), 40 MHz è più che sicuro.
- **Colori**: serve l'inversione (`INVON`) e l'ordine **BGR** (bit 0x08 nel registro MADCTL 0x36).
  Se i colori escono "in negativo" togli l'inversione; se rosso e blu sono scambiati usa RGB.
- Retroilluminazione su GPIO 21, attiva alta.
- Con 240×320 a 16 bit un frame intero è 150 KB: senza PSRAM non si tiene in RAM. Si disegna a strisce
  (LVGL con buffer parziale, come fa Clawdmeter).

## Touch (XPT2046)

- Pin propri (25, 32, 39, 33, 36): **non** stanno su HSPI né su VSPI, quindi si legge in bit-bang
  (vedi `esempi/04_touch`) o con una libreria che lo fa (`TFT_Touch` di Bodmer, usata da Freenove).
- Comandi: `0xD0` = X, `0x90` = Y, `0xB0` = Z1, `0xC0` = Z2. Valori a 12 bit (0–4095).
- **Va calibrato**: i valori grezzi non partono da 0 e gli assi dipendono dalla rotazione.
  L'esempio stampa i valori grezzi: tocca i quattro angoli e annota minimo e massimo.
- È resistivo: serve un po' di pressione (meglio unghia o pennino).

## Audio

- DAC interno su **GPIO 26** → amplificatore SC8002B → `SPEAKER`. Accendi l'amplificatore con **GPIO 4 LOW**.
- Per un "bip" basta `dacWrite(26, …)` (esempio `06_altoparlante`).
- ⚠️ La modalità I2S "DAC interno" (quella dell'esempio MP3 di Freenove) usa **entrambi** i DAC, cioè anche
  GPIO 25, che qui è il **clock del touch**: mentre suona, il touch può dare letture sbagliate.

## Librerie e impostazioni

**Arduino IDE**: core *esp32* di Espressif (versione 3.x), scheda **ESP32 Dev Module**,
Partition Scheme **Huge APP (3MB No OTA)**, Upload Speed 921600. Driver CH340 su Windows se la porta non compare.

**PlatformIO**:

```ini
[env:fnk0114a]
platform = espressif32
board = esp32dev
framework = arduino
monitor_speed = 115200
board_build.partitions = huge_app.csv
lib_deps =
    moononournation/GFX Library for Arduino
```

| Componente | Libreria | Note |
|---|---|---|
| Schermo | **GFX Library for Arduino** (Arduino_GFX, moononournation) | quella usata dal firmware Desk Buddy/Clawdmeter |
| Schermo (alternativa) | **TFT_eSPI** (Bodmer) | con il file di Freenove `freenove/TFT_eSPI_Setup_FNK0114A_2.4_ST7789.h` al posto di `User_Setup.h` |
| Interfaccia grafica | **LVGL** | buffer parziale, niente PSRAM |
| Touch | codice bit-bang (esempio 04) oppure **TFT_Touch** (Bodmer) | |
| microSD | `SD` + `SPI` (incluse nel core) | `SPIClass(VSPI)` con pin 18/19/23/5 |
| Bluetooth LE | **NimBLE-Arduino** | più leggera del BLE standard: importante senza PSRAM |
| Audio | `dacWrite` (core); per MP3 **ESP8266Audio** | vedi l'avviso sul GPIO 25 |

## Esempi

In `esempi/`, uno per componente, scritti apposta per questa scheda (licenza MIT come il resto del progetto).
**Non sono ancora stati provati sulla scheda**: vanno verificati quando arriva.

| Cartella | Cosa fa |
|---|---|
| `01_led_e_tasto` | il LED cambia colore a ogni pressione di BOOT |
| `02_batteria` | stampa tensione e percentuale della batteria |
| `03_schermo` | accende lo schermo, colori di prova e testo (verifica inversione/BGR) |
| `04_touch` | legge il touch in bit-bang e stampa X/Y/pressione grezzi (per calibrare) |
| `05_scheda_sd` | monta la microSD e ne elenca i file |
| `06_altoparlante` | un bip sull'altoparlante |
| `07_prova_completa` | tutto insieme: schermo, touch (pallino dove tocchi), LED, BOOT, batteria |

## Nel firmware di Desk Buddy

Il fork di Clawdmeter ha la scheda `freenove_fnk0114a` (verticale) e `freenove_fnk0114a_landscape`.
Stessi pin della ESP32-2432S028R; cambiano il controller dello schermo (ST7789 con BGR e inversione) e la
batteria su GPIO 34. Opzioni di compilazione per lotti diversi: `-DFNK_RGB_ORDER`, `-DFNK_NO_INVERT`,
`-DBAT_ADC_PIN=<n>`.

## Fonti e licenze

- Freenove ESP32 Display: <https://github.com/Freenove/Freenove_ESP32_Display> — cartelle `Datasheet/2.4inch_ST7789_V1.0`,
  `Sketches`, `Libraries/FNK0114A_2.4inch_ST7789`, e il manuale *Main Tutorial (LVGL Tutorial).pdf*.
- Le immagini in `img/` e i file in `freenove/` sono di **Freenove**, licenza
  **CC BY-NC-SA 3.0** (attribuzione, non commerciale, condividi allo stesso modo). Le foto e i disegni sono
  ritagliati dal manuale e dai PDF originali; nient'altro è stato modificato.
- Modello 3D completo della scheda (per disegnare il case): `FNK0114A.step` nello stesso repository Freenove,
  cartella `Datasheet/2.4inch_ST7789_V1.0/Structure_Diagram` (26 MB, non copiato qui).

### Misure

![Disegno con le misure della scheda](img/misure_scheda.png)

### Schema elettrico

![Schema elettrico della scheda da 2,4"](img/schema_elettrico.png)
