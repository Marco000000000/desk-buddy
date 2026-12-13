// microSD su VSPI: monta la scheda e ne elenca i file. Scheda FAT32, fino a 32 GB.
#include <SPI.h>
#include <SD.h>
#include "pins.h"

SPIClass spiSD(VSPI);

void elenca(File dir, int livello) {
  while (File f = dir.openNextFile()) {
    for (int i = 0; i < livello; i++) Serial.print("  ");
    if (f.isDirectory()) { Serial.printf("[%s]\n", f.name()); elenca(f, livello + 1); }
    else Serial.printf("%s  (%u byte)\n", f.name(), (unsigned)f.size());
    f.close();
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  spiSD.begin(SD_SCK, SD_MISO, SD_MOSI, SD_CS);
  if (!SD.begin(SD_CS, spiSD, 20000000)) { Serial.println("Nessuna microSD (o non FAT32)"); return; }
  Serial.printf("microSD: %llu MB\n", SD.cardSize() / (1024 * 1024));
  File root = SD.open("/");
  elenca(root, 0);
  root.close();

  File f = SD.open("/deskbuddy.txt", FILE_WRITE);     // prova di scrittura
  if (f) { f.println("Ciao da Desk Buddy"); f.close(); Serial.println("Scritto /deskbuddy.txt"); }
}

void loop() {}
