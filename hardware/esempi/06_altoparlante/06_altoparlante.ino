// Bip sull'altoparlante (8 ohm 1 W sul connettore SPEAKER) con il DAC interno su GPIO 26.
// Premi BOOT per un altro bip.
#include "pins.h"

void bip(int freq, int ms) {
  digitalWrite(AUDIO_EN, LOW);                     // accende l'amplificatore
  const int mezzoPeriodo = 500000 / freq;          // microsecondi
  uint32_t fine = millis() + ms;
  while ((int32_t)(millis() - fine) < 0) {         // onda quadra, volume basso (±40)
    dacWrite(AUDIO_DAC, 128 + 40); delayMicroseconds(mezzoPeriodo);
    dacWrite(AUDIO_DAC, 128 - 40); delayMicroseconds(mezzoPeriodo);
  }
  dacWrite(AUDIO_DAC, 128);
  digitalWrite(AUDIO_EN, HIGH);                    // spegne l'amplificatore (niente fruscio)
}

void setup() {
  pinMode(AUDIO_EN, OUTPUT);
  digitalWrite(AUDIO_EN, HIGH);
  pinMode(KEY_BOOT, INPUT_PULLUP);
  bip(880, 120); delay(80); bip(1320, 160);
}

void loop() {
  if (digitalRead(KEY_BOOT) == LOW) { bip(1000, 100); delay(300); }
}
// Per MP3/WAV: libreria ESP8266Audio con AudioOutputI2S(0, 1) (DAC interno), come lo sketch
// Freenove 07.1. Attenzione: quella modalità usa anche GPIO 25, che è il clock del touch.
