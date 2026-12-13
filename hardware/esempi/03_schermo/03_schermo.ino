// Schermo ST7789 240x320 con la libreria "GFX Library for Arduino" (Arduino_GFX).
// Controlla i colori: le strisce devono uscire ROSSO, VERDE, BLU, BIANCO, NERO.
//  - colori in negativo (es. bianco <-> nero)  -> cambia IPS da true a false
//  - rosso e blu scambiati                     -> metti BGR a false
#include <Arduino_GFX_Library.h>
#include "pins.h"

#define IPS true     // inversione colori (INVON)
#define BGR true     // ordine dei colori del pannello

Arduino_DataBus *bus = new Arduino_ESP32SPI(LCD_DC, LCD_CS, LCD_SCK, LCD_MOSI, GFX_NOT_DEFINED, HSPI);
Arduino_GFX *gfx = new Arduino_ST7789(bus, GFX_NOT_DEFINED /* RST = reset scheda */, 0 /* rotazione */,
                                      IPS, LCD_W, LCD_H);

// La libreria scrive il registro MADCTL (0x36) senza il bit BGR: lo riscriviamo noi.
void ruota(uint8_t r) {
  gfx->setRotation(r);
  static const uint8_t madctl[4] = {0x00, 0x60, 0xC0, 0xA0};   // 0..3: verticale, orizzontale, ...
  bus->beginWrite();
  bus->writeC8D8(0x36, madctl[r & 3] | (BGR ? 0x08 : 0x00));
  bus->endWrite();
}

void setup() {
  Serial.begin(115200);
  pinMode(LCD_BL, OUTPUT);
  digitalWrite(LCD_BL, HIGH);                  // retroilluminazione accesa
  if (!gfx->begin(40000000)) Serial.println("gfx->begin() fallito");
  ruota(0);                                    // 1 = orizzontale 320x240

  gfx->fillScreen(RGB565_BLACK);
  const uint16_t c[] = {RGB565_RED, RGB565_GREEN, RGB565_BLUE, RGB565_WHITE, RGB565_BLACK};
  int h = gfx->height() / 2 / 5;
  for (int i = 0; i < 5; i++) gfx->fillRect(0, i * h, gfx->width(), h, c[i]);
  gfx->drawRect(0, 0, gfx->width(), gfx->height(), RGB565_WHITE);

  gfx->setTextColor(RGB565_WHITE);
  gfx->setTextSize(2);
  gfx->setCursor(10, gfx->height() / 2 + 10);
  gfx->println("Desk Buddy");
  gfx->setTextSize(1);
  gfx->setCursor(10, gfx->height() / 2 + 34);
  gfx->printf("%d x %d  IPS=%d BGR=%d", gfx->width(), gfx->height(), IPS, BGR);
}

void loop() {
  // Luminosità con PWM: ledcAttach(LCD_BL, 5000, 8); ledcWrite(LCD_BL, 0..255);
}
