// LED RGB + tasto BOOT: a ogni pressione il LED passa al colore successivo.
#include "pins.h"

const uint8_t colori[][3] = {   // 1 = acceso
  {1,0,0}, {0,1,0}, {0,0,1}, {1,1,0}, {0,1,1}, {1,0,1}, {1,1,1}, {0,0,0}
};
int indice = 0;

void mostra(int i) {
  digitalWrite(LED_R, colori[i][0] ? LOW : HIGH);   // anodo comune: LOW accende
  digitalWrite(LED_G, colori[i][1] ? LOW : HIGH);
  digitalWrite(LED_B, colori[i][2] ? LOW : HIGH);
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_R, OUTPUT); pinMode(LED_G, OUTPUT); pinMode(LED_B, OUTPUT);
  pinMode(KEY_BOOT, INPUT_PULLUP);
  mostra(indice);
}

void loop() {
  static bool prima = HIGH;
  bool ora = digitalRead(KEY_BOOT);
  if (prima == HIGH && ora == LOW) {          // appena premuto
    indice = (indice + 1) % 8;
    mostra(indice);
    Serial.printf("BOOT premuto, colore %d\n", indice);
    delay(30);                                // antirimbalzo
  }
  prima = ora;
}
// Per la luminosità: ledcAttach(LED_R, 5000, 8); ledcWrite(LED_R, 255 - valore);
