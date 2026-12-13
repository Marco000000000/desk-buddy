// Prova completa della scheda: schermo, touch (pallino dove tocchi), LED + BOOT, batteria.
// Serve la libreria "GFX Library for Arduino". Valori di calibrazione del touch da sistemare
// con l'esempio 04 (quelli qui sotto sono di partenza).
#include <Arduino_GFX_Library.h>
#include "pins.h"

#define IPS true
#define BGR true
#define X_MIN 300
#define X_MAX 3800
#define Y_MIN 300
#define Y_MAX 3800

Arduino_DataBus *bus = new Arduino_ESP32SPI(LCD_DC, LCD_CS, LCD_SCK, LCD_MOSI, GFX_NOT_DEFINED, HSPI);
Arduino_GFX *gfx = new Arduino_ST7789(bus, GFX_NOT_DEFINED, 0, IPS, LCD_W, LCD_H);

static uint16_t xpt(uint8_t cmd) {
  digitalWrite(TP_CS, LOW);
  for (int i = 7; i >= 0; i--) {
    digitalWrite(TP_DIN, (cmd >> i) & 1);
    digitalWrite(TP_CLK, HIGH); delayMicroseconds(1); digitalWrite(TP_CLK, LOW); delayMicroseconds(1);
  }
  uint16_t v = 0;
  for (int i = 0; i < 16; i++) {
    digitalWrite(TP_CLK, HIGH); delayMicroseconds(1);
    v = (v << 1) | digitalRead(TP_DOUT);
    digitalWrite(TP_CLK, LOW); delayMicroseconds(1);
  }
  digitalWrite(TP_CS, HIGH);
  return (v >> 3) & 0x0FFF;
}

bool tocco(int &px, int &py) {
  if (digitalRead(TP_IRQ) == HIGH) return false;
  uint32_t sx = 0, sy = 0;
  for (int i = 0; i < 4; i++) { sx += xpt(0xD0); sy += xpt(0x90); }
  if (xpt(0xB0) < 100) return false;                     // pressione troppo leggera
  px = constrain(map(sx / 4, X_MIN, X_MAX, 0, LCD_W - 1), 0, LCD_W - 1);
  py = constrain(map(sy / 4, Y_MIN, Y_MAX, 0, LCD_H - 1), 0, LCD_H - 1);
  return true;
}

float batteria() {
  uint32_t mv = 0;
  for (int i = 0; i < 16; i++) mv += analogReadMilliVolts(BAT_ADC);
  return mv / 16.0f * 2.0f / 1000.0f;
}

void led(bool r, bool g, bool b) {
  digitalWrite(LED_R, !r); digitalWrite(LED_G, !g); digitalWrite(LED_B, !b);
}

void intestazione() {
  gfx->fillScreen(RGB565_BLACK);
  gfx->setTextColor(RGB565_WHITE, RGB565_BLACK);
  gfx->setTextSize(2);
  gfx->setCursor(8, 8);
  gfx->print("Prova scheda");
  gfx->setTextSize(1);
  gfx->setCursor(8, 30);
  gfx->print("Tocca per disegnare, BOOT = cancella");
}

void setup() {
  Serial.begin(115200);
  pinMode(LCD_BL, OUTPUT); digitalWrite(LCD_BL, HIGH);
  pinMode(LED_R, OUTPUT); pinMode(LED_G, OUTPUT); pinMode(LED_B, OUTPUT); led(0, 0, 0);
  pinMode(KEY_BOOT, INPUT_PULLUP);
  pinMode(TP_CLK, OUTPUT); pinMode(TP_DIN, OUTPUT); pinMode(TP_CS, OUTPUT);
  pinMode(TP_DOUT, INPUT); pinMode(TP_IRQ, INPUT);
  digitalWrite(TP_CS, HIGH);

  gfx->begin(40000000);
  bus->beginWrite(); bus->writeC8D8(0x36, BGR ? 0x08 : 0x00); bus->endWrite();
  intestazione();
}

void loop() {
  int x, y;
  if (tocco(x, y)) {
    gfx->fillCircle(x, y, 4, RGB565_ORANGE);
    led(0, 1, 0);
    Serial.printf("tocco %d,%d\n", x, y);
  } else {
    led(0, 0, 0);
  }

  if (digitalRead(KEY_BOOT) == LOW) { led(0, 0, 1); intestazione(); delay(200); }

  static uint32_t ultimo = 0;
  if (millis() - ultimo > 2000) {
    ultimo = millis();
    gfx->setCursor(8, LCD_H - 14);
    gfx->setTextSize(1);
    gfx->printf("Batteria %.2f V   ", batteria());
  }
  delay(10);
}
