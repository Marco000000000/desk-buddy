// Primo firmware di prova: Clawd sullo schermo della Freenove FNK0114A, senza collegamento al PC.
//
//  A riposo: ogni tanto lo schermo si spegne; poi si riaccende con una di queste scene, a caso:
//    - Clawd che dorme   - gli occhi che guardano intorno   - Clawd che si nasconde dietro il bordo   - il detective
//  Se tocchi lo schermo: si gira tra le altre animazioni, 15 secondi l'una, con 5 secondi di nero in mezzo.
//  Le animazioni vanno avanti e poi tornano indietro (non ripartono da capo).
//  Un altro tocco salta alla prossima animazione. Dopo 2 minuti senza toccare si torna a riposo.
//  (Il trascinamento a destra / in basso per cambiare personaggio e modalita arriva nel prossimo firmware.)
//
// Animazioni: clawd_anims.h (generato da tools/make_clawd_header.py).
#include <Arduino_GFX_Library.h>
#include "pins.h"
#include "clawd_anims.h"

#define IPS true                    // inversione colori del pannello (vedi esempio 03_schermo)
#define BGR false                   // ordine dei colori (su questa scheda il blu usciva al posto dell'arancione: false)
#define ROTATION 1                  // 1 = orizzontale 320x240; 3 = orizzontale capovolto; 0 = verticale

// ---- tempi (millisecondi): cambia qui ----
#define AWAKE_MS     20000          // a riposo: quanto resta accesa una scena
#define OFF_MS       40000          // a riposo: quanto resta spento lo schermo
#define ANIM_MS      15000          // dopo un tocco: quanto dura ogni animazione
#define BLACK_MS      5000          // dopo un tocco: nero tra una animazione e l'altra
#define IDLE_BACK_MS 120000         // dopo un tocco: se nessuno tocca per tanto, si torna a riposo

#define BRIGHTNESS 120              // luminosita della retroilluminazione, 0-255 (piu bassa = colori meno sbiaditi, neri piu scuri)
#define CELL_BIG 7                  // pixel per cella (si scende a 6, 5, 4 se l'animazione e larga o manca memoria)
#define UP_SHIFT 28                 // di quanti pixel il personaggio sta piu in alto del centro

Arduino_DataBus *bus = new Arduino_ESP32SPI(LCD_DC, LCD_CS, LCD_SCK, LCD_MOSI, GFX_NOT_DEFINED, HSPI);
Arduino_GFX *gfx = new Arduino_ST7789(bus, GFX_NOT_DEFINED, 0, IPS, LCD_W, LCD_H);
// il palco e un'immagine in memoria grande quanto l'animazione, che si manda allo schermo tutta insieme: niente sfarfallio
Arduino_Canvas *stage = nullptr;
int CELL = CELL_BIG;
int SW = 0, SH = 0;                         // larghezza e altezza dello schermo dopo la rotazione

static const uint16_t EYES_BG = 0xDBAA;     // arancione di Clawd
static const uint16_t EYES_FG = 0x10A2;     // quasi nero

// ---------- schermo ----------
void ruota(uint8_t r) {                      // la libreria non imposta BGR: lo riscriviamo (vedi 03_schermo)
  gfx->setRotation(r);
  static const uint8_t madctl[4] = {0x00, 0x60, 0xC0, 0xA0};
  bus->beginWrite();
  bus->writeC8D8(0x36, madctl[r & 3] | (BGR ? 0x08 : 0x00));
  bus->endWrite();
}

void backlight(bool on) { analogWrite(LCD_BL, on ? BRIGHTNESS : 0); }

static inline uint8_t cellAt(const uint8_t *fr, int i) {
  uint8_t v = pgm_read_byte(fr + (i >> 1));
  return (i & 1) ? (v & 0x0F) : (v >> 4);
}

// il palco per questa animazione: la cella piu grande che sta nello schermo e in memoria, centrato in orizzontale e un po' in alto
void makeStage(const ClawdAnim &a) {
  if (stage) { delete stage; stage = nullptr; }
  for (int c = CELL_BIG; c >= 3; c--) {
    int w = a.w * c, h = a.h * c;
    if (w > SW || h > SH) continue;
    int x = (SW - w) / 2, y = max(4, (SH - h) / 2 - UP_SHIFT);
    Arduino_Canvas *cv = new Arduino_Canvas(w, h, gfx, x, y);
    if (cv->begin(GFX_SKIP_OUTPUT_BEGIN)) { stage = cv; CELL = c; return; }
    delete cv;
  }
}

void drawFrame(const ClawdAnim &a, int k) {
  if (!stage) return;
  stage->fillScreen(0);
  const uint8_t *fr = a.data + (size_t)k * ((a.w * a.h + 1) / 2);
  for (int y = 0; y < a.h; y++) {
    int x = 0;
    while (x < a.w) {                        // celle vicine dello stesso colore = un solo rettangolo
      uint8_t v = cellAt(fr, y * a.w + x);
      int x2 = x + 1;
      while (x2 < a.w && cellAt(fr, y * a.w + x2) == v) x2++;
      if (v) stage->fillRect(x * CELL, y * CELL, (x2 - x) * CELL, CELL, pgm_read_word(a.pal + v));
      x = x2;
    }
  }
  stage->flush();
}

void drawEyes(bool blink, int glance) {      // come la "faccia" dell'app: tutto lo schermo di Clawd, solo due occhietti quadrati
  int u = min(SW, SH);
  int w = (int)(u * 0.2f), h = blink ? 5 : w;
  int cx = SW / 2 + glance, cy = (int)(SH * 0.46f), gap = (int)(u * 0.5f);
  gfx->fillRect(0, cy - w, SW, w * 2, EYES_BG);
  gfx->fillRect(cx - gap / 2 - w / 2, cy - h / 2, w, h, EYES_FG);
  gfx->fillRect(cx + gap / 2 - w / 2, cy - h / 2, w, h, EYES_FG);
}

// ---------- animazioni ----------
int animIndex(const char *name) {
  for (int i = 0; i < CLAWD_COUNT; i++) if (strcmp(CLAWD_ANIMS[i].name, name) == 0) return i;
  return 0;
}

// numero di frame -> frame da mostrare: avanti fino in fondo e poi indietro (0,1,..,n-1,n-2,..,1,0,1,..)
int pingpong(int step, int n) {
  if (n < 3) return step % n;
  int p = step % (2 * n - 2);
  return p < n ? p : 2 * n - 2 - p;
}

// ---------- tocco ----------
// Il pin IRQ del touch va a LOW quando un dito e sullo schermo (basta questo: le coordinate servono col trascinamento).
bool touched() { return digitalRead(TP_IRQ) == LOW; }

// ---------- macchina a stati ----------
enum Mode { REST_AWAKE, REST_OFF, TOUCH_ANIM, TOUCH_BLACK };
Mode mode = REST_AWAKE;
uint32_t phaseStart = 0, frameAt = 0, lastTouch = 0, lastTap = 0;
int current = -1, step = 0;
bool sceneEyes = false;
bool wasDown = false;

// scene di riposo: sleep, occhi, lurking (si nasconde dietro il bordo), magnifier (detective)
const char *REST_SCENES[] = {"sleep", "eyes", "lurking", "magnifier"};
// animazioni dopo il tocco: tutte le altre
const char *TOUCH_ANIMS[] = {"walking", "crab_walking", "waving", "jumping", "jumping_happy", "pointing", "dancing", "laptop",
                             "cloud", "racing_car", "trumpet", "basketball", "skateboard", "soccer", "sailing"};
int lastRest = -1;

void startAnim(int idx) {
  current = idx; step = 0; sceneEyes = false;
  gfx->fillScreen(0);
  makeStage(CLAWD_ANIMS[idx]);
  phaseStart = frameAt = millis();
  Serial.printf("anim: %s\n", CLAWD_ANIMS[idx].name);
}

void startRestAwake() {
  int s;
  do { s = random(4); } while (s == lastRest);
  lastRest = s;
  mode = REST_AWAKE; phaseStart = millis();
  backlight(true);
  Serial.printf("riposo: sveglio con %s\n", REST_SCENES[s]);
  if (strcmp(REST_SCENES[s], "eyes") == 0) {
    sceneEyes = true; current = -1;
    gfx->fillScreen(EYES_BG);
  } else {
    startAnim(animIndex(REST_SCENES[s]));
    mode = REST_AWAKE;
  }
}

void startRestOff() {
  mode = REST_OFF; phaseStart = millis();
  gfx->fillScreen(0);
  backlight(false);
  Serial.println("riposo: schermo spento");
}

void startTouchAnim() {
  int next;
  do { next = animIndex(TOUCH_ANIMS[random(sizeof(TOUCH_ANIMS) / sizeof(TOUCH_ANIMS[0]))]); } while (next == current);
  mode = TOUCH_ANIM;
  backlight(true);
  startAnim(next);
  mode = TOUCH_ANIM;
}

void startTouchBlack() {
  mode = TOUCH_BLACK; phaseStart = millis();
  gfx->fillScreen(0);
  Serial.println("nero");
}

void playCurrent(uint32_t now, bool bounce) {
  const ClawdAnim &a = CLAWD_ANIMS[current];
  if (now - frameAt >= a.hold_ms) {
    frameAt = now;
    drawFrame(a, bounce ? pingpong(step, a.frames) : step % a.frames);
    step++;
  }
}

void showEyes(uint32_t t) {
  uint32_t bp = t % 3400;                    // una strizzata ogni 3,4 secondi
  uint32_t gp = t % 6500;                    // ogni tanto guarda di lato
  int glance = (gp > 2200 && gp < 3400) ? -8 : (gp > 4600 && gp < 5800) ? 8 : 0;
  drawEyes(bp > 3200, glance);
}

void setup() {
  Serial.begin(115200);
  pinMode(LCD_BL, OUTPUT);
  backlight(true);
  pinMode(TP_IRQ, INPUT);                    // 36: niente pull-up interno, ce n'e uno esterno
  if (!gfx->begin(40000000)) Serial.println("gfx->begin() fallito");
  ruota(ROTATION);
  SW = gfx->width(); SH = gfx->height();
  Serial.printf("schermo %dx%d, celle da %d px\n", SW, SH, CELL);
  randomSeed(esp_random());
  Serial.println("Clawd: pronto. Tocca lo schermo per far girare le animazioni.");
  startRestAwake();
}

void loop() {
  uint32_t now = millis();

  // un tocco = il dito appena appoggiato (con un po' di antirimbalzo)
  bool down = touched();
  bool tap = down && !wasDown && now - lastTap > 400;
  wasDown = down;
  if (tap) {
    lastTap = lastTouch = now;
    Serial.println("tocco");
    startTouchAnim();                        // dal riposo o durante il giro: si passa alla prossima animazione
    return;
  }

  switch (mode) {
    case REST_AWAKE:
      if (now - phaseStart >= AWAKE_MS) { startRestOff(); break; }
      if (sceneEyes) { showEyes(now - phaseStart); delay(40); }
      else playCurrent(now, strcmp(CLAWD_ANIMS[current].name, "sleep") != 0);
      break;
    case REST_OFF:
      if (now - phaseStart >= OFF_MS) startRestAwake();
      break;
    case TOUCH_ANIM:
      if (now - lastTouch >= IDLE_BACK_MS) { startRestAwake(); break; }
      if (now - phaseStart >= ANIM_MS) { startTouchBlack(); break; }
      playCurrent(now, true);
      break;
    case TOUCH_BLACK:
      if (now - lastTouch >= IDLE_BACK_MS) { startRestAwake(); break; }
      if (now - phaseStart >= BLACK_MS) startTouchAnim();
      break;
  }
}
