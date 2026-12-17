# Firmware della schedina

- **clawdy-firmware.bin**: il firmware completo, da scrivere all'indirizzo `0x0`
  (per esempio con <https://espressif.github.io/esptool-js/> da Chrome o Edge). Serve solo per ricaricarlo:
  la schedina ce l'ha già.

Per rifarlo dopo una modifica al firmware: `python tools/firmware_bin.py` (serve PlatformIO).
Il QR dell'ultimo passo del tutorial punta all'indirizzo di `tools/regalo_url.txt`: per cambiarlo,
`python tools/make_qr_header.py`, poi rifai il firmware.
