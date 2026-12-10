// =============================================================
//  КУБИК ЛИМИТОВ — 4 экрана по кругу
//  Плата: Waveshare ESP32-C6-LCD-1.3 (ST7789, 240x240)
//
//  Экраны: 1) батарейки  2) график сессии  3) неделя по дням  4) таймер сброса
//  Сейчас включён только экран батареек (NUM_SCREENS = 1)
//  Кнопка BOOT: короткое нажатие — следующий экран,
//               долгое (1 сек) — включить/выключить зеркало.
//
//  Комп присылает строки:
//    S:38.0;W:22.0;F:61.0;R:134;WR:0   (сессия, неделя, Fable, мин до сброса, день сброса недели)
//    H:0,2,5,...                        (20 точек сессии за 5 часов, -1 = нет данных)
//    D:3,5,0,8,4,0,1;N:3                (прирост % по дням, N = день недели первого столбика)
//    T:1;C:2                            (уведомление: 0 нет, 1 задача готова, 2 Claude ждёт тебя; C = сколько)
//
//  ВАЖНО при прошивке: Tools -> USB CDC On Boot: Enabled !
//  Перед прошивкой: remove_autostart.bat, после: install_autostart.bat
// =============================================================

#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <Fonts/FreeSans9pt7b.h>
#include <Fonts/FreeSansBold9pt7b.h>
#include <Fonts/FreeSansBold12pt7b.h>
#include <Fonts/FreeSansBold24pt7b.h>

// ---- Настройки ----
#define SCREEN_TIME  8000          // сколько мс показывать каждый экран
#define ROTATE_180   0             // 1 = перевернуть картинку (если в корпусе она вверх ногами)
#define NUM_SCREENS  1             // 1 = только батарейки; 4 = все экраны по кругу
const char* NICK = "";            // your name on the screen, e.g. "@your_name". Empty = no name

// ---- Пины платы ----
#define PIN_MOSI  6
#define PIN_SCLK  7
#define PIN_CS    14
#define PIN_DC    15
#define PIN_RST   21
#define PIN_BL1   22
#define PIN_BL2   23
#define PIN_BOOT  9

Adafruit_ST7789 tft = Adafruit_ST7789(&SPI, PIN_CS, PIN_DC, PIN_RST);
GFXcanvas16 canvas(240, 240);
uint16_t rowBuf[240];
bool mirror = true;

// ---- Цвета (RGB565) ----
#define C_BG      0x0000
#define C_TEXT    0xDF5F   // светлый текст
#define C_LABEL   0x8D1A   // подписи
#define C_FRAME   0x3B7B   // синие рамки
#define C_EMPTY   0x10C5   // пустые сегменты / дорожки
#define C_ORANGE  0xE407   // звёздочка и ник
#define C_GREEN   0x2E8F
#define C_YELLOW  0xF623
#define C_RED     0xF227
#define C_GREENDK 0x0164   // заливка под графиком
#define C_REDDK   0x3883   // полоса LIMIT

uint16_t levelColor(float p) {
  if (p < 50) return C_GREEN;
  if (p < 80) return C_YELLOW;
  return C_RED;
}

// ---- Данные с компа ----
float session = -1, weekly = -1, fable = -1;
int resetMin = 0, weekResetDay = -1;
int hist[20];  bool haveHist = false;
int days[7];   int firstDay = 0;  bool haveDays = false;
unsigned long lastData = 0, resetBase = 0;
int notifyKind = 0, notifyCount = 0;  unsigned long notifyAt = 0;
String line;
const char* DAY_LETTER[] = {"M", "T", "W", "T", "F", "S", "S"};
const char* DAY_NAME[]   = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"};

int parseList(const char* p, int* out, int maxN) {
  int n = 0;
  while (*p && n < maxN) {
    out[n++] = atoi(p);
    while (*p && *p != ',' && *p != ';') p++;
    if (*p == ',') p++; else break;
  }
  return n;
}

void handleLine(const String& l) {
  const char* c = l.c_str();
  if (l.startsWith("S:")) {
    float s, w, f; int r, wr;
    if (sscanf(c, "S:%f;W:%f;F:%f;R:%d;WR:%d", &s, &w, &f, &r, &wr) == 5) {
      session = s; weekly = w; fable = f; resetMin = r; weekResetDay = wr;
      lastData = resetBase = millis();
      Serial.println("OK");
    }
  } else if (l.startsWith("H:")) {
    haveHist = parseList(c + 2, hist, 20) == 20;
  } else if (l.startsWith("T:")) {
    int k, n;
    if (sscanf(c, "T:%d;C:%d", &k, &n) == 2) {
      if (k && (k != notifyKind || n != notifyCount)) notifyAt = millis();   // новое — вспышка
      notifyKind = k; notifyCount = n;
    }
  } else if (l.startsWith("D:")) {
    haveDays = parseList(c + 2, days, 7) == 7;
    int i = l.indexOf(";N:");
    if (i > 0) firstDay = atoi(c + i + 3) % 7;
  }
}

void readSerial() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n') { handleLine(line); line = ""; }
    else if (ch != '\r' && line.length() < 200) line += ch;
  }
}

// ---- Рисование: базовое ----
void text(const GFXfont* f, const char* s, int x, int y, uint16_t col, int align = 0) { // 0 лево, 1 центр, 2 право
  if (!s || !*s) return;
  canvas.setFont(f);
  canvas.setTextSize(1);
  canvas.setTextColor(col);
  if (align) {
    int16_t x1, y1; uint16_t w, h;
    canvas.getTextBounds(s, 0, y, &x1, &y1, &w, &h);
    x = (align == 1) ? x - w / 2 - x1 : x - w - x1;
  }
  canvas.setCursor(x, y);
  canvas.print(s);
}

void spark(int cx, int cy, float s) {
  for (int i = 0; i < 8; i++) {
    float a = i * 45 * DEG_TO_RAD;
    int len = (i % 2 ? 6 : 9) * s;
    for (int d = -1; d <= 1; d++)
      canvas.drawLine(cx + d, cy, cx + d + cos(a) * len, cy + sin(a) * len, C_ORANGE);
  }
}

void header(const char* title, float t) {
  spark(20, 18, 1.0 + 0.12 * sin(t * 2.5));
  text(&FreeSansBold12pt7b, title, 36, 26, C_TEXT);
}

void arc(int cx, int cy, int rOut, int rIn, float a0, float a1, uint16_t col) {
  const float step = 3.0;
  for (float a = a0; a < a1; a += step) {
    float b = min(a + step, a1);
    float ra = (a - 90) * DEG_TO_RAD, rb = (b - 90) * DEG_TO_RAD;
    int x1 = cx + cos(ra) * rOut, y1 = cy + sin(ra) * rOut;
    int x2 = cx + cos(rb) * rOut, y2 = cy + sin(rb) * rOut;
    int x3 = cx + cos(ra) * rIn,  y3 = cy + sin(ra) * rIn;
    int x4 = cx + cos(rb) * rIn,  y4 = cy + sin(rb) * rIn;
    canvas.fillTriangle(x1, y1, x2, y2, x3, y3, col);
    canvas.fillTriangle(x2, y2, x4, y4, x3, y3, col);
  }
}

// Толстая батарейка: рамка + 10 сегментов + носик
void battery(int x, int y, float p) {
  const int w = 206, h = 36;
  canvas.drawRoundRect(x, y, w, h, 7, C_FRAME);
  canvas.drawRoundRect(x + 1, y + 1, w - 2, h - 2, 6, C_FRAME);
  canvas.fillRoundRect(x + w + 1, y + 9, 6, h - 18, 2, C_FRAME);
  int filled = (p <= 0) ? 0 : min(10, (int)ceil(p / 10.0));
  uint16_t col = levelColor(p);
  const int pad = 5, gap = 3;
  int segW = (w - 2 * pad - 9 * gap) / 10;
  for (int i = 0; i < 10; i++)
    canvas.fillRoundRect(x + pad + i * (segW + gap), y + pad, segW, h - 2 * pad, 3,
                         (p >= 0 && i < filled) ? col : C_EMPTY);
}

int resetLeft() {
  int left = resetMin - (int)((millis() - resetBase) / 60000);
  return left < 0 ? 0 : left;
}

void footer(const char* left) {
  if (left) text(&FreeSans9pt7b, left, 12, 233, C_LABEL);
  text(&FreeSansBold9pt7b, NICK, 228, 233, C_ORANGE, 2);
}

// ---- Экран 1: батарейки ----
void screenBatteries(float t) {
  char b[24];
  header("Claude", t);
  const char* names[3] = {"Session", "Week", "Fable 5.2"};
  float vals[3] = {session, weekly, fable};
  for (int i = 0; i < 3; i++) {
    int y = 50 + i * 58;
    text(&FreeSans9pt7b, names[i], 12, y, C_LABEL);
    if (vals[i] >= 0) snprintf(b, sizeof(b), "%d%%", (int)round(vals[i]));
    else              snprintf(b, sizeof(b), "n/a");
    text(&FreeSansBold12pt7b, b, 220, y + 2, C_TEXT, 2);
    battery(12, y + 6, vals[i]);
  }
  int l = resetLeft();
  snprintf(b, sizeof(b), "Reset %dh %02dm", l / 60, l % 60);
  text(&FreeSansBold9pt7b, b, 12, 233, C_TEXT);
  text(&FreeSansBold9pt7b, NICK, 228, 233, C_ORANGE, 2);
}

// ---- Экран 2: график сессии ----
void screenGraph(float t) {
  char b[16];
  header("Session", t);
  snprintf(b, sizeof(b), "%d%%", (int)round(session));
  text(&FreeSansBold24pt7b, b, 12, 78, C_TEXT);
  text(&FreeSans9pt7b, "of 5h limit", 236, 76, C_LABEL, 2);

  const int gx = 12, gw = 216, gTop = 96, gBot = 208;
  canvas.fillRect(gx, gTop, gw, 14, C_REDDK);
  text(&FreeSans9pt7b, "LIMIT", gx + 4, gTop + 12, C_RED);
  canvas.drawFastHLine(gx, gBot, gw, C_EMPTY);

  if (haveHist) {
    int px = -1, py = -1;
    for (int i = 0; i < 20; i++) {
      if (hist[i] < 0) { px = -1; continue; }
      int x = gx + i * gw / 19;
      int y = gBot - constrain(hist[i], 0, 100) * (gBot - gTop) / 100;
      if (px >= 0) {
        canvas.fillTriangle(px, py, x, y, px, gBot, C_GREENDK);   // заливка под линией
        canvas.fillTriangle(x, y, x, gBot, px, gBot, C_GREENDK);
        for (int d = -1; d <= 1; d++) canvas.drawLine(px, py + d, x, y + d, C_GREEN);
      }
      px = x; py = y;
    }
    if (px >= 0) canvas.fillCircle(px, py, 4, C_GREEN);
  } else {
    text(&FreeSans9pt7b, "collecting data...", 120, 165, C_LABEL, 1);
  }
  footer("last 5h");
}

// ---- Экран 3: неделя по дням ----
void screenWeek(float t) {
  char b[24];
  header("This week", t);
  snprintf(b, sizeof(b), "%d%%", (int)round(weekly));
  text(&FreeSansBold24pt7b, b, 12, 78, C_TEXT);
  text(&FreeSans9pt7b, "used", 236, 76, C_LABEL, 2);

  const int top = 92, bot = 196, gap = 6;
  int bw = (216 - 6 * gap) / 7;
  int mx = 1;
  if (haveDays) for (int i = 0; i < 7; i++) mx = max(mx, days[i]);
  for (int i = 0; i < 7; i++) {
    int x = 12 + i * (bw + gap);
    int v = haveDays ? days[i] : 0;
    int h = max(5, v * (bot - top) / mx);
    uint16_t col = (i == 6) ? C_ORANGE : (v > 0 ? C_GREEN : C_EMPTY);   // сегодня — оранжевый
    canvas.fillRoundRect(x, bot - h, bw, h, 3, col);
    text(&FreeSans9pt7b, DAY_LETTER[(firstDay + i) % 7], x + bw / 2, 214, C_LABEL, 1);
  }
  if (weekResetDay >= 0) snprintf(b, sizeof(b), "resets %s", DAY_NAME[weekResetDay]);
  else                   snprintf(b, sizeof(b), " ");
  footer(b);
}

// ---- Экран 4: таймер сброса ----
void screenTimer(float t) {
  char b[16];
  int l = resetLeft();
  float done = 1.0 - l / 300.0;                 // какая часть 5 часов уже прошла
  if (done < 0) done = 0; if (done > 1) done = 1;
  arc(120, 120, 112, 98, 0, 360, C_EMPTY);
  if (done > 0.005) arc(120, 120, 112, 98, 0, done * 360, C_FRAME);
  // светлая точка на конце дуги
  float a = (done * 360 - 90) * DEG_TO_RAD;
  canvas.fillCircle(120 + cos(a) * 105, 120 + sin(a) * 105, 9, C_TEXT);

  text(&FreeSans9pt7b, "reset in", 120, 86, C_LABEL, 1);
  snprintf(b, sizeof(b), "%d:%02d", l / 60, l % 60);
  text(&FreeSansBold24pt7b, b, 120, 136, C_TEXT, 1);
  text(&FreeSans9pt7b, "h : min", 120, 158, C_LABEL, 1);
  text(&FreeSansBold9pt7b, NICK, 120, 184, C_ORANGE, 1);
}

// ---- Уведомление: задача готова / Claude ждёт тебя ----
void screenNotify(float t) {
  unsigned long age = millis() - notifyAt;
  bool need = notifyKind == 2;
  uint16_t col = need ? C_YELLOW : C_GREEN;

  // первые 1,2 сек — три вспышки, чтобы заметить краем глаза
  if (age < 1200 && (age / 200) % 2 == 0) {
    canvas.fillScreen(col);
    return;
  }

  // пульсирующее кольцо
  float pulse = 0.5 + 0.5 * sin(t * 4);
  arc(120, 120, 112, 104, 0, 360, C_EMPTY);
  float a = fmod(t * 90, 360);
  arc(120, 120, 112, 104, a, a + 90 + 60 * pulse, col);
  arc(120, 120, 112, 104, a + 180, a + 270 + 60 * pulse, col);

  spark(120, 62, 1.4 + 0.25 * sin(t * 3));
  text(&FreeSansBold24pt7b, need ? "HEY!" : "DONE", 120, 132, col, 1);
  text(&FreeSans9pt7b, need ? "Claude needs you" : "task finished", 120, 158, C_TEXT, 1);
  if (notifyCount > 1) {
    char b[12];
    snprintf(b, sizeof(b), "x%d", notifyCount);
    text(&FreeSansBold12pt7b, b, 120, 188, C_LABEL, 1);
  }
  text(&FreeSansBold9pt7b, NICK, 120, 212, C_ORANGE, 1);
}

// ---- Ожидание данных ----
void screenWaiting(float t) {
  arc(120, 120, 112, 98, 0, 360, C_EMPTY);
  float a = fmod(t * 120, 360);
  arc(120, 120, 112, 98, a, a + 60, C_ORANGE);
  spark(120, 100, 1.3 + 0.2 * sin(t * 2.5));
  text(&FreeSans9pt7b, "waiting for PC", 120, 140, C_LABEL, 1);
  text(&FreeSansBold9pt7b, NICK, 120, 164, C_ORANGE, 1);
}

void pushFrame() {
  uint16_t* buf = canvas.getBuffer();
  tft.startWrite();
  tft.setAddrWindow(0, 0, 240, 240);
  for (int y = 0; y < 240; y++) {
    uint16_t* row = buf + (ROTATE_180 ? (239 - y) : y) * 240;
    if (mirror != (bool)ROTATE_180) { for (int x = 0; x < 240; x++) rowBuf[x] = row[239 - x]; }
    else        { memcpy(rowBuf, row, sizeof(rowBuf)); }
    tft.writePixels(rowBuf, 240);
  }
  tft.endWrite();
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BL1, OUTPUT); digitalWrite(PIN_BL1, HIGH);
  pinMode(PIN_BL2, OUTPUT); digitalWrite(PIN_BL2, HIGH);
  pinMode(PIN_BOOT, INPUT_PULLUP);
  SPI.begin(PIN_SCLK, -1, PIN_MOSI, PIN_CS);
  tft.init(240, 240);
  tft.setSPISpeed(40000000);
  tft.setRotation(0);
  tft.fillScreen(C_BG);
}

int screen = 0;
unsigned long screenStart = 0;

void loop() {
  // Кнопка: короткое — следующий экран, долгое — зеркало
  static unsigned long pressAt = 0;
  static bool wasDown = false;
  bool down = digitalRead(PIN_BOOT) == LOW;
  if (down && !wasDown) pressAt = millis();
  if (!down && wasDown) {
    if (millis() - pressAt > 1000) mirror = !mirror;
    else { screen = (screen + 1) % NUM_SCREENS; screenStart = millis(); }
  }
  wasDown = down;

  readSerial();
  float t = millis() / 1000.0;
  bool fresh = session >= 0 && (millis() - lastData) < 180000;

  if (millis() - screenStart > SCREEN_TIME) { screen = (screen + 1) % NUM_SCREENS; screenStart = millis(); }

  canvas.fillScreen(C_BG);
  if (notifyKind)        screenNotify(t);
  else if (!fresh)       screenWaiting(t);
  else if (screen == 0)  screenBatteries(t);
  else if (screen == 1)  screenGraph(t);
  else if (screen == 2)  screenWeek(t);
  else                   screenTimer(t);
  pushFrame();
}
