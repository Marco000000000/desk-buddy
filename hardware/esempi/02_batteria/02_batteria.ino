// Tensione della batteria LiPo su GPIO 34 (partitore 100k/100k).
// Senza batteria collegata la lettura è quella dell'USB/caricatore (circa 4,2 V) o rumore.
#include "pins.h"

float leggiBatteria() {
  uint32_t mv = 0;
  for (int i = 0; i < 16; i++) mv += analogReadMilliVolts(BAT_ADC);  // media su 16 letture
  return (mv / 16.0f) * 2.0f / 1000.0f;                              // x2 per il partitore
}

int percentuale(float v) {          // lineare e indicativa: 3,30 V = 0 %, 4,20 V = 100 %
  int p = (int)((v - 3.30f) / (4.20f - 3.30f) * 100.0f);
  return constrain(p, 0, 100);
}

void setup() {
  Serial.begin(115200);
  analogSetPinAttenuation(BAT_ADC, ADC_11db);   // fino a circa 3,1 V sul pin
}

void loop() {
  float v = leggiBatteria();
  Serial.printf("Batteria: %.2f V  (%d %%)\n", v, percentuale(v));
  delay(2000);
}
// Nota: ADC1 (GPIO 32-39) funziona anche con il Bluetooth acceso; ADC2 no.
