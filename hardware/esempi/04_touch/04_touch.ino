// Touch resistivo XPT2046 letto "a mano" (bit-bang): i suoi pin non sono su un bus SPI hardware.
// Stampa i valori GREZZI (0-4095): tocca i 4 angoli e annota min/max di X e Y per calibrare.
#include "pins.h"

static uint16_t xpt(uint8_t comando) {
  digitalWrite(TP_CS, LOW);
  for (int i = 7; i >= 0; i--) {                 // invia il comando (8 bit)
    digitalWrite(TP_DIN, (comando >> i) & 1);
    digitalWrite(TP_CLK, HIGH); delayMicroseconds(1);
    digitalWrite(TP_CLK, LOW);  delayMicroseconds(1);
  }
  uint16_t v = 0;
  for (int i = 0; i < 16; i++) {                 // legge 16 bit: 1 busy + 12 dati + 3 zeri
    digitalWrite(TP_CLK, HIGH); delayMicroseconds(1);
    v = (v << 1) | digitalRead(TP_DOUT);
    digitalWrite(TP_CLK, LOW);  delayMicroseconds(1);
  }
  digitalWrite(TP_CS, HIGH);
  return (v >> 3) & 0x0FFF;
}

// Media di 4 letture per asse. Ritorna false se non c'è pressione.
bool leggiTouch(uint16_t &x, uint16_t &y, uint16_t &z) {
  if (digitalRead(TP_IRQ) == HIGH) return false;  // IRQ LOW = dito sullo schermo
  uint32_t sx = 0, sy = 0;
  for (int i = 0; i < 4; i++) { sx += xpt(0xD0); sy += xpt(0x90); }
  uint16_t z1 = xpt(0xB0), z2 = xpt(0xC0);
  x = sx / 4; y = sy / 4;
  z = z1 + 4095 - z2;                             // più alto = più premuto
  return z > 400;                                 // soglia anti-rumore, da regolare
}

void setup() {
  Serial.begin(115200);
  pinMode(TP_CLK, OUTPUT); pinMode(TP_DIN, OUTPUT); pinMode(TP_CS, OUTPUT);
  pinMode(TP_DOUT, INPUT); pinMode(TP_IRQ, INPUT);   // 36 e 39: niente pull-up interni
  digitalWrite(TP_CS, HIGH); digitalWrite(TP_CLK, LOW);
  Serial.println("Tocca lo schermo...");
}

void loop() {
  uint16_t x, y, z;
  if (leggiTouch(x, y, z)) Serial.printf("x=%4u  y=%4u  pressione=%4u\n", x, y, z);
  delay(50);
}

// Da grezzo a pixel (verticale 240x320), dopo aver annotato i valori ai bordi:
//   int px = map(x, X_MIN, X_MAX, 0, 239);  int py = map(y, Y_MIN, Y_MAX, 0, 319);
// Se un asse è al contrario scambia MIN e MAX; se X e Y sono scambiati usa y per px e x per py.
