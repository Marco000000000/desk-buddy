// Pin della Freenove ESP32 Display 2.4" (FNK0114A). Copia questo file accanto allo sketch.
#pragma once

// Schermo ST7789 (HSPI)
#define LCD_SCK   14
#define LCD_MOSI  13
#define LCD_MISO  12   // non usato (strapping): lascialo libero
#define LCD_CS    15
#define LCD_DC     2
#define LCD_BL    21   // HIGH = retroilluminazione accesa
#define LCD_W    240
#define LCD_H    320

// Touch XPT2046 (pin propri, bit-bang)
#define TP_CLK    25
#define TP_DIN    32
#define TP_DOUT   39   // solo ingresso
#define TP_CS     33
#define TP_IRQ    36   // solo ingresso, LOW = premuto

// microSD (VSPI, condivisa col connettore SPI)
#define SD_SCK    18
#define SD_MISO   19
#define SD_MOSI   23
#define SD_CS      5

// LED RGB, anodo comune: LOW = acceso
#define LED_R     22
#define LED_G     16
#define LED_B     17

#define KEY_BOOT   0   // LOW = premuto
#define BAT_ADC   34   // V batteria = mV letti * 2
#define AUDIO_DAC 26   // DAC2 -> amplificatore SC8002B
#define AUDIO_EN   4   // LOW = amplificatore acceso
#define IO_FREE   35   // connettore IO, solo ingresso
