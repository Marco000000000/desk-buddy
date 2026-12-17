// Desk Buddy sulla Freenove ESP32 Display 2.4" (FNK0114A): tutti i personaggi dentro, tocco e scorrimento,
// collegamento all'app del PC (una riga JSON per messaggio, su USB a 115200).
//
//  Con l'app collegata: mostra quello che l'app manda (animazione "play", personaggio "ch", consumi s/w, avvisi "m").
//  Senza app (o dopo un tocco):
//    A riposo: lo schermo si spegne ogni tanto e si riaccende con sleep / occhi / si nasconde dietro il bordo / detective.
//    Tocco: si gira tra le altre animazioni, 15 s ciascuna e 5 s di nero in mezzo, in andata e ritorno.
//    Scorrimento in orizzontale: cambia personaggio. (In verticale: la modalita, nel prossimo firmware.)
//  Tasto BOOT: prova le 4 combinazioni di colori dello schermo (inversione / ordine), la scelta resta salvata.
#include <Arduino_GFX_Library.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <NimBLEDevice.h>
#include <LittleFS.h>
#include "mbedtls/base64.h"
#include "pins.h"
#include "characters.h"
#include "qr_regalo.h"                      // il QR dell'ultimo passo del tutorial (tools/make_qr_header.py)
#include <Fonts/FreeSans9pt7b.h>          // font dei consumi (Free Sans, dalla libreria Adafruit GFX)
#include <Fonts/FreeSansBold9pt7b.h>
#include <Fonts/FreeSansBold12pt7b.h>

// ---- da regolare ----
#define ROTATION      1             // 1 = orizzontale 320x240; 3 = orizzontale capovolto; 0 = verticale
// Orientamento, un quarto di giro alla volta (menu "Ruota schermo" o campo "ro" dall'app; NVS "rot4"):
// 0 orizzontale, 1 verticale, 2 orizzontale capovolto, 3 verticale capovolto
int rotIdx = 0;
int curRot() { static const uint8_t R[4] = {1, 2, 3, 0}; return R[rotIdx & 3]; }
#define BRIGHTNESS    230           // retroilluminazione 0-255 (alta: deve leggersi anche di giorno, nel case)
#define CELL_BIG     10             // pixel per cella al massimo (scende se l'animazione e grande o manca memoria)
#define UP_SHIFT      10            // senza la scheda dei consumi: di quanti pixel il personaggio sta piu in alto del centro
#define CARD_Y         4            // la scheda dei consumi sta IN ALTO
#define CARD_H        96            // altezza della scheda dei consumi
#define CARD_COL  0x18E3            // grigio scuro neutro (lo sfondo e sempre nero, senza colori del tema)
#define ANIM_MS        5000         // Giro: durata di ogni animazione
#define BLACK_MS       2000         // Giro: nero tra due animazioni
#define WELCOME_MS    60000         // a ogni accensione: un minuto di benvenuto
#define WAKE_MS       60000         // un tocco: un minuto di scene (ogni tocco lo fa ripartire)
#define WAKE_SCENE_MS 12000         // ...una scena nuova ogni 12 s
#define EYES_MS        6000         // Compagnia: quanto restano gli occhietti
#define BREAK_EVERY_MS (30UL * 60 * 1000)   // Compagnia: la pausa ogni 30 minuti
#define BATT_LOW_MV    3500         // sotto 3,5 V di batteria: niente occhietti periodici
#define CARD_EVERY_MS 35000         // con le scritte: i consumi si vedono almeno ogni 35 s
#define MN_H             28        // la riga in basso con il significato dell'animazione
#define APP_TIMEOUT_MS 90000        // l'app e considerata collegata se ha scritto negli ultimi 90 s
#define ALERT_MS      20000         // quanto resta un avviso se non lo chiudi
#define SWIPE_RAW       900         // quanto deve scorrere il dito (valori grezzi 0-4095) per essere uno scorrimento
#define HORIZ_IS_RAW_Y    1         // in orizzontale lo scorrimento da sinistra a destra e la variazione di Y grezzo
#define HORIZ_SIGN        1         // metti -1 se lo scorrimento verso destra risulta "sinistra"
#define VERT_SIGN         1         // metti -1 se lo scorrimento verso il basso risulta "alto"
// -----------------------

Arduino_DataBus *bus = new Arduino_ESP32SPI(LCD_DC, LCD_CS, LCD_SCK, LCD_MOSI, GFX_NOT_DEFINED, HSPI);
Arduino_GFX *gfx = new Arduino_ST7789(bus, GFX_NOT_DEFINED, 0, false, LCD_W, LCD_H);
Preferences prefs;
int SW = 0, SH = 0;
bool portrait() { return SH > SW; }          // in verticale: consumi e scritta insieme, menu con i pulsanti in basso

// ---------- colori dello schermo: inversione + ordine, 4 combinazioni (tasto BOOT) ----------
int colorMode = 1;                           // 0: normale BGR, 1: invertito BGR, 2: invertito RGB, 3: normale RGB (Freenove: 1)
void applyColorMode() {
  bool inv = (colorMode == 1 || colorMode == 2), bgr = (colorMode == 0 || colorMode == 1);
  gfx->invertDisplay(inv);
  static const uint8_t madctl[4] = {0x00, 0x60, 0xC0, 0xA0};
  bus->beginWrite();
  bus->writeC8D8(0x36, madctl[curRot() & 3] | (bgr ? 0x08 : 0x00));
  bus->endWrite();
}
// Le stesse impostazioni dello schermo che usa Freenove (libreria TFT_eSPI, ST7789_Init.h). La libreria Arduino_GFX ne usa
// altre: LCMCTRL = 0x2C scambia di nascosto rosso e blu, e gamma e tensioni diverse fanno i colori sbiaditi.
void panelLikeFreenove() {
  auto cmd = [](uint8_t c, std::initializer_list<uint8_t> d) {
    bus->beginWrite(); bus->writeCommand(c); for (uint8_t v : d) bus->write(v); bus->endWrite();
  };
  cmd(0xB6, {0x0A, 0x82});
  cmd(0xB0, {0x00, 0xE0});                              // RAMCTRL
  cmd(0x3A, {0x55});                                    // 16 bit per pixel
  cmd(0xB2, {0x0C, 0x0C, 0x00, 0x33, 0x33});            // PORCTRL
  cmd(0xB7, {0x35});                                    // GCTRL
  cmd(0xBB, {0x28});                                    // VCOMS
  cmd(0xC0, {0x0C});                                    // LCMCTRL (senza lo scambio rosso/blu)
  cmd(0xC2, {0x01, 0xFF});                              // VDVVRHEN
  cmd(0xC3, {0x10});                                    // VRHS
  cmd(0xC4, {0x20});                                    // VDVSET
  cmd(0xC6, {0x0F});                                    // FRCTR2
  cmd(0xD0, {0xA4, 0xA1});                              // PWCTRL1
  cmd(0xE0, {0xD0, 0x00, 0x02, 0x07, 0x0A, 0x28, 0x32, 0x44, 0x42, 0x06, 0x0E, 0x12, 0x14, 0x17});   // gamma +
  cmd(0xE1, {0xD0, 0x00, 0x02, 0x07, 0x0A, 0x28, 0x31, 0x54, 0x47, 0x0E, 0x1C, 0x17, 0x1B, 0x1E});   // gamma -
}
void backlight(int level) { analogWrite(LCD_BL, level); }
// Testo centrato, sempre in Free Sans (lo stesso carattere in tutto lo schermo). y = riga di base. Se non ci sta,
// passa al carattere piu piccolo. Rende la larghezza usata.
int textC(const char *t, int y, const GFXfont *f, uint16_t col, int maxW = 0) {
  int16_t bx, by; uint16_t bw, bh;
  gfx->setTextSize(1); gfx->setFont(f);
  gfx->getTextBounds(t, 0, 0, &bx, &by, &bw, &bh);
  if (maxW && (int)bw > maxW && f != &FreeSans9pt7b) {
    f = (f == &FreeSansBold12pt7b) ? &FreeSansBold9pt7b : &FreeSans9pt7b;
    gfx->setFont(f); gfx->getTextBounds(t, 0, 0, &bx, &by, &bw, &bh);
  }
  gfx->setTextColor(col);
  gfx->setCursor((gfx->width() - (int)bw) / 2 - bx, y); gfx->print(t);
  gfx->setFont((const GFXfont *)nullptr);
  return bw;
}
bool restDim = false;
int lightOn() { return restDim ? BRIGHTNESS / 4 : BRIGHTNESS; }

// ---------- personaggi ----------
int ci = 0;                                  // personaggio in uso
const Character &C() { return CHARACTERS[ci]; }

// Mascotte fatte dall'app con le GIF: file .dba nella flash (LittleFS), uno per animazione, "/<personaggio>~<animazione>.dba".
// Con una di queste in uso ("ext"), le animazioni che ha si leggono dal file; le altre (e gli occhi) sono quelle di Clawd.
bool fsOk = false;
char extChar[16] = "";
Anim extAnim;
char extName[24] = "";
uint8_t *extBuf = nullptr;
String dbaPath(const char *id) { String s = "/" + String(id) + ".dba"; s.replace("/", "~"); s.setCharAt(0, '/'); return s; }
bool extHas(const char *ch) {
  if (!fsOk) return false;
  String pre = String(ch) + "~";
  File root = LittleFS.open("/");
  for (File f = root.openNextFile(); f; f = root.openNextFile()) if (String(f.name()).startsWith(pre)) return true;
  return false;
}
const Anim *loadExt(const char *name) {           // .dba -> Anim in memoria (formato in deskbuddy/gif_anim.py)
  if (!extChar[0] || !fsOk) return nullptr;
  char want[24]; strlcpy(want, name, sizeof(want));
  char id[48]; snprintf(id, sizeof(id), "%s/%s", extChar, want);
  File f = LittleFS.open(dbaPath(id), "r");
  if (!f) return nullptr;
  size_t sz = f.size();
  uint8_t *buf = (uint8_t *)malloc(sz);
  if (!buf) { f.close(); return nullptr; }
  f.read(buf, sz); f.close();
  int n = buf[10] | buf[11] << 8, w = buf[6], h = buf[7];
  if (sz < 76 || memcmp(buf, "DBA1", 4) || w < 1 || h < 1 || n < 1 || 72 + 2 * n + (size_t)n * ((w * h + 1) / 2) > sz) { free(buf); return nullptr; }
  uint32_t tot = 0;
  for (int k = 0; k < n; k++) tot += buf[72 + 2 * k] | buf[73 + 2 * k] << 8;
  if (extBuf) free(extBuf);
  extBuf = buf;
  strlcpy(extName, want, sizeof(extName));
  extAnim.name = extName; extAnim.w = w; extAnim.h = h; extAnim.frames = n;
  extAnim.hold_ms = (uint16_t)max((uint32_t)20, tot / (uint32_t)n);
  extAnim.pingpong = (buf[15] & 0x80) ? 1 : 0;
  extAnim.pal = (const uint16_t *)(buf + 40); extAnim.data = buf + 72 + 2 * n;
  return &extAnim;
}

const Anim *findAnim(const char *name) {
  const Anim *e = loadExt(name);
  if (e) return e;
  for (int i = 0; i < C().n; i++) if (strcmp(C().anims[i].name, name) == 0) return &C().anims[i];
  for (int i = 0; i < CHARACTERS[0].n; i++) if (strcmp(CHARACTERS[0].anims[i].name, name) == 0) return &CHARACTERS[0].anims[i];
  return &C().anims[0];
}
int charIndex(const char *id) {
  for (int i = 0; i < CHARACTER_COUNT; i++) if (strcmp(CHARACTERS[i].id, id) == 0) return i;
  return -1;
}

// ---------- tema dell'app (campo "th": 11 colori esadecimali) ----------
struct Theme { uint16_t bg, cards, text, text2, accent, green, amber, red, track, mascot, eyes; };
Theme TH = {0x0000, 0x18E3, 0xFFDE, 0xB575, 0xDBAA, 0x7C6B, 0xDBAA, 0xC1C5, 0x2144, 0xDBAA, 0x1082};
uint16_t hex565(const char *h) {
  auto v = [](char c) { return c <= '9' ? c - '0' : (c | 32) - 'a' + 10; };
  int r = v(h[0]) * 16 + v(h[1]), g = v(h[2]) * 16 + v(h[3]), b = v(h[4]) * 16 + v(h[5]);
  return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3);
}
void parseTheme(const char *th) {
  if (!th || strlen(th) < 66) return;
  uint16_t *f = &TH.bg;
  for (int i = 0; i < 11; i++) f[i] = hex565(th + i * 6);
}

// ---------- consumi: come nell'app (nome, quanto manca, percentuale grande, barra) ----------
bool usageOk = false;
int usageS = 0, usageW = 0, usageSr = -1, usageWr = -1;
bool portrait();
void fmtReset(int m, char *out) {
  const char *pre = portrait() ? "" : "azzera ";        // in verticale la riga e piu stretta: solo il tempo
  if (m < 0) out[0] = 0;
  else if (m < 60) sprintf(out, "%s%d min", pre, m);
  else if (m < 1440) sprintf(out, "%s%dh %02dm", pre, m / 60, m % 60);
  else sprintf(out, "%s%dg %dh", pre, m / 1440, (m % 1440) / 60);
}
void drawBlock(int y, const char *name, int pct, int resetMin) {
  uint16_t col = pct >= 85 ? TH.red : pct >= 60 ? TH.amber : TH.green;
  gfx->fillRect(12, y - 1, SW - 24, 34, CARD_COL);
  int16_t bx, by; uint16_t bw, bh;
  gfx->setFont(&FreeSansBold9pt7b); gfx->setTextSize(1); gfx->setTextColor(TH.text);
  gfx->getTextBounds(name, 0, 0, &bx, &by, &bw, &bh);
  gfx->setCursor(16, y + 16); gfx->print(name);
  char buf[24]; sprintf(buf, "%d%%", pct);
  gfx->setFont(&FreeSansBold12pt7b);
  gfx->getTextBounds(buf, 0, 0, &bx, &by, &bw, &bh);
  int pw = bw;
  gfx->setCursor(SW - 16 - pw - bx, y + 18); gfx->print(buf);
  char rs[24]; fmtReset(resetMin, rs);
  gfx->setFont(&FreeSans9pt7b); gfx->setTextColor(TH.text2);
  gfx->getTextBounds(name, 0, 0, &bx, &by, &bw, &bh);              // (la larghezza del nome nel suo font la ricalcoliamo)
  gfx->setFont(&FreeSansBold9pt7b);
  gfx->getTextBounds(name, 0, 0, &bx, &by, &bw, &bh);
  int nameW = bw;
  gfx->setFont(&FreeSans9pt7b);
  int rx = 16 + nameW + 10, limit = SW - 16 - pw - 8;              // fin dove puo arrivare senza toccare la percentuale
  for (int k = 0; k < 3 && rs[0]; k++) {
    gfx->getTextBounds(rs, 0, 0, &bx, &by, &bw, &bh);
    if (rx + (int)bw <= limit) break;
    char *sp = strrchr(rs, ' ');                                   // via l'ultima parte: "16h 27m" -> "16h"
    if (sp) *sp = 0; else rs[0] = 0;
  }
  gfx->setCursor(rx, y + 16); gfx->print(rs);
  gfx->setFont((const GFXfont *)nullptr);
  int x0 = 16, w = SW - 32;
  gfx->fillRoundRect(x0, y + 25, w, 8, 4, TH.track);
  if (pct > 0) gfx->fillRoundRect(x0, y + 25, max(8, w * min(pct, 100) / 100), 8, 4, col);
}
bool withCard = false, cardNext = false;     // le animazioni alternano: una con la scheda dei consumi in alto, una senza (piu grande)
void drawUsage() {                           // scheda con gli angoli arrotondati, in alto, come nell'app
  if (!usageOk || !withCard) return;
  gfx->fillRoundRect(6, CARD_Y, SW - 12, CARD_H, 12, CARD_COL);
  drawBlock(CARD_Y + 11, "Sessione", usageS, usageSr);
  drawBlock(CARD_Y + 52, "Settimana", usageW, usageWr);
}

// ---------- la riga del significato (campo "mn"): sotto il personaggio, cosa vuol dire quello che fa ----------
char mnText[40] = "";
bool menuOpen = false;                       // il menu della scheda (si apre scorrendo; codice piu sotto)
char pendPlay[24] = "", pendMn[40] = "";
enum { MI_CHAR, MI_MODE, MI_ROT, MI_TUT, MI_OFF, MI_CLOSE, MI_N };
// righe del menu: Personaggio e Modalita sono alte (nome sopra, scelta sotto: le scelte lunghe non si sovrappongono)
// (tutto un po' verso l'interno: il bordo del case copre qualche millimetro dello schermo e li i tocchi non arrivano)
const int MENU_RY[6] = {12, 56, 100, 132, 164, 196}, MENU_RH[6] = {40, 40, 28, 28, 28, 28};
#define MENU_ROW_Y(i) (MENU_RY[i])
#define MENU_ROW_H 0                                 // (l'altezza la sa drawMenuRow dalla riga)
uint32_t menuBtnUntil = 0;                  // il pulsante "Menu" dopo un tocco (fino a quando si vede)
void drawMenuBtn();
int tutStep = -1;                            // il tutorial di Clawd: passo in corso (-1 = spento)
bool mnVisible();
void startTutorial();
void rotateScreen(int idx, bool tellApp);
void drawMenuRow(int i, int y, int h);
void goSleep();
void prepareGift();
bool eyesJustShown = false;                  // l'ultima cosa mostrata erano gli occhietti (prima di dormire si salutano cosi)
bool smOn = true;                            // le scritte si possono spegnere dall'app (campo "sm", salvato)
bool mnVisible() { return mnText[0] && (smOn || tutStep >= 0); }
// Una "pillola" arrotondata come la scheda dei consumi: pallino nel colore del tema, testo in grassetto, prima lettera
// maiuscola. Il font ha solo i caratteri ASCII: le lettere accentate diventano la lettera semplice.
void mnClean(const char *in, char *out, size_t n) {
  size_t o = 0;
  for (const uint8_t *p = (const uint8_t *)in; *p && o + 1 < n; p++) {
    if (*p < 0x80) { out[o++] = *p; continue; }
    if (*p == 0xC3 && p[1]) {                                  // à è é ì ò ù (e maiuscole)
      uint8_t c = *++p & 0x1F;                                 // 0x80-0x9F maiuscole, 0xA0-0xBF minuscole
      const char *map = "AAAAAAACEEEEIIIIDNOOOOOxOUUUUYTs";
      char ch = map[c]; if (*p >= 0xA0 && ch >= 'A' && ch <= 'Z') ch += 32;
      out[o++] = ch; continue;
    }
    while ((p[1] & 0xC0) == 0x80) p++;                         // altri simboli: saltati
  }
  out[o] = 0;
  if (out[0] >= 'a' && out[0] <= 'z') out[0] -= 32;
}
// La riga deve stare dentro l'etichetta: grassetto se ci sta, se no normale, se no su due righe (si spezza a uno spazio
// vicino a meta). Mai il testo che va a capo da solo fuori dall'etichetta (succedeva in verticale, schermo largo 240).
int mnLines = 1;                             // quante righe servono alla frase in uso (1 o 2): il palco lascia lo spazio giusto
int mnHeight() { return mnLines == 2 ? 46 : MN_H; }
void mnLayout(const char *txt, const GFXfont *&font, char *l1, char *l2, size_t n) {
  int16_t bx, by; uint16_t bw, bh;
  int room = SW - 56;
  gfx->setTextSize(1); gfx->setTextWrap(false);
  strlcpy(l1, txt, n); l2[0] = 0;
  font = &FreeSansBold9pt7b; gfx->setFont(font); gfx->getTextBounds(txt, 0, 0, &bx, &by, &bw, &bh);
  if ((int)bw <= room) { mnLines = 1; return; }
  font = &FreeSans9pt7b; gfx->setFont(font); gfx->getTextBounds(txt, 0, 0, &bx, &by, &bw, &bh);
  if ((int)bw <= room) { mnLines = 1; return; }
  int len = strlen(txt), best = -1;                        // two lines: the space nearest the middle
  for (int i = 0; i < len; i++) if (txt[i] == ' ' && (best < 0 || abs(i - len / 2) < abs(best - len / 2))) best = i;
  if (best < 0) { mnLines = 1; return; }
  strlcpy(l1, txt, min((size_t)best + 1, n)); strlcpy(l2, txt + best + 1, n);
  mnLines = 2;
}
void drawMn(uint16_t bg) {
  if (!mnVisible()) return;
  char txt[40], l1[40], l2[40]; mnClean(mnText, txt, sizeof(txt));
  const GFXfont *font;
  mnLayout(txt, font, l1, l2, sizeof(l1));
  int h = mnHeight();
  gfx->fillRect(0, SH - h - 4, SW, h + 4, bg);
  int16_t bx, by; uint16_t bw, bh, bw2 = 0;
  gfx->setFont(font); gfx->getTextBounds(l1, 0, 0, &bx, &by, &bw, &bh);
  if (l2[0]) { int16_t x2, y2; uint16_t h2; gfx->getTextBounds(l2, 0, 0, &x2, &y2, &bw2, &h2); }
  int tw = max((int)bw, (int)bw2);
  int w = min(SW - 12, tw + 44), x = (SW - w) / 2, y = SH - h - 4;
  gfx->fillRoundRect(x, y, w, h, min(h / 2, 16), CARD_COL);
  gfx->fillCircle(x + 16, y + h / 2, 4, TH.accent);           // il pallino nel colore del tema
  gfx->setTextColor(TH.text);
  if (!l2[0]) { gfx->setCursor(x + 28 - bx, y + (h - (int)bh) / 2 - by); gfx->print(l1); }
  else {
    gfx->setCursor(x + 28, y + 19); gfx->print(l1);
    gfx->setCursor(x + 28, y + 38); gfx->print(l2);
  }
  gfx->setFont((const GFXfont *)nullptr);
}

// ---------- il palco di una animazione ----------
int CELL = CELL_BIG;
int offX = 0, offY = 0;                      // dove sta l'animazione sullo schermo
bool stageOk = false;
int lastDrawn = -1;                          // l'ultimo fotogramma disegnato: si ridisegnano solo le celle che cambiano
static inline uint8_t cellAt(const uint8_t *fr, int i) {
  uint8_t v = pgm_read_byte(fr + (i >> 1));
  return (i & 1) ? (v & 0x0F) : (v >> 4);
}
void freeStage() { stageOk = false; lastDrawn = -1; }
// la cella piu grande che sta nello schermo (e sotto la scheda dei consumi, se c'e), centrata
void makeStage(const Anim &a) {
  freeStage();
  int top = withCard ? CARD_Y + CARD_H + 4 : tutStep >= 0 ? 24 : 4;   // nel tutorial: in alto la riga "Tutorial 3/9"
  if (mnVisible()) { char t[40], a1[40], a2[40]; const GFXfont *f; mnClean(mnText, t, sizeof(t)); mnLayout(t, f, a1, a2, sizeof(a1)); }
  int bottom = (mnVisible() && (!withCard || portrait())) ? mnHeight() + 10 : 0;   // la riga del significato: solo senza i consumi (l'animazione si stringe un po')
  int room = SH - top - 4 - bottom;
  for (int c = CELL_BIG; c >= 3; c--) {
    int w = a.w * c, h = a.h * c;
    if (w > SW - 8 || h > room) continue;
    CELL = c; stageOk = true;
    offX = (SW - w) / 2;
    offY = withCard ? top + (room - h) / 2 : max(top, (SH - bottom - h) / 2 - (bottom ? 0 : UP_SHIFT));
    return;
  }
}
// Disegna solo le celle diverse dal fotogramma precedente, direttamente sullo schermo: pochi byte per volta, niente
// blocco grande che si vede a pezzi ("triangolini").
void drawFrame(const Anim &a, int k) {
  if (!stageOk) return;
  const uint8_t *fr = a.data + (size_t)k * ((a.w * a.h + 1) / 2);
  const uint8_t *pr = lastDrawn >= 0 ? a.data + (size_t)lastDrawn * ((a.w * a.h + 1) / 2) : nullptr;
  gfx->startWrite();
  for (int y = 0; y < a.h; y++) {
    int x = 0;
    while (x < a.w) {
      int i = y * a.w + x;
      uint8_t v = cellAt(fr, i), p = pr ? cellAt(pr, i) : 0;
      if (v == p) { x++; continue; }
      int x2 = x + 1;
      while (x2 < a.w) {
        int j = y * a.w + x2;
        if (cellAt(fr, j) != v || (pr ? cellAt(pr, j) : 0) == v) break;
        x2++;
      }
      gfx->writeFillRect(offX + x * CELL, offY + y * CELL, (x2 - x) * CELL, CELL, v ? pgm_read_word(a.pal + v) : 0);
      x = x2;
    }
  }
  gfx->endWrite();
  lastDrawn = k;
}
int pingpong(int step, int n) {              // 0,1,..,n-1,n-2,..,1,0,1,..
  if (n < 3) return step % n;
  int p = step % (2 * n - 2);
  return p < n ? p : 2 * n - 2 - p;
}

// ---------- gli occhi: stessa forma e colori del personaggio, disegnati lisci in un'immagine e mandati insieme ----------
Arduino_Canvas *eyeBand = nullptr;
int bandX = 0, bandY = 0, bandW = 0, bandH = 0, lastEyeKey = -1;
bool eyesCard = false;                       // in verticale: occhietti in un riquadro sotto i consumi
float gx = 0;
void freeEyes() { if (eyeBand) { delete eyeBand; eyeBand = nullptr; } }
// "Faccia": solo gli occhi, su nero (niente viso colorato dietro). Occhi scuri diventano chiari, se no sul nero non si vedono.
uint16_t eyeColour(const Face &f) {
  uint16_t c = f.eye;
  int r = (c >> 11) << 3, g = ((c >> 5) & 0x3F) << 2, b = (c & 0x1F) << 3;
  (void)r; (void)g; (void)b;
  return c;                                  // (meglio come prima, il viso colorato con gli occhi del personaggio)
}
void startEyesScene() {
  freeStage(); freeEyes();
  eyesCard = portrait() && usageOk && tutStep < 0 && cardNext;
  if (portrait()) cardNext = !eyesCard;
  if (eyesCard) {                                            // consumi in alto, gli occhietti in un riquadro del colore del viso
    gfx->fillScreen(0);
    withCard = true; drawUsage();
    if (mnVisible()) { char t[40], a1[40], a2[40]; const GFXfont *f; mnClean(mnText, t, sizeof(t)); mnLayout(t, f, a1, a2, sizeof(a1)); }
    int top = CARD_Y + CARD_H + 6, bottom = SH - 6 - (mnVisible() ? mnHeight() + 6 : 0);
    gfx->fillRoundRect(10, top, SW - 20, bottom - top, 18, C().face.bg);   // il viso, in un riquadro sotto i consumi
    bandX = 18; bandW = SW - 36; bandY = top + 8; bandH = bottom - top - 16;
  } else {
    withCard = false;
    gfx->fillScreen(C().face.bg);
    bandX = 0; bandW = SW; bandH = (int)(SH * 0.62f); bandY = (int)(SH * 0.46f) - bandH / 2;
  }
  eyeBand = new Arduino_Canvas(bandW, bandH, gfx, bandX, bandY);
  if (!eyeBand->begin(GFX_SKIP_OUTPUT_BEGIN)) { delete eyeBand; eyeBand = nullptr; }
  lastEyeKey = -1; gx = 0;
}
void eyesFrame(uint32_t t) {
  if (!eyeBand) return;
  const Face &f = C().face;
  uint32_t bp = t % 3400;                    // una strizzata ogni 3,4 secondi
  float close = bp > 3200 ? 1.0f - fabsf(2.0f * ((bp - 3200) / 200.0f) - 1.0f) : 0.0f;
  uint32_t gp = t % 6500;                    // ogni tanto guarda di lato
  float target = (gp > 2200 && gp < 3400) ? -1 : (gp > 4600 && gp < 5800) ? 1 : 0;
  gx += (target - gx) * 0.12f;
  int key = (int)(close * 20) * 1000 + (int)(gx * 40) + 500;
  if (key == lastEyeKey) return;             // niente da ridisegnare: niente sfarfallio
  lastEyeKey = key;
  float u = eyesCard ? min(bandW, bandH) * 1.05f : (float)min(SW, SH);   // occhi grandi; in orizzontale come sempre (u = 240)
  bool pup = f.hasPupil;
  float ew = pup ? u * 0.22f : u * 0.20f, eh = pup ? u * 0.31f : u * 0.29f;
  float cx = bandW / 2 + gx * u * 0.05f, cy = eyesCard ? bandH / 2.0f : SH * 0.46f - bandY, gap = bandW * 0.42f;
  eyeBand->fillScreen(f.bg);
  uint16_t ec = eyeColour(f);
  bool lit = ec != f.eye;                    // occhi resi chiari: niente riflesso chiaro dentro (non si vedrebbe)
  for (int side = -1; side <= 1; side += 2) {
    float ex = cx + side * gap / 2, hh = max(u * 0.012f, eh * (1 - close * 0.92f));
    eyeBand->fillRoundRect((int)(ex - ew / 2), (int)(cy - hh / 2), (int)ew, (int)hh, (int)(min(ew, hh) / 2), ec);
    if (pup && close < 0.5f) eyeBand->fillCircle((int)(ex + gx * ew * 0.2f), (int)cy, (int)(u * 0.06f), f.pupil);
    else if (!pup && !lit && close < 0.4f) eyeBand->fillCircle((int)(ex - ew * 0.2f), (int)(cy - hh * 0.22f), max(2, (int)(ew * 0.13f)), 0xF7BE);
  }
  eyeBand->flush();
}

// ---------- scena in corso ----------
enum Scene { S_NONE, S_ANIM, S_EYES, S_BLACK, S_OFF, S_ALERT };
Scene scene = S_NONE;
const Anim *cur = nullptr;
uint32_t sceneStart = 0, frameAt = 0;
int stepNo = 0;
bool bounce = true;

void setScene(Scene s, const Anim *a = nullptr) {
  scene = s; cur = a; sceneStart = frameAt = millis(); stepNo = 0;
  if (s == S_ANIM) {
    gfx->fillScreen(0);                                   // sfondo sempre nero
    // Consumi in alto o scritta in basso (insieme non c'e posto). Una scena con la scritta la mostra, ma i consumi
    // tornano almeno ogni CARD_EVERY_MS; le scene senza scritta alternano come prima.
    static uint32_t lastCardAt = 0;
    bool hasMn = mnVisible();
    if (portrait()) withCard = usageOk && tutStep < 0 && cardNext;    // in verticale c'e posto: consumi e scritta insieme
    else withCard = usageOk && tutStep < 0 && (hasMn ? (lastCardAt == 0 || millis() - lastCardAt >= CARD_EVERY_MS) : cardNext);
    cardNext = !withCard;
    if (withCard) lastCardAt = millis();
    makeStage(*a);
    bounce = strcmp(a->name, "sleep") != 0 && strcmp(a->name, "walking") != 0 || a->pingpong;
    backlight(lightOn());
    drawUsage();
    if (!withCard || portrait()) drawMn(0);
    if (menuBtnUntil > millis()) drawMenuBtn();          // dopo un tocco il pulsante Menu resta                           // con i consumi in alto non c'e posto: la frase va nella scena dopo
    Serial.printf("anim: %s/%s (celle da %d px)%s%s\n", a == &extAnim ? extChar : C().id, a->name, CELL,
                  withCard ? " +consumi" : "", hasMn && (!withCard || portrait()) ? " +scritta" : "");
  } else if (s == S_EYES) {
    startEyesScene(); backlight(lightOn());                    // gli occhi riempiono tutto (in verticale, a turni, sotto i consumi)
    drawMn(eyesCard ? 0 : C().face.bg);
    if (menuBtnUntil > millis()) drawMenuBtn();
    Serial.printf("occhi: %s\n", C().id);
  } else if (s == S_BLACK) {                                     // nero = schermo spento (Giro, Compagnia)
    freeStage(); freeEyes(); gfx->fillScreen(0); backlight(0);
    Serial.println("nero");
  } else if (s == S_OFF) {
    freeStage(); freeEyes(); gfx->fillScreen(0); backlight(0);
    Serial.println("schermo spento");
  }
}
void tickScene(uint32_t now) {
  if (scene == S_ANIM && cur && now - frameAt >= cur->hold_ms) {
    frameAt = now;
    drawFrame(*cur, bounce ? pingpong(stepNo, cur->frames) : stepNo % cur->frames);
    stepNo++;
  } else if (scene == S_EYES && now - frameAt >= 33) {
    frameAt = now;
    eyesFrame(now - sceneStart);
  }
}
// I nomi dei personaggi (stesso ordine di CHARACTERS: clawd, robot, cats, dogs, penguins, pandas) e il personaggio "A caso"
const char *NICK[] = {"Clawd", "Bullone", "Miele", "Biscotto", "Nevio", "Bao", "Chiaretta"};
const int NICK_N = sizeof(NICK) / sizeof(NICK[0]);
const char *nick() { return ci >= 0 && ci < NICK_N && !extChar[0] ? NICK[ci] : C().name; }
bool charRandom = false;                     // a ogni scena un personaggio diverso (salvato in NVS, "chr")
void reply(const char *s);
bool appConnected();
extern int tutStep;
void showByName(const char *name) {
  bool anim = strcmp(name, "black") != 0 && strcmp(name, "face") != 0;
  if (anim && charRandom && tutStep < 0 && CHARACTER_COUNT > 1) {   // A caso: ogni scena nuova con un altro personaggio
    int n; do { n = random(CHARACTER_COUNT); } while (n == ci);
    ci = n; extChar[0] = 0;
    if (appConnected()) { char b[64]; snprintf(b, sizeof(b), "{\"pick\":{\"ch\":\"%s\"}}", C().id); reply(b); }   // l'app segue
  }
  if (strcmp(name, "black") == 0) setScene(S_BLACK);                // l'app manda il nero tra due animazioni (modalita Giro)
  else if (strcmp(name, "face") == 0) setScene(S_EYES); else setScene(S_ANIM, findAnim(name));
}

// ---------- tocco ----------
uint16_t xpt(uint8_t cmd) {
  digitalWrite(TP_CS, LOW);
  for (int i = 7; i >= 0; i--) {
    digitalWrite(TP_DIN, (cmd >> i) & 1);
    digitalWrite(TP_CLK, HIGH); delayMicroseconds(1);
    digitalWrite(TP_CLK, LOW);  delayMicroseconds(1);
  }
  uint16_t v = 0;
  for (int i = 0; i < 16; i++) {
    digitalWrite(TP_CLK, HIGH); delayMicroseconds(1);
    v = (v << 1) | digitalRead(TP_DOUT);
    digitalWrite(TP_CLK, LOW);  delayMicroseconds(1);
  }
  digitalWrite(TP_CS, HIGH);
  return (v >> 3) & 0x0FFF;
}
// pressione del tocco (Z1/Z2 dell'XPT2046): piu e alta, piu il dito preme. Serve a capire tocchi deboli o falsi.
int touchPressure() {
  int z1 = xpt(0xB0), z2 = xpt(0xC0);
  return max(0, z1 + 4095 - z2);
}
bool readTouch(int &x, int &y) {
  if (digitalRead(TP_IRQ) == HIGH) return false;
  int sx = 0, sy = 0;
  for (int i = 0; i < 3; i++) { sx += xpt(0xD0); sy += xpt(0x90); }
  x = sx / 3; y = sy / 3;
  return true;
}

// ---------- Bluetooth LE: stesso JSON della USB (una scrittura su RX = un messaggio, le risposte sono notifiche su TX) ----------
#define BLE_SERVICE "4c41555a-4465-7669-6365-000000000001"
#define BLE_RX      "4c41555a-4465-7669-6365-000000000002"
#define BLE_TX      "4c41555a-4465-7669-6365-000000000003"
// senza questo il core Arduino libera la memoria del Bluetooth all'avvio e NimBLEDevice::init() fa riavviare la scheda
extern "C" bool btInUse() { return true; }     // core Arduino 2/3
extern "C" bool bleInUse(void) { return true; } // core Arduino 4
struct BleMsg { uint16_t n; char s[514]; };
QueueHandle_t bleQ = nullptr;
NimBLECharacteristic *bleTx = nullptr;
volatile bool bleConnected = false;

class BleServerCb : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer *) override { bleConnected = true; }
  void onDisconnect(NimBLEServer *) override { bleConnected = false; NimBLEDevice::startAdvertising(); }
};
class BleRxCb : public NimBLECharacteristicCallbacks {
  void onWrite(NimBLECharacteristic *c) override {         // gira nel task del Bluetooth: qui si copia e basta, il disegno lo fa loop()
    std::string v = c->getValue();
    BleMsg m; m.n = min((size_t)v.size(), sizeof(m.s) - 1);
    memcpy(m.s, v.data(), m.n); m.s[m.n] = 0;
    if (bleQ) xQueueSend(bleQ, &m, 0);
  }
};
void bleBegin() {
  bleQ = xQueueCreate(4, sizeof(BleMsg));
  NimBLEDevice::init("Desk Buddy");
  NimBLEDevice::setMTU(517);
  NimBLEServer *srv = NimBLEDevice::createServer();
  srv->setCallbacks(new BleServerCb());
  NimBLEService *svc = srv->createService(BLE_SERVICE);
  NimBLECharacteristic *rx = svc->createCharacteristic(BLE_RX, NIMBLE_PROPERTY::WRITE | NIMBLE_PROPERTY::WRITE_NR, 512);
  rx->setCallbacks(new BleRxCb());
  bleTx = svc->createCharacteristic(BLE_TX, NIMBLE_PROPERTY::NOTIFY | NIMBLE_PROPERTY::READ);
  svc->start();
  NimBLEAdvertising *adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(BLE_SERVICE);
  adv->setScanResponse(true);
  adv->setMinInterval(32);                 // un annuncio ogni 20-30 ms: Windows ascolta poco (radio divisa con mouse, casse...)
  adv->setMaxInterval(48);
  adv->start();
}
// le risposte all'app: sulla USB e, se c'e, sul Bluetooth
void reply(const char *s) {
  Serial.println(s);
  if (bleConnected && bleTx) { bleTx->setValue((const uint8_t *)s, strlen(s)); bleTx->notify(); }
}

// ---------- il comportamento ----------
uint32_t lastMsgAt = 0, touchUntil = 0, alertUntil = 0, labelUntil = 0;
bool appConnected() { return lastMsgAt && millis() - lastMsgAt < APP_TIMEOUT_MS; }
bool touchActive() { return touchUntil && millis() < touchUntil; }

// "a caso" senza ripetizioni: si pesca da un sacchetto rimescolato; finito, si rimescola (la prima non e mai uguale all'ultima uscita)
template <int N> struct Bag {
  uint8_t order[N]; int pos = N, last = -1;
  int next() {
    if (pos >= N) {
      for (int i = 0; i < N; i++) order[i] = i;
      for (int i = N - 1; i > 0; i--) { int j = random(i + 1); uint8_t t = order[i]; order[i] = order[j]; order[j] = t; }
      if (N > 1 && order[0] == last) { int j = 1 + random(N - 1); uint8_t t = order[0]; order[0] = order[j]; order[j] = t; }
      pos = 0;
    }
    last = order[pos];
    return order[pos++];
  }
};

// ---------- da sola (nessun messaggio dall'app da 90 s, o mai collegata: e cosi che arriva il regalo) ----------
//  Benvenuto a ogni accensione (1 minuto), poi la modalita salvata: Compagnia (predefinita) o Giro.
//  Tocco = 1 minuto di scene; scorrimento orizzontale = personaggio; verticale = Compagnia <-> Giro.
const char *TOUCH_ANIMS[] = {"walking", "crab_walking", "waving", "jumping", "jumping_happy", "pointing", "dancing", "laptop",
                             "cloud", "racing_car", "trumpet", "basketball", "skateboard", "soccer", "sailing"};
Bag<15> touchBag;
int offMode = 0;                             // da sola: 0 = Tranquilla, 1 = Giro, 2 = A caso (salvata in NVS)
#define RANDOM_MS  5000                      // A caso: una scena nuova ogni 5 s
int lv = 3;                                  // vivacita: quanto spesso gli occhietti (salvata in NVS)
bool bpOn = true;                            // Compagnia: la pausa ogni 50 minuti (salvata in NVS)
int ohStart = 0, ohEnd = 24;                 // orario attivo (salvato in NVS)
long long tsBase = 0; uint32_t tsAt = 0;     // l'ora locale mandata dall'app ("ts"), tenuta finche la scheda resta accesa
uint32_t welcomeUntil = 0, wakeUntil = 0, nextScene = 0, nextEyes = 0, nextBreak = 0, stepEnd = 0;
int breakStep = -1, welcomeStep = 0;
uint32_t battMv = 0, battAt = 0;
bool wasConnected = false, waking = false;

bool timeKnown() { return tsBase > 0; }
int hourNow() { return (int)(((tsBase + (long long)((millis() - tsAt) / 1000)) % 86400) / 3600); }
bool inHours() {
  if (!timeKnown() || ohStart == ohEnd || (ohStart == 0 && ohEnd >= 24)) return true;
  int h = hourNow();
  return ohStart < ohEnd ? (h >= ohStart && h < ohEnd) : (h >= ohStart || h < ohEnd);
}
bool lowBattery() { return battMv > 1000 && battMv < BATT_LOW_MV; }
uint32_t readBattMv() {                      // partitore 100k/100k: la tensione vera e il doppio; media di 8 letture
  uint32_t t = 0;
  for (int i = 0; i < 8; i++) t += analogReadMilliVolts(BAT_ADC);
  return t / 8 * 2;
}
int battPct() {                              // carica della LiPo dalla tensione (circa); -1 = nessuna batteria
  if (battMv < 2500) return -1;
  static const uint16_t mv[9] = {3300, 3500, 3600, 3700, 3800, 3900, 4000, 4100, 4200};
  static const uint8_t pc[9] = {0, 5, 15, 30, 50, 65, 80, 90, 100};
  if (battMv <= mv[0]) return 0;
  for (int i = 1; i < 9; i++)
    if (battMv < mv[i]) return pc[i - 1] + (pc[i] - pc[i - 1]) * (int)(battMv - mv[i - 1]) / (mv[i] - mv[i - 1]);
  return 100;
}
void sendBattery() {                         // all'app: {"bat":78,"mv":3912}
  char b[48]; snprintf(b, sizeof(b), "{\"bat\":%d,\"mv\":%u}", battPct(), (unsigned)battMv); reply(b);
}
uint32_t eyesGap() {                         // minuti fra due occhietti, secondo la vivacita (come nell'app)
  static const uint8_t lo[6] = {6, 15, 10, 6, 4, 3}, hi[6] = {15, 25, 20, 15, 10, 6};
  int k = constrain(lv, 1, 5);
  return (uint32_t)random(lo[k] * 60, hi[k] * 60 + 1) * 1000UL;
}
// Frasi diverse per lo stesso momento (come nell'app, deskbuddy/phrases.py): mai la stessa due volte di fila
const char *BREAK_PH[] = {"Pausa? Alzati e bevi acqua", "Sgranchisci le gambe", "Un bicchiere d'acqua?", "Riposa gli occhi un attimo",
                          "Alzati e fai due passi", "Guarda lontano per un po'", "Respira, fai una pausa", "Stiracchiati un momento",
                          "Apri la finestra?", "Muovi un po' le spalle"};
const char *BACK_PH[] = {"Bentornato!", "Eccoti di nuovo!", "Si riparte!", "Pronto?"};
const char *EYES_PH[] = {"ti tengo compagnia", "sono qui", "ti guardo lavorare", "ciao!", "tutto bene?"};
template <size_t N> const char *phrase(const char *(&list)[N]) {
  static const void *lastList = nullptr; static int last = -1;
  int i = random(N);
  if (lastList == (const void *)list && i == last && N > 1) i = (i + 1) % N;
  lastList = list; last = i;
  return list[i];
}
void showWith(const char *name, const char *mn) {
  eyesJustShown = strcmp(name, "face") == 0; strlcpy(mnText, mn, sizeof(mnText)); showByName(name); }
void resetOffMode() {                        // si (ri)comincia la modalita da sola
  uint32_t now = millis();
  nextEyes = now + eyesGap(); nextBreak = now + BREAK_EVERY_MS; breakStep = -1; stepEnd = 0; nextScene = 0;
  mnText[0] = 0;
  if (offMode == 0) setScene(S_BLACK); else showWith(TOUCH_ANIMS[touchBag.next()], "");
}
void wake() { wakeUntil = millis() + WAKE_MS; nextScene = 0; welcomeUntil = 0; waking = true; }
#define RTC_QUIET_MAGIC 0x51E7u
RTC_DATA_ATTR uint32_t rtcQuiet = 0;         // = RTC_QUIET_MAGIC: dormiva in Tranquilla (si riprende da li, senza benvenuto)
RTC_DATA_ATTR uint32_t rtcEyesIn = 0, rtcBreakIn = 0;   // fra quanto (ms, dal risveglio) gli occhietti e la pausa
RTC_DATA_ATTR long long rtcTs = 0;           // l'ora (epoch locale) al risveglio previsto, se era nota
RTC_DATA_ATTR uint8_t rtcResting = 0;        // era in Tranquilla "da sola" (Giro/A caso dimenticati): resta cosi
RTC_DATA_ATTR uint8_t rtcQs = 0;             // la Tranquilla gliel'aveva affidata l'app (campo "qs")
// "qs" = 1 dall'app: Tranquilla a batteria (Bluetooth). La scheda la fa da sola e dorme fra occhietti e pause, anche con
// l'app collegata; si sveglia al massimo ogni 10 minuti per sentire se l'app vuole altro (un tocco: subito).
bool qsFlag = false;
void deepSleepNow(uint64_t timerMs);
// Da sola in Giro o A caso: se nessuno la tocca per "aq" minuti va in Tranquilla (la batteria dura); un tocco la riporta
int aqMin = 15;                              // dall'app (campo "aq", 0 = mai), salvato in NVS
uint32_t lastTouchAt = 0;
void quietSleep(uint32_t now, bool night, bool resting);
void offlineTick(uint32_t now) {
  if (now < welcomeUntil) {                                         // benvenuto: "Ciao!", poi scene tutte diverse a luce piena
    if (now >= nextScene) {
      if (welcomeStep++ == 0) { { char hi[40]; snprintf(hi, sizeof(hi), "Ciao! Sono %s", nick()); showWith("waving", hi); } nextScene = now + 3000; }
      else { showWith(TOUCH_ANIMS[touchBag.next()], ""); nextScene = now + 8000; }
    }
    return;
  }
  if (welcomeUntil) { welcomeUntil = 0; resetOffMode(); return; }
  if (now < wakeUntil) {                                            // dopo un tocco: un minuto di scene
    if (now >= nextScene) { showWith(TOUCH_ANIMS[touchBag.next()], ""); nextScene = now + WAKE_SCENE_MS; }
    return;
  }
  if (waking) { waking = false; resetOffMode(); return; }
  bool resting = offMode != 0 && aqMin > 0 && now - lastTouchAt >= (uint32_t)aqMin * 60000UL;
  int om = (resting || qsFlag) ? 0 : offMode;
  if (om == 2) {                                                    // A caso: una scena qualsiasi ogni 10 s, senza nero
    if (scene != S_ANIM || now - sceneStart >= RANDOM_MS) showWith(TOUCH_ANIMS[random(15)], "");
    return;
  }
  if (om == 1) {                                                    // Giro: 15 s di animazione, 5 di nero
    if (scene == S_ANIM && now - sceneStart >= ANIM_MS) setScene(S_BLACK);
    else if (scene == S_BLACK && now - sceneStart >= BLACK_MS) showWith(TOUCH_ANIMS[touchBag.next()], "");
    else if (scene != S_ANIM && scene != S_BLACK) showWith(TOUCH_ANIMS[touchBag.next()], "");
    return;
  }
  // Compagnia: spento; ogni tanto gli occhietti; ogni 50 minuti la pausa (circa un minuto)
  if (breakStep >= 0) {
    if (now < stepEnd) return;
    breakStep++;
    if (breakStep == 1) { showWith(random(2) ? "sailing" : "cloud", phrase(BREAK_PH)); stepEnd = now + 35000; }
    else if (breakStep == 2) { showWith("waving", phrase(BACK_PH)); stepEnd = now + 10000; }
    else { breakStep = -1; stepEnd = 0; mnText[0] = 0; setScene(S_BLACK); }
    return;
  }
  if (stepEnd) { if (now < stepEnd) return; stepEnd = 0; mnText[0] = 0; setScene(S_BLACK); return; }
  bool night = timeKnown() && !inHours();                           // di notte (se l'ora e nota): niente occhietti ne pause
  if (night) { nextEyes = max(nextEyes, now + 60000); nextBreak = max(nextBreak, now + 60000); }
  if (!night && bpOn && now >= nextBreak) {
    nextBreak = now + BREAK_EVERY_MS; breakStep = 0; stepEnd = now + 15000;
    showWith(TOUCH_ANIMS[random(15)], phrase(BREAK_PH));   // un'animazione a caso, non sempre la stessa
  } else if (!night && now >= nextEyes) {
    nextEyes = now + eyesGap();
    if (!lowBattery()) { showWith("face", phrase(EYES_PH)); stepEnd = now + EYES_MS; }
  } else if (scene != S_BLACK) { mnText[0] = 0; setScene(S_BLACK); }
  else quietSleep(now, night, resting);
}
// Tranquilla da sola, schermo nero da qualche secondo: invece di restare sveglia (decine di mA) dorme in deep sleep fino
// al prossimo momento (occhietti o pausa), al massimo un'ora; un tocco la sveglia prima. Con l'app collegata non succede.
void quietSleep(uint32_t now, bool night, bool resting) {
  if (now - sceneStart < 3000 || menuOpen || tutStep >= 0 || (appConnected() && !qsFlag) || now < 8000) return;
  if (!eyesJustShown && !lowBattery()) {                        // prima di spegnersi, gli occhietti per un momento
    showWith("face", phrase(EYES_PH)); stepEnd = now + 4000;
    return;
  }    // (8 s da sveglia: l'app fa in tempo a collegarsi)
  uint32_t eyesIn = nextEyes > now ? nextEyes - now : 0, breakIn = nextBreak > now ? nextBreak - now : 0;
  uint32_t ms = night ? 3600000UL : min(eyesIn, bpOn ? breakIn : 3600000UL);
  ms = min(ms, qsFlag ? 600000UL : 3600000UL);                    // con l'app: al massimo 10 minuti, per sentire se vuole altro
  if (ms < 20000) return;                                       // fra poco succede qualcosa: si resta svegli
  rtcEyesIn = eyesIn > ms ? eyesIn - ms : 0;
  rtcBreakIn = breakIn > ms ? breakIn - ms : 0;
  rtcTs = timeKnown() ? tsBase + (long long)((now - tsAt) / 1000) + ms / 1000 : 0;
  rtcResting = resting ? 1 : 0;
  rtcQs = qsFlag ? 1 : 0;
  rtcQuiet = RTC_QUIET_MAGIC;
  Serial.printf("Tranquilla: dormo %lu s (tocca per svegliarmi)\n", (unsigned long)(ms / 1000));
  deepSleepNow(ms);
}
void setCharacter(int i) {
  if (i < 0 || i >= CHARACTER_COUNT || i == ci) return;
  ci = i; prefs.putInt("char", ci); extChar[0] = 0;
  Serial.printf("personaggio: %s\n", C().id);
}

// ---------- avvisi ----------
void showAlert(const char *text) {
  freeStage(); freeEyes();
  scene = S_ALERT; alertUntil = millis() + ALERT_MS; backlight(BRIGHTNESS);
  gfx->fillScreen(TH.accent);
  textC(text, SH / 2 + 8, &FreeSansBold12pt7b, 0xFFFF, SW - 16);
  textC("Tocca per chiudere", SH - 18, &FreeSans9pt7b, 0xFFFF);
}
void endAlert(bool byTouch) {
  if (byTouch) { reply("{\"dismiss\":true}"); }
  alertUntil = 0; scene = S_NONE;
}

// ---------- avviso breve del cambio di modalita ----------
String curMode = "";
uint32_t bannerUntil = 0;
const char *modeName(const char *m) {
  if (!strcmp(m, "auto")) return "Automatica";
  if (!strcmp(m, "pc")) return "Segue Claude";
  if (!strcmp(m, "remote")) return "Segue i consumi";
  if (!strcmp(m, "quiet")) return "Tranquilla";
  if (!strcmp(m, "standard")) return "Umore dai consumi";
  if (!strcmp(m, "random")) return "A caso";
  if (!strcmp(m, "random_all")) return "A caso, tutti";
  if (!strcmp(m, "giro")) return "Giro animazioni";
  return m;
}
void showBanner(const char *text) {
  int16_t bx, by; uint16_t bw, bh;
  gfx->setFont(&FreeSansBold9pt7b); gfx->setTextSize(1);
  gfx->getTextBounds(text, 0, 0, &bx, &by, &bw, &bh);
  int w = bw + 32, x = (SW - w) / 2;
  gfx->fillRoundRect(x, SH - 40, w, 30, 15, TH.accent);
  gfx->setTextColor(0xFFFF); gfx->setCursor(x + 16 - bx, SH - 40 + 20); gfx->print(text);
  gfx->setFont((const GFXfont *)nullptr);
  backlight(BRIGHTNESS);                     // si vede anche a schermo spento
  bannerUntil = millis() + 2000;
}

// ---------- installazione delle mascotte (protocollo in deskbuddy/board_install.py) ----------
uint32_t crc32Update(uint32_t c, const uint8_t *p, size_t n) {   // lo stesso CRC32 di zlib
  c = ~c;
  while (n--) { c ^= *p++; for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1))); }
  return ~c;
}
File upFile;
char upId[32] = "";
int upN = 0, upNext = 0;
size_t upSz = 0, upGot = 0;
uint32_t upCrc = 0, upWant = 0;
void dbaErr(const char *why) {
  char b[64]; snprintf(b, sizeof(b), "{\"dba\":\"err\",\"why\":\"%s\"}", why); reply(b);
  if (upFile) upFile.close();
  upId[0] = 0;
}
void dbaReplyId(const char *kind, const char *id) { char b[80]; snprintf(b, sizeof(b), "{\"dba\":\"%s\",\"id\":\"%s\"}", kind, id); reply(b); }
uint32_t fileCrc(File &f) {
  uint8_t b[256]; uint32_t c = 0; size_t n;
  while ((n = f.read(b, sizeof(b))) > 0) c = crc32Update(c, b, n);
  return c;
}
void refreshIfShowing(const char *id) {           // e arrivata un'animazione del personaggio in uso: la si mostra subito
  String pre = String(extChar) + "/";
  if (extChar[0] && String(id).startsWith(pre) && scene == S_ANIM && cur) { char nm[24]; strlcpy(nm, cur->name, sizeof(nm)); setScene(S_ANIM, findAnim(nm)); }
}
void handleDba(JsonDocument &d) {
  const char *op = d["dba"] | "";
  if (!fsOk) { dbaErr("full"); return; }
  if (!strcmp(op, "ls")) {
    String out = "{\"dba\":\"list\",\"items\":[";
    File root = LittleFS.open("/");
    bool first = true;
    for (File f = root.openNextFile(); f; f = root.openNextFile()) {
      String nm = f.name();
      if (!nm.endsWith(".dba") || nm == "tmp.dba") continue;
      String id = nm.substring(0, nm.length() - 4); id.replace("~", "/");
      char item[96]; snprintf(item, sizeof(item), "%s{\"id\":\"%s\",\"sz\":%u,\"crc\":\"%08x\"}", first ? "" : ",", id.c_str(), (unsigned)f.size(), fileCrc(f));
      if (out.length() + strlen(item) > 460) break;      // una notifica Bluetooth sta in ~500 byte: quelli che mancano l'app li rimanda
      out += item; first = false;
    }
    out += "],\"free\":" + String((unsigned)(LittleFS.totalBytes() - LittleFS.usedBytes())) + "}";
    reply(out.c_str());
  } else if (!strcmp(op, "put")) {
    const char *id = d["id"] | "";
    if (!id[0] || strlen(id) > 23 || !strchr(id, '/')) { dbaErr("unknown"); return; }
    upSz = d["sz"] | 0; upN = d["n"] | 0;
    if (!upSz || upSz > 64 * 1024 || upN < 1) { dbaErr("size"); return; }
    if (LittleFS.totalBytes() - LittleFS.usedBytes() < upSz + 8192) { dbaErr("full"); return; }
    upWant = strtoul(d["crc"] | "0", nullptr, 16);
    if (upFile) upFile.close();
    upFile = LittleFS.open("/tmp.dba", "w");
    if (!upFile) { dbaErr("full"); return; }
    strlcpy(upId, id, sizeof(upId)); upNext = 0; upGot = 0; upCrc = 0;
    dbaReplyId("ok", id);
  } else if (!strcmp(op, "c")) {
    int i = d["i"] | -1;
    if (!upId[0] || !upFile) { dbaErr("order"); return; }
    if (i == upNext - 1) { char b[48]; snprintf(b, sizeof(b), "{\"dba\":\"ack\",\"i\":%d}", i); reply(b); return; }   // ripetuto: la risposta era andata persa
    if (i != upNext) { dbaErr("order"); return; }
    const char *s = d["d"] | "";
    uint8_t raw[320]; size_t n = 0;
    if (mbedtls_base64_decode(raw, sizeof(raw), &n, (const uint8_t *)s, strlen(s)) != 0 || upGot + n > upSz) { dbaErr("size"); return; }
    if (upFile.write(raw, n) != n) { dbaErr("full"); return; }
    upGot += n; upCrc = crc32Update(upCrc, raw, n); upNext++;
    char b[48]; snprintf(b, sizeof(b), "{\"dba\":\"ack\",\"i\":%d}", i); reply(b);
  } else if (!strcmp(op, "end")) {
    if (!upId[0] || !upFile) { dbaErr("order"); return; }
    upFile.close();
    if (upGot != upSz || upNext != upN) { LittleFS.remove("/tmp.dba"); dbaErr("size"); return; }
    if (upCrc != upWant) { LittleFS.remove("/tmp.dba"); dbaErr("crc"); return; }
    String to = dbaPath(upId);
    LittleFS.remove(to);
    if (!LittleFS.rename("/tmp.dba", to)) { dbaErr("full"); return; }
    Serial.printf("installato %s (%u byte)\n", upId, (unsigned)upSz);
    char id[32]; strlcpy(id, upId, sizeof(id)); upId[0] = 0;
    dbaReplyId("done", id);
    refreshIfShowing(id);
  } else if (!strcmp(op, "rm")) {
    const char *id = d["id"] | "";
    size_t L = strlen(id);
    if (L > 2 && !strcmp(id + L - 2, "/*")) {          // tutto un personaggio
      String pre = String(id).substring(0, L - 2) + "~";
      File root = LittleFS.open("/");
      String names[64]; int k = 0;
      for (File f = root.openNextFile(); f && k < 64; f = root.openNextFile()) if (String(f.name()).startsWith(pre)) names[k++] = f.name();
      for (int j = 0; j < k; j++) LittleFS.remove("/" + names[j]);
    } else LittleFS.remove(dbaPath(id));
    dbaReplyId("ok", id);
  } else dbaErr("unknown");
}

// ---------- il collegamento con l'app ----------
char line[640];
int lineLen = 0;
void handleLine(const char *s) {
  if (strcmp(s, "info") == 0) { reply("{\"env\":\"deskbuddy_full\",\"ver\":\"0.4\"}"); return; }
  StaticJsonDocument<768> d;
  if (deserializeJson(d, s)) { reply("{\"ack\":false}"); return; }
  lastMsgAt = millis();
  if (d.containsKey("dba")) { handleDba(d); return; }               // mascotte nuove dall'app (le altre sono gia nel firmware)
  if (d.containsKey("ok")) usageOk = d["ok"].as<bool>();
  bool changed = false;
  if (d.containsKey("s")) { int v = d["s"]; if (v != usageS) changed = true; usageS = v; }
  if (d.containsKey("w")) { int v = d["w"]; if (v != usageW) changed = true; usageW = v; }
  if (d.containsKey("sr")) { int v = d["sr"]; if (v / 5 != usageSr / 5) changed = true; usageSr = v; }
  if (d.containsKey("wr")) { int v = d["wr"]; if (v / 5 != usageWr / 5) changed = true; usageWr = v; }
  if (d.containsKey("th")) { parseTheme(d["th"] | ""); }
  if (d.containsKey("ts")) { tsBase = d["ts"].as<long long>(); tsAt = millis(); }
  if (d.containsKey("cm")) {                                          // colori dello schermo (0-3, Freenove: 1), come il tasto BOOT
    int v = constrain((int)(d["cm"] | 1), 0, 3);
    if (v != colorMode) { colorMode = v; prefs.putInt("cmode3", colorMode); applyColorMode(); }   // vale subito per tutto lo schermo
  }
  if (d.containsKey("lv")) { int v = constrain((int)(d["lv"] | 3), 1, 5); if (v != lv) { lv = v; prefs.putInt("lv", lv); } }
  if (d.containsKey("sm")) { bool v = (d["sm"] | 1) != 0; if (v != smOn) { smOn = v; prefs.putBool("sm", smOn); } }
  if (d.containsKey("ro")) rotateScreen((int)(d["ro"] | 0), false);
  if (d.containsKey("qs")) {
    bool v = (d["qs"] | 0) != 0;
    if (v && !qsFlag) {                                                 // la Tranquilla passa alla scheda: occhietti, poi nero e sonno
      qsFlag = true; wasConnected = false; welcomeUntil = 0; wakeUntil = 0; waking = false;
      breakStep = -1; stepEnd = 0; nextEyes = millis(); nextBreak = millis() + BREAK_EVERY_MS;
      Serial.println("Tranquilla affidata alla scheda (Bluetooth): dormo fra un momento e l'altro");
    } else if (!v && qsFlag) { qsFlag = false; scene = S_NONE; }       // l'app riprende a decidere
  }
  if (d.containsKey("aq")) { int v = constrain((int)(d["aq"] | 15), 0, 600); if (v != aqMin) { aqMin = v; prefs.putInt("aq", aqMin); } }
  if (d.containsKey("bp")) { bool v = (d["bp"] | 1) != 0; if (v != bpOn) { bpOn = v; prefs.putBool("bp", bpOn); } }
  if (d.containsKey("oh")) {                                          // "08-20"
    const char *oh = d["oh"] | "";
    int a = atoi(oh), b = strchr(oh, '-') ? atoi(strchr(oh, '-') + 1) : 24;
    if (a != ohStart || b != ohEnd) { ohStart = a; ohEnd = b; prefs.putInt("ohs", a); prefs.putInt("ohe", b); }
  }
  if (changed && usageOk && scene == S_ANIM && withCard && !menuOpen && tutStep < 0) drawUsage();
  if (d.containsKey("ch") && tutStep < 0 && !charRandom) {                          // (nel tutorial parla Clawd)
    const char *ch = d["ch"] | "";
    int i = charIndex(ch);
    bool change = false;
    if (i >= 0) {                                                   // uno dei personaggi nel firmware
      if (extChar[0]) { extChar[0] = 0; change = true; }
      if (i != ci) { ci = i; prefs.putInt("char", ci); change = true; }
    } else if (strlen(ch) < sizeof(extChar)) {                      // una mascotte fatta dall'app: si usano i suoi file
      int b = charIndex(d["cb"] | "clawd");                         // le scene che mancano e gli occhi: quelli del personaggio base
      if (b < 0) b = 0;
      if (strcmp(ch, extChar) != 0 || b != ci) {
        strlcpy(extChar, ch, sizeof(extChar));                      // (se i file non ci sono ancora, arrivano con l'installazione)
        ci = b;
        change = true;
        Serial.printf("personaggio dall'app: %s su base %s (%s)\n", ch, C().id, extHas(ch) ? "installato" : "non ancora installato");
      }
    }
    if (change && !menuOpen && tutStep < 0) {
      if (scene == S_ANIM && cur) { char nm[24]; strlcpy(nm, cur->name, sizeof(nm)); setScene(S_ANIM, findAnim(nm)); }
      else if (scene == S_EYES) setScene(S_EYES);
    }
  }
  restDim = d["rs"] | 0;
  if (d.containsKey("md")) {                                          // la modalita dell'app e cambiata: lo si vede anche qui
    String md = d["md"] | "";
    if (curMode.length() && md != curMode && scene != S_ALERT && !menuOpen && tutStep < 0) showBanner(modeName(md.c_str()));
    curMode = md;
  }
  const char *m = d["m"] | "";
  if (m[0]) { menuOpen = false; tutStep = -1; showAlert(m); }
  const char *p = d["play"] | "";
  wakeUntil = 0; welcomeUntil = 0; waking = false;                // l'app e collegata: comanda lei (anche dopo un tocco)
  if (p[0] && qsFlag) { /* Tranquilla gestita dalla scheda: le scene dell'app non servono */ }
  else if (p[0] && (menuOpen || tutStep >= 0)) { strlcpy(pendPlay, p, sizeof(pendPlay)); strlcpy(pendMn, d["mn"] | "", sizeof(pendMn)); }
  else if (p[0] && scene != S_ALERT) showWith(p, d["mn"] | "");
  if (menuOpen && d.containsKey("md")) drawMenuRow(MI_MODE, MENU_ROW_Y(MI_MODE), MENU_ROW_H);
  reply("{\"ack\":true}");
  if (d["off"] | 0) { menuOpen = false; goSleep(); }
  if (d["gift"] | 0) prepareGift();
  if (d["reboot"] | 0) { Serial.println("riavvio"); delay(200); ESP.restart(); }   // "Riavvia la scheda" dall'app
  if (d["tp"] | 0) {                                                 // diagnosi del tocco: premuto? dove? quanto?
    int x = 0, y = 0; bool down = digitalRead(TP_IRQ) == LOW;
    if (down) { x = xpt(0xD0); y = xpt(0x90); }
    char b[96]; snprintf(b, sizeof(b), "{\"tp\":{\"irq\":%d,\"x\":%d,\"y\":%d,\"z\":%d}}", down ? 1 : 0, x, y, touchPressure());
    reply(b);
  }                                // pronta per il regalo: il tutorial alla prossima accensione                 // spenta dall'app: si riaccende solo col tocco
}
void readBle() {
  BleMsg m;
  while (bleQ && xQueueReceive(bleQ, &m, 0) == pdTRUE) {
    while (m.n && (m.s[m.n - 1] == '\n' || m.s[m.n - 1] == '\r')) m.s[--m.n] = 0;
    if (m.n) handleLine(m.s);
  }
}
void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { if (lineLen) { line[lineLen] = 0; handleLine(line); lineLen = 0; } }
    else if (lineLen < (int)sizeof(line) - 1) line[lineLen++] = c;
  }
}

// ---------- tocco e scorrimento ----------
bool wasDown = false;
int startX = 0, startY = 0, lastX = 0, lastY = 0;
uint32_t downAt = 0, lastSeen = 0;

// l'app decide e risponde (play/ch/md): app, schermino sul PC e scheda restano allineati
void sendTouch(const char *kind, const char *dir) {
  char b[64];
  if (dir[0]) snprintf(b, sizeof(b), "{\"touch\":\"%s\",\"dir\":\"%s\"}", kind, dir);
  else snprintf(b, sizeof(b), "{\"touch\":\"%s\"}", kind);
  reply(b);
}
// ---------- spegnimento: deep sleep (mesi in standby), si riaccende toccando lo schermo ----------
// "Prepara per il regalo" (dall'app, campo "gift"): la scheda torna come nuova. Alla prima accensione fa il tutorial
// di Clawd, poi resta Clawd; il resto si sceglie dall'app o dal menu. Si spegne subito (deep sleep): un tocco la accende.
void prepareGift() {
  prefs.putBool("tut", false); prefs.putInt("char", 0); prefs.putBool("chr", false); prefs.putInt("omode", 0);
  ci = 0; extChar[0] = 0; charRandom = false; offMode = 0; menuOpen = false; tutStep = -1;
  freeStage(); freeEyes();
  gfx->fillScreen(0); backlight(BRIGHTNESS);
  textC("Pronta per il regalo!", SH / 2 - 14, &FreeSansBold12pt7b, TH.text, SW - 16);
  textC("Al primo tocco: il tutorial di Clawd", SH / 2 + 16, &FreeSans9pt7b, TH.text2, SW - 16);
  Serial.println("regalo: tutorial alla prossima accensione, mi spengo");
  delay(3500);
  rtcQuiet = 0;
  deepSleepNow(0);
}
void goSleep() {
  freeStage(); freeEyes();
  gfx->fillScreen(0); backlight(BRIGHTNESS);
  int16_t bx, by; uint16_t bw, bh;
  gfx->setFont(&FreeSansBold12pt7b); gfx->setTextColor(TH.text);
  gfx->getTextBounds("Spento", 0, 0, &bx, &by, &bw, &bh);
  gfx->setCursor((SW - (int)bw) / 2 - bx, SH / 2 - 8); gfx->print("Spento");
  const char *h = "Tocca lo schermo per riaccendere";
  gfx->setFont(&FreeSans9pt7b); gfx->setTextColor(TH.text2);
  gfx->getTextBounds(h, 0, 0, &bx, &by, &bw, &bh);
  gfx->setCursor((SW - (int)bw) / 2 - bx, SH / 2 + 22); gfx->print(h);
  gfx->setFont((const GFXfont *)nullptr);
  reply("{\"off\":true}");
  Serial.println("spengo (deep sleep): tocca lo schermo per riaccendere");
  delay(2500);
  uint32_t t0 = millis();
  while (digitalRead(TP_IRQ) == LOW && millis() - t0 < 10000) delay(10);   // il dito e ancora sullo schermo
  delay(300);
  rtcQuiet = 0;                                                            // spenta davvero: al risveglio si riparte da capo
  deepSleepNow(0);
}

// Deep sleep: schermo a riposo, pin fermi, si sveglia col tocco (e col timer se timerMs > 0)
void deepSleepNow(uint64_t timerMs) {
  bus->beginWrite(); bus->writeCommand(0x28); bus->endWrite(); delay(20);  // schermo spento
  bus->beginWrite(); bus->writeCommand(0x10); bus->endWrite(); delay(120); // e a riposo (pochi microampere)
  pinMode(LCD_BL, OUTPUT); digitalWrite(LCD_BL, LOW);
  const int high[] = {LED_R, LED_G, LED_B, AUDIO_EN, TP_CS};               // LED spenti, amplificatore spento, touch libero
  for (int p : high) { pinMode(p, OUTPUT); digitalWrite(p, HIGH); gpio_hold_en((gpio_num_t)p); }
  gpio_hold_en((gpio_num_t)LCD_BL);
  xpt(0x90);                                                               // ultimo comando con PD=00: il touch avvisa sul pin IRQ
  gpio_deep_sleep_hold_en();
  esp_sleep_enable_ext0_wakeup(GPIO_NUM_36, 0);                            // TP_IRQ basso = dito sullo schermo
  if (timerMs) esp_sleep_enable_timer_wakeup(timerMs * 1000ULL);
  Serial.flush();
  esp_deep_sleep_start();
}

// ---------- il menu: pulsanti da toccare (il touch resistivo legge bene i tocchi, male gli scorrimenti) ----------
//  Si apre col pulsante "Menu" che compare in basso a destra dopo un tocco. A destra: su, OK, giu.
//  Toccare una riga la sceglie; toccarla di nuovo (o OK) la usa.
#define MENU_IDLE_MS 15000
#define STRIP_X      236                     // la colonna dei pulsanti su / OK / giu (lontana dal bordo del case)
#define LIST_W       (portrait() ? SW - 32 : STRIP_X - 26)
const char *APP_MODES[] = {"auto", "pc", "remote", "quiet", "giro", "random", "random_all", "standard"};
const int APP_MODE_N = 8;
int menuSel = 0;
uint32_t menuUntil = 0;
// pendPlay/pendMn: quello che l'app manda mentre il menu e aperto: si mostra alla chiusura

// dove cade il tocco sullo schermo (misurato sulla scheda, in orizzontale con l'USB a destra)
//  (sullo schermo in orizzontale: X dello schermo = Y grezzo, Y dello schermo = X grezzo)
#define TP_LEFT     300                      // Y grezzo al bordo sinistro
#define TP_RIGHT   3880                      // ...al bordo destro
#define TP_TOP      150                      // X grezzo in alto
#define TP_BOTTOM  3700                      // ...in basso
void touchToScreen(int rx, int ry, int &sx, int &sy) {
  // prima nell'orizzontale normale (320 x 240), qualunque sia l'orientamento in uso: la taratura e fatta li
  sx = constrain((int)((long)(ry - TP_LEFT) * LCD_H / (TP_RIGHT - TP_LEFT)), 0, LCD_H - 1);
  sy = constrain((int)((long)(rx - TP_TOP) * LCD_W / (TP_BOTTOM - TP_TOP)), 0, LCD_W - 1);
  // (sx, sy) sono nell'orizzontale normale: si passa alle coordinate del pannello e da li all'orientamento in uso
  int nx = LCD_W - 1 - sy, ny = sx;
  switch (curRot()) {
    case 0: sx = nx; sy = ny; break;
    case 2: sx = LCD_W - 1 - nx; sy = LCD_H - 1 - ny; break;
    case 3: sx = LCD_H - 1 - ny; sy = nx; break;
    default: break;
  }
}

// Senza l'app la scheda sa fare da sola solo queste tre (le altre hanno bisogno di Claude Code e dei consumi)
const char *OFF_MODE_NAMES[3] = {"Tranquilla", "Giro animazioni", "A caso"};
bool menuModeChanged = false;
const char *menuModeName() {
  if (appConnected()) return modeName(curMode.length() ? curMode.c_str() : "auto");
  return OFF_MODE_NAMES[offMode];
}
// Il carattere della scheda non ha le lettere accentate: "\x01" dopo una lettera le disegna sopra un accento grave
void printAcc(const char *t, uint16_t col) {
  for (const char *p = t; *p; p++) {
    if (*p == 1) continue;
    int x0 = gfx->getCursorX(); gfx->print(*p); int x1 = gfx->getCursorX();
    if (p[1] == 1) {
      int cx = (x0 + x1) / 2, yb = gfx->getCursorY();
      gfx->drawLine(cx - 2, yb - 13, cx + 1, yb - 10, col);
      gfx->drawLine(cx - 1, yb - 13, cx + 2, yb - 10, col);
    }
  }
}
void drawMenuRow(int i, int y, int h) {
  h = MENU_RH[i];
  bool sel = i == menuSel;
  bool off = false;
  uint16_t bg = sel ? TH.accent : CARD_COL, fg = sel ? 0xFFFF : (off ? TH.text2 : TH.text);
  gfx->fillRect(16, y, LIST_W, h, 0);
  gfx->fillRoundRect(16, y, LIST_W, h, 10, bg);
  static const char *labels[MI_N] = {"Personaggio", "Modalita\x01", "Ruota schermo", "Rifai il tutorial", "Spegni", "Chiudi"};   // \x01 = accento
  int16_t bx, by; uint16_t bw, bh;
  bool two = i == MI_CHAR || i == MI_MODE;
  gfx->setTextSize(1);
  if (two) {                                         // nome piccolo sopra, scelta in grassetto sotto
    gfx->setFont(&FreeSans9pt7b); gfx->setTextColor(sel ? 0xFFFF : TH.text2);
    gfx->setCursor(28, y + 15); printAcc(labels[i], sel ? 0xFFFF : TH.text2);
  } else {
    gfx->setFont(&FreeSansBold9pt7b); gfx->setTextColor(fg);
  }
  gfx->getTextBounds("Ag", 0, 0, &bx, &by, &bw, &bh);
  int base = y + (h - (int)bh) / 2 - by;
  if (!two) { gfx->setCursor(28, base); printAcc(labels[i], fg); }
  char bt[20] = "";
  if (i == MI_OFF && battPct() >= 0) snprintf(bt, sizeof(bt), "Batteria %d%%", battPct());
  static const char *KIND[7] = {"Clawd", "Robot", "Gatto", "Cagnolino", "Pinguino", "Panda", "Chiaretta"};   // nel menu: che cosa sono
  const char *kind = ci >= 0 && ci < 7 && !extChar[0] ? KIND[ci] : C().name;
  const char *val = i == MI_CHAR ? (charRandom ? "A caso" : kind) : i == MI_MODE ? menuModeName() : bt;
  if (val[0] && two) {
    gfx->setFont(&FreeSansBold9pt7b); gfx->setTextColor(fg);
    gfx->setCursor(28, y + 33); gfx->print(val);
  } else if (val[0]) {
    gfx->setFont(&FreeSans9pt7b); gfx->setTextColor(sel ? 0xFFFF : TH.text2);
    gfx->getTextBounds(val, 0, 0, &bx, &by, &bw, &bh);
    gfx->setCursor(16 + LIST_W - 12 - (int)bw - bx, base); gfx->print(val);
  }
  gfx->setFont((const GFXfont *)nullptr);
}
// i tre pulsanti a destra: 0 = su, 1 = OK, 2 = giu
void btnBox(int k, int &x, int &y, int &w, int &h) {
  if (portrait()) { w = (SW - 32 - 12) / 3; x = 16 + k * (w + 6); y = SH - 72; h = 54; return; }   // in fila, in basso
  static const int ys[3] = {14, 88, 162}, hs[3] = {66, 66, 64};
  x = STRIP_X; w = SW - STRIP_X - 18; y = ys[k]; h = hs[k];
}
void drawStripBtn(int k, bool pressed) {
  int x, y, w, h; btnBox(k, x, y, w, h);
  int cx = x + w / 2, cy = y + h / 2;
  gfx->fillRoundRect(x, y, w, h, 12, pressed ? TH.accent : CARD_COL);
  uint16_t fg = pressed ? 0xFFFF : TH.text;
  if (k == 0) gfx->fillTriangle(cx, cy - 10, cx - 13, cy + 8, cx + 13, cy + 8, fg);
  else if (k == 2) gfx->fillTriangle(cx, cy + 10, cx - 13, cy - 8, cx + 13, cy - 8, fg);
  else {
    int16_t bx, by; uint16_t bw, bh;
    gfx->setTextSize(1); gfx->setFont(&FreeSansBold12pt7b); gfx->setTextColor(fg);
    gfx->getTextBounds("OK", 0, 0, &bx, &by, &bw, &bh);
    gfx->setCursor(cx - (int)bw / 2 - bx, cy - (int)bh / 2 - by); gfx->print("OK");
    gfx->setFont((const GFXfont *)nullptr);
  }
}
void drawMenu() {
  gfx->fillScreen(0);
  for (int i = 0; i < MI_N; i++) drawMenuRow(i, MENU_ROW_Y(i), MENU_ROW_H);
  for (int k = 0; k < 3; k++) drawStripBtn(k, false);
}
void openMenu() {
  menuOpen = true; menuSel = 0; menuUntil = millis() + MENU_IDLE_MS; pendPlay[0] = 0; menuBtnUntil = 0; menuModeChanged = false;
  freeStage(); freeEyes(); bannerUntil = 0;
  battMv = readBattMv(); battAt = millis();
  backlight(BRIGHTNESS);
  drawMenu();
}
void closeMenu() {
  menuOpen = false;
  if (appConnected()) {
    if (pendPlay[0]) showWith(pendPlay, pendMn);
    else if (scene == S_ANIM && cur) setScene(S_ANIM, cur);
    else if (scene == S_EYES) setScene(S_EYES);
    else if (scene == S_BLACK) setScene(S_BLACK);
    else showByName("walking");
  } else {
    if (menuModeChanged) { wakeUntil = 0; waking = false; welcomeUntil = 0; scene = S_NONE; resetOffMode(); }
    else if (scene == S_ANIM && cur) setScene(S_ANIM, cur);
    else if (scene == S_EYES) setScene(S_EYES);
    else { scene = S_NONE; resetOffMode(); }
    if (scene == S_BLACK) backlight(0);
  }
}
void menuNext() {                            // OK su Personaggio o Modalita: il prossimo
  if (menuSel == MI_CHAR) {                  // Clawd -> ... -> Bao -> A caso -> Clawd
    if (charRandom) { charRandom = false; setCharacter(0); ci = 0; extChar[0] = 0; }
    else if (ci == CHARACTER_COUNT - 1) { charRandom = true; }
    else setCharacter(ci + 1);
    prefs.putBool("chr", charRandom);
    if (appConnected() && !charRandom) { char b[64]; snprintf(b, sizeof(b), "{\"pick\":{\"ch\":\"%s\"}}", C().id); reply(b); }
  } else if (menuSel == MI_MODE) {
    if (!appConnected()) {                   // da sola: Tranquilla -> Giro -> A caso
      offMode = (offMode + 1) % 3; prefs.putInt("omode", offMode); menuModeChanged = true;
      drawMenuRow(menuSel, MENU_ROW_Y(menuSel), MENU_ROW_H);
      return;
    }
    int k = 0; for (int j = 0; j < APP_MODE_N; j++) if (curMode == APP_MODES[j]) k = j;
    k = (k + 1) % APP_MODE_N;
    curMode = APP_MODES[k];                  // la scheda lo mostra subito; l'app conferma con "md"
    char b[64]; snprintf(b, sizeof(b), "{\"pick\":{\"md\":\"%s\"}}", APP_MODES[k]); reply(b);
  } else return;
  drawMenuRow(menuSel, MENU_ROW_Y(menuSel), MENU_ROW_H);
}
// girare lo schermo: ridisegna tutto e (dal menu) lo dice all'app, che resta allineata
void rotateScreen(int idx, bool tellApp) {
  idx &= 3;
  if (idx == rotIdx) return;
  rotIdx = idx; prefs.putInt("rot4", rotIdx);
  gfx->setRotation(curRot()); applyColorMode();
  SW = gfx->width(); SH = gfx->height();
  Serial.printf("schermo: orientamento %d (%dx%d)\n", rotIdx, SW, SH);
  if (tellApp && appConnected()) { char b[40]; snprintf(b, sizeof(b), "{\"pick\":{\"ro\":%d}}", rotIdx); reply(b); }
  if (!menuOpen) {
    if (scene == S_ANIM && cur) setScene(S_ANIM, cur); else if (scene == S_EYES) setScene(S_EYES); else gfx->fillScreen(0);
  }
}
void menuSelect(int i) {
  int old = menuSel; menuSel = (i + MI_N) % MI_N;
  drawMenuRow(old, MENU_ROW_Y(old), MENU_ROW_H);
  drawMenuRow(menuSel, MENU_ROW_Y(menuSel), MENU_ROW_H);
}
void menuOk() {
  if (menuSel == MI_ROT) { rotateScreen(rotIdx + 1, true); drawMenu(); }
  else if (menuSel == MI_OFF) { menuOpen = false; goSleep(); }
  else if (menuSel == MI_TUT) startTutorial();
  else if (menuSel == MI_CLOSE) closeMenu();
  else menuNext();
}
void menuTap(int sx, int sy) {
  menuUntil = millis() + MENU_IDLE_MS;
  bool onBtn = portrait() ? sy >= SH - 78 : sx >= STRIP_X - 6;
  if (onBtn) {                                                      // i pulsanti (a destra; in verticale in basso)
    int k = portrait() ? constrain(sx * 3 / SW, 0, 2) : (sy < 84 ? 0 : sy < 158 ? 1 : 2);
    drawStripBtn(k, true); delay(90); drawStripBtn(k, false);       // si vede che l'hai premuto
    if (k == 0) menuSelect(menuSel - 1);
    else if (k == 2) menuSelect(menuSel + 1);
    else menuOk();
    return;
  }
  for (int i = 0; i < MI_N; i++) {                                  // una riga: la prima volta la sceglie, la seconda la usa
    int y = MENU_ROW_Y(i);
    if (sy >= y - 2 && sy < y + MENU_RH[i] + 3) { if (i == menuSel) menuOk(); else menuSelect(i); return; }
  }
}

// il pulsante "Menu" in basso a destra: compare per qualche secondo dopo un tocco
#define MENU_BTN_MS 5000
#define MBTN_X (SW - 84)                     // (lontano dal bordo del case)
#define MBTN_Y (SH - 56)
void drawMenuBtnAt(int bx0, int by0);
void drawMenuBtn() { drawMenuBtnAt(MBTN_X, MBTN_Y); }
void drawMenuBtnAt(int bx0, int by0) {
  gfx->fillRoundRect(bx0, by0, 62, 34, 17, TH.accent);
  int16_t bx, by; uint16_t bw, bh;
  gfx->setTextSize(1); gfx->setFont(&FreeSansBold9pt7b); gfx->setTextColor(0xFFFF);
  gfx->getTextBounds("Menu", 0, 0, &bx, &by, &bw, &bh);
  gfx->setCursor(bx0 + 31 - (int)bw / 2 - bx, by0 + 17 - (int)bh / 2 - by); gfx->print("Menu");
  gfx->setFont((const GFXfont *)nullptr);
}
void hideMenuBtn() {
  menuBtnUntil = 0;
  if (scene != S_ANIM && scene != S_EYES) { gfx->fillRect(MBTN_X, MBTN_Y, 62, 34, 0); return; }
  uint16_t bg = scene == S_EYES && !eyesCard ? C().face.bg : 0;
  gfx->fillRect(MBTN_X, MBTN_Y, 62, 34, bg);
  drawMn(bg);
  lastDrawn = -1; lastEyeKey = -1;                                  // il prossimo fotogramma si ridisegna tutto
}
void showMenuBtn() {
  menuBtnUntil = millis() + MENU_BTN_MS;
  if (scene == S_BLACK || scene == S_OFF) backlight(lightOn());
  drawMenuBtn();
}
bool inMenuBtn(int sx, int sy) { return sx >= MBTN_X - 16 && sy >= MBTN_Y - 16; }   // zona larga: tutto l'angolo

// ---------- il tutorial: Clawd spiega come funziona, con le sue animazioni (prima accensione, o dal menu) ----------
struct TutStep { const char *anim, *text; };
const TutStep TUT[] = {
  {"waving",       "Ciao! Sono Clawd"},
  {"laptop",       "Seguo Claude Code sul tuo PC"},
  {"magnifier",    "Ogni scena ha un significato"},
  {"pointing",     "Qui sotto scrivo cosa succede"},
  {"jumping",      "Toccami e mi sveglio"},
  {"crab_walking", "Tocca, poi questo tasto Menu"},
  {"sailing",      "Cambi personaggio e modalita"},
  {"racing_car",   "Installa l'app per avere di piu"},
  {"sleep",        "Spegni? Un tocco mi risveglia"},
  {"dancing",      "Buon lavoro!"},
  {"",             "QR"},                    // l'ultimo: per vedere di piu, l'app (con il QR)
};
const int TUT_N = sizeof(TUT) / sizeof(TUT[0]);
#define TUT_STEP_MS 6000
uint32_t tutNext = 0;
int tutSavedChar = -1;
// Una scritta centrata che, se è più larga di maxW, va su due righe (spezzata allo spazio più vicino a metà).
// split = dove spezzarla (-1 = ci sta in una riga); serve prima di disegnare, per fare spazio.
int splitAt(const char *t, const GFXfont *f, int maxW) {
  int16_t bx, by; uint16_t bw, bh;
  gfx->setTextSize(1); gfx->setFont(f); gfx->getTextBounds(t, 0, 0, &bx, &by, &bw, &bh);
  gfx->setFont((const GFXfont *)nullptr);
  if ((int)bw <= maxW) return -1;
  int len = strlen(t), best = -1;
  for (int i = 0; i < len; i++) if (t[i] == ' ' && (best < 0 || abs(i - len / 2) < abs(best - len / 2))) best = i;
  return best;
}
void textC2(const char *t, int split, int y, int lineH, const GFXfont *f, uint16_t col) {
  if (split < 0) { textC(t, y, f, col); return; }
  char a[48], b[48];
  strlcpy(a, t, min((size_t)split + 1, sizeof(a))); strlcpy(b, t + split + 1, sizeof(b));
  textC(a, y, f, col); textC(b, y + lineH, f, col);
}
// Il QR per scaricare l'app (e il resto): grande, nero su bianco con il margine, e due righe che dicono cosa fare.
// In verticale (240 di larghezza) le scritte vanno su due righe e il QR si rimpicciolisce quel che basta.
void drawQrScreen() {
  freeStage(); freeEyes(); mnText[0] = 0; scene = S_BLACK;
  gfx->fillScreen(0); backlight(BRIGHTNESS);
  const char *top = "Per vedere di piu: l'app per il PC", *bot = "Inquadra il codice con il telefono";
  const int LH = 18, maxW = portrait() ? SW - 12 : SW;              // in orizzontale come sempre (ci stavano già)
  int sTop = splitAt(top, &FreeSansBold9pt7b, maxW), sBot = splitAt(bot, &FreeSans9pt7b, maxW);
  int nTop = sTop < 0 ? 1 : 2, nBot = sBot < 0 ? 1 : 2;
  int y0 = 20 + (nTop - 1) * LH + 10;                               // sotto la scritta in alto (prima riga a y=20)
  int below = 20 + (nBot - 1) * LH + 20 + 5;                        // scritta, «tocca per finire» e il margine in basso
  int room = min(SW - 20, SH - y0 - below);
  int m = max(2, room / (QR_SIZE + 4)), side = m * (QR_SIZE + 4);
  int x0 = (SW - side) / 2;
  gfx->fillRect(x0, y0, side, side, 0xFFFF);                       // bianco, con 2 moduli di margine
  for (int y = 0; y < QR_SIZE; y++)
    for (int x = 0; x < QR_SIZE; x++)
      if (pgm_read_byte(&QR_BITS[y][x / 8]) & (0x80 >> (x % 8)))
        gfx->fillRect(x0 + (x + 2) * m, y0 + (y + 2) * m, m, m, 0x0000);
  textC2(top, sTop, 20, LH, &FreeSansBold9pt7b, TH.text);
  int yb = y0 + side + 20;
  textC2(bot, sBot, yb, LH, &FreeSans9pt7b, TH.text2);
  textC("tocca per finire", yb + (nBot - 1) * LH + 20, &FreeSans9pt7b, TH.text2);
}
void tutShow() {
  if (!TUT[tutStep].anim[0]) {                                     // l'ultimo passo: il QR, e resta di piu
    drawQrScreen();
    tutNext = millis() + 30000;
    return;
  }
  showWith(TUT[tutStep].anim, TUT[tutStep].text);
  char h[48]; snprintf(h, sizeof(h), "Tutorial %d/%d  -  tocca per andare avanti", tutStep + 1, TUT_N);
  int16_t hx, hy; uint16_t hw, hh;
  gfx->setFont(&FreeSans9pt7b); gfx->getTextBounds(h, 0, 0, &hx, &hy, &hw, &hh); gfx->setFont((const GFXfont *)nullptr);
  if ((int)hw > SW - 10) snprintf(h, sizeof(h), "%d/%d - tocca per andare avanti", tutStep + 1, TUT_N);   // in verticale
  textC(h, 16, &FreeSans9pt7b, TH.text2, SW - 10);
  if (strstr(TUT[tutStep].text, "Menu")) {                         // il passo del tasto Menu: il tasto, li dove compare davvero
    if (portrait()) drawMenuBtnAt(MBTN_X, SH - mnHeight() - 46);    // (in verticale, appena sopra la scritta)
    else drawMenuBtnAt(MBTN_X, MBTN_Y);
  }
  backlight(BRIGHTNESS);
  tutNext = millis() + TUT_STEP_MS;
}
void startTutorial() {
  menuOpen = false; menuBtnUntil = 0;
  tutSavedChar = ci;
  if (extChar[0] || ci != 0) { ci = 0; extChar[0] = 0; }            // lo spiega Clawd (il personaggio 0)
  tutStep = 0; pendPlay[0] = 0;
  tutShow();
}
void endTutorial() {
  tutStep = -1; mnText[0] = 0;
  if (!prefs.getBool("tut", false)) { prefs.putBool("tut", true); prefs.putInt("char", 0); }   // la prima volta si resta con Clawd
  else if (tutSavedChar >= 0) ci = tutSavedChar;
  welcomeUntil = 0;
  if (appConnected()) { if (pendPlay[0]) showWith(pendPlay, pendMn); else showByName("walking"); }
  else { scene = S_NONE; resetOffMode(); }
}
void tutorialTick(uint32_t now) {
  if (now < tutNext) return;
  if (++tutStep >= TUT_N) endTutorial(); else tutShow();
}

// ---------- un tocco (o uno scorrimento) finito ----------
#define TBUF 96
int16_t tbx[TBUF], tby[TBUF];                // i punti letti durante il tocco
int nTouch = 0;
// la media dei punti centrali: i primi e gli ultimi di un tocco resistivo (dito che si appoggia o si stacca) sono sballati
bool touchPoint(int &rx, int &ry) {
  int n = min(nTouch, TBUF);
  if (n == 0) return false;
  int a = n > 8 ? n / 4 : 0, b = n > 8 ? n - n / 4 : n;
  long sx = 0, sy = 0;
  for (int i = a; i < b; i++) { sx += tbx[i]; sy += tby[i]; }
  rx = sx / (b - a); ry = sy / (b - a);
  return true;
}
void onGesture(int dx, int dy) {
  int horiz = (HORIZ_IS_RAW_Y ? dy : dx) * HORIZ_SIGN, vert = (HORIZ_IS_RAW_Y ? dx : dy) * VERT_SIGN;
  (void)horiz; (void)vert;
  bool swipe = false;                        // niente scorrimenti: sul resistivo ogni tocco e un tocco
  lastTouchAt = millis();                    // un tocco riporta la modalita di prima (se era in Tranquilla da sola)
  int rx = 0, ry = 0, sx = 0, sy = 0;
  if (touchPoint(rx, ry)) touchToScreen(rx, ry, sx, sy);
  Serial.printf("tocco: schermo x=%d y=%d (grezzo %d,%d, %d letture)\n", sx, sy, rx, ry, nTouch);
  if (scene == S_ALERT) { endAlert(true); return; }
  if (tutStep >= 0) { tutNext = 0; return; }                         // nel tutorial ogni tocco va avanti
  if (menuOpen) { if (!swipe) menuTap(sx, sy); return; }
  if (swipe || (menuBtnUntil && inMenuBtn(sx, sy))) { openMenu(); return; }
  if (appConnected() && !qsFlag) sendTouch("tap", "");             // l'app decide la scena (app, PC e scheda allineati)
  else wake();                                                      // da sola: la scena dopo, e un minuto di scene
  showMenuBtn();
}
void pollTouch(uint32_t now) {
  int x, y;
  bool down = readTouch(x, y);
  if (down) {
    lastSeen = now;
    if (!wasDown) { wasDown = true; startX = x; startY = y; downAt = now; nTouch = 0; }
    lastX = x; lastY = y;
    if (nTouch < TBUF) { tbx[nTouch] = x; tby[nTouch] = y; }
    nTouch++;
  } else if (wasDown && now - lastSeen > 60) {
    wasDown = false;
    if (now - downAt > 30) onGesture(lastX - startX, lastY - startY);
  }
}

// ---------- tasto BOOT: colori ----------
// Va tenuto premuto 2 s: quando il PC apre la porta USB il circuito di programmazione abbassa BOOT per un attimo,
// e prima bastava quello per cambiare i colori da solo.
bool bootWas = false;
uint32_t bootDownAt = 0;
void pollBoot(uint32_t now) {
  bool down = digitalRead(KEY_BOOT) == LOW;
  if (!down) { bootDownAt = 0; bootWas = false; return; }
  if (!bootDownAt) bootDownAt = now;
  bool p = now - bootDownAt >= 2000;
  if (p && !bootWas) {
    colorMode = (colorMode + 1) % 4; prefs.putInt("cmode3", colorMode); applyColorMode();
    gfx->fillScreen(0xF800); gfx->fillRect(0, SH / 3, SW, SH / 3, 0x07E0); gfx->fillRect(0, 2 * SH / 3, SW, SH / 3, 0x001F);   // rosso, verde, blu
    char t[40]; snprintf(t, sizeof(t), "Colori %d/4", colorMode + 1);
    textC(t, 30, &FreeSansBold12pt7b, 0xFFFF);
    textC("Tieni BOOT 2 s per cambiare", SH - 14, &FreeSans9pt7b, 0xFFFF);
    labelUntil = now + 3500;
    Serial.printf("colori: modo %d\n", colorMode);
  }
  bootWas = p;
}

void setup() {
  Serial.begin(115200);
  gpio_deep_sleep_hold_dis();                // dopo lo spegnimento: i pin tenuti fermi tornano liberi
  for (int p : {LCD_BL, LED_R, LED_G, LED_B, AUDIO_EN, TP_CS}) gpio_hold_dis((gpio_num_t)p);
  pinMode(LCD_BL, OUTPUT);
  pinMode(TP_CLK, OUTPUT); pinMode(TP_DIN, OUTPUT); pinMode(TP_CS, OUTPUT);
  pinMode(TP_DOUT, INPUT); pinMode(TP_IRQ, INPUT); pinMode(KEY_BOOT, INPUT_PULLUP);
  digitalWrite(TP_CS, HIGH); digitalWrite(TP_CLK, LOW);
  prefs.begin("deskbuddy", false);
  ci = constrain(prefs.getInt("char", 0), 0, CHARACTER_COUNT - 1);
  offMode = constrain(prefs.getInt("omode", 0), 0, 2);
  lv = constrain(prefs.getInt("lv", 5), 1, 5);
  bpOn = prefs.getBool("bp", true);
  smOn = prefs.getBool("sm", true);
  charRandom = prefs.getBool("chr", false);
  aqMin = constrain(prefs.getInt("aq", 15), 0, 600);
  ohStart = prefs.getInt("ohs", 0); ohEnd = prefs.getInt("ohe", 24);
  colorMode = constrain(prefs.getInt("cmode3", 1), 0, 3);
  backlight(BRIGHTNESS);
  if (!gfx->begin(40000000)) Serial.println("gfx->begin() fallito");
  rotIdx = constrain(prefs.getInt("rot4", 0), 0, 3);
  gfx->setRotation(curRot());
  gfx->setTextWrap(false);                   // un testo troppo lungo non va a capo da solo (finirebbe fuori posto)
  SW = gfx->width(); SH = gfx->height();
  panelLikeFreenove();
  applyColorMode();
  randomSeed(esp_random());
  fsOk = LittleFS.begin(true, "/littlefs", 10, "spiffs");      // la prima volta formatta (qualche secondo)
  if (fsOk) LittleFS.remove("/tmp.dba");
  Serial.printf("memoria per le mascotte: %s, libera %u byte\n", fsOk ? "ok" : "NON disponibile", fsOk ? (unsigned)(LittleFS.totalBytes() - LittleFS.usedBytes()) : 0);
  bleBegin();
  Serial.printf("Desk Buddy: pronto (%dx%d, personaggio %s, colori %d, Bluetooth \"Desk Buddy\", memoria libera %u)\n", SW, SH, C().id, colorMode, ESP.getFreeHeap());
  esp_sleep_wakeup_cause_t why = esp_sleep_get_wakeup_cause();
  if (rtcQuiet == RTC_QUIET_MAGIC && (why == ESP_SLEEP_WAKEUP_TIMER || why == ESP_SLEEP_WAKEUP_EXT0)) {
    rtcQuiet = 0;                                                         // si riprende la Tranquilla da dove era
    uint32_t now = millis();
    welcomeUntil = 0; welcomeStep = 1;
    nextEyes = now + rtcEyesIn; nextBreak = now + rtcBreakIn; breakStep = -1; stepEnd = 0;
    if (rtcTs) { tsBase = rtcTs; tsAt = now; }
    qsFlag = rtcQs != 0;                                                  // la Tranquilla dell'app continua finche l'app non dice altro
    lastTouchAt = rtcResting ? now - (uint32_t)aqMin * 60000UL : now;    // "da sola" resta da sola, finche non la tocchi
    scene = S_BLACK; backlight(0);
    if (why == ESP_SLEEP_WAKEUP_EXT0) { lastTouchAt = now; wake(); }      // un tocco: il solito minuto di scene
    Serial.printf("sveglia dalla Tranquilla (%s)\n", why == ESP_SLEEP_WAKEUP_TIMER ? "timer" : "tocco");
  } else {
    welcomeUntil = millis() + WELCOME_MS; welcomeStep = 0; nextScene = 0;  // benvenuto a ogni accensione
    if (!prefs.getBool("tut", false)) startTutorial();                   // la prima volta: il tutorial di Clawd
  }
}

void loop() {
  uint32_t now = millis();
  readSerial();
  readBle();
  pollTouch(now);
  pollBoot(now);
  if (menuOpen) {                            // il menu resta finche lo usi (si chiude da solo dopo 12 s)
    if (now >= menuUntil) closeMenu();
    return;
  }
  if (menuBtnUntil && now >= menuBtnUntil) hideMenuBtn();
  if (tutStep >= 0) { tutorialTick(now); if (tutStep >= 0) tickScene(now); return; }
  if (labelUntil) {                          // finita la schermata di prova dei colori: si torna alla scena
    if (now < labelUntil) return;
    labelUntil = 0; scene = S_NONE;
    if (!appConnected()) resetOffMode(); else showByName("walking");
  }

  if (bannerUntil && now >= bannerUntil) {                            // finito l'avviso: si ridisegna la scena
    bannerUntil = 0;
    if (scene == S_ANIM && cur) setScene(S_ANIM, cur); else if (scene == S_EYES) setScene(S_EYES);
  }
  if (scene == S_ALERT) {
    if (now >= alertUntil) { endAlert(false); if (!appConnected()) resetOffMode(); else showByName("walking"); }
    return;
  }
  if (now - battAt > 30000 || !battAt) { battAt = now; battMv = readBattMv(); if (appConnected()) sendBattery(); }
  if (appConnected() && !qsFlag) {           // l'app comanda (anche il nero): si resta su quello che ha mandato
    wasConnected = true;
    if (scene == S_NONE || scene == S_OFF) showByName("walking");
  } else {
    if (wasConnected) { wasConnected = false; welcomeUntil = 0; lastTouchAt = now; resetOffMode(); }   // l'app non c'e piu: si fa da sola
    offlineTick(now);
  }
  tickScene(now);
}
