// Firmware node simulasi (ESP32) untuk Wokwi -- cermin edge/node.py.
// Kontrak pesan sama; dikirim ke broker publik dengan awalan topik <TOPIC_ROOT>.
// Relay (edge/relay.py) membuang awalan itu lalu meneruskan ke mosquitto lokal.
//
// ponytail: buffer ring disimpan di LittleFS dan ditulis ulang tiap perubahan;
//   cukup untuk 1 pesan/menit (<=5000). Ganti ke log append + indeks jika laju
//   data jauh lebih besar. Topik publik TIDAK aman (anonim) -> hanya SIMULASI.

#include <WiFi.h>
#include <AsyncMqttClient.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <LittleFS.h>
#include <time.h>
#include <math.h>
#include <vector>

// ---- konfigurasi (samakan TOPIC_ROOT dengan PREFIX di edge/relay.py) ----
static const char *WIFI_SSID = "Wokwi-GUEST";
static const char *WIFI_PASS = "";
static const char *MQTT_HOST = "test.mosquitto.org";
static const uint16_t MQTT_PORT = 1883;
static const char *TOPIC_ROOT = "kapuas-demo-7f3a";  // <-- ganti agar unik
static const char *NODE_ID = "node01";

static const int PIN_POT = 34;     // potensiometer = sensor muka air
static const int PIN_BTN = 4;      // tombol = surge (INPUT_PULLUP, aktif LOW)
static const int PIN_LED = 2;      // LED = alarm lokal
static const int PIN_BUZZER = 15;  // buzzer = alarm lokal
static const uint32_t PERIOD_MS = 60000;  // 1 pesan/menit (demo: 3000)
static const int MAX_BUFFER = 5000;
static const int TH_WASPADA = 400, TH_SIAGA = 450, TH_AWAS = 500;

AsyncMqttClient mqtt;
Preferences prefs;

struct Record {
  String id;
  uint8_t prio;
  long seq;
  String payload;
};
std::vector<Record> buf;

bool mqttUp = false;
uint16_t inflightPid = 0;
String inflightId = "";
long lastSeq = 0;
uint32_t lastRead = 0;

String isoNow() {
  time_t t = time(nullptr);
  struct tm tmv;
  gmtime_r(&t, &tmv);
  char o[24];
  strftime(o, sizeof o, "%Y-%m-%dT%H:%M:%SZ", &tmv);
  return String(o);
}

int alertLevel(float cm) {
  if (cm >= TH_AWAS) return 3;
  if (cm >= TH_SIAGA) return 2;
  if (cm >= TH_WASPADA) return 1;
  return 0;
}

void persist() {
  File f = LittleFS.open("/buf.ndjson", "w");
  for (size_t i = 0; i < buf.size(); i++) {
    DynamicJsonDocument d(1024);
    d["id"] = buf[i].id;
    d["prio"] = buf[i].prio;
    d["seq"] = buf[i].seq;
    d["p"] = buf[i].payload;
    serializeJson(d, f);
    f.print('\n');
  }
  f.close();
}

void loadBuf() {
  File f = LittleFS.open("/buf.ndjson", "r");
  if (!f) return;
  while (f.available()) {
    String line = f.readStringUntil('\n');
    line.trim();
    if (!line.length()) continue;
    DynamicJsonDocument d(4096);
    if (deserializeJson(d, line)) continue;
    Record r;
    r.id = (const char *)d["id"];
    r.prio = d["prio"];
    r.seq = d["seq"];
    r.payload = (const char *)d["p"];
    buf.push_back(r);
  }
  f.close();
}

void enqueue(const String &id, uint8_t prio, long seq, const String &payload) {
  Record r;
  r.id = id;
  r.prio = prio;
  r.seq = seq;
  r.payload = payload;
  buf.push_back(r);
  while ((int)buf.size() > MAX_BUFFER) {
    int idx = -1;  // buang telemetri tertua; alarm tidak pernah dibuang
    for (int i = 0; i < (int)buf.size(); i++) {
      if (buf[i].prio == 0) { idx = i; break; }
    }
    if (idx < 0) break;
    buf.erase(buf.begin() + idx);
  }
  persist();
}

int nextIndex() {
  for (int i = 0; i < (int)buf.size(); i++)  // alarm dulu
    if (buf[i].prio == 1) return i;
  int best = -1;
  long bestSeq = -1;  // lalu telemetri terbaru
  for (int i = 0; i < (int)buf.size(); i++)
    if (buf[i].prio == 0 && buf[i].seq > bestSeq) { bestSeq = buf[i].seq; best = i; }
  return best;
}

void trySend() {
  if (!mqttUp || inflightPid != 0 || buf.empty()) return;
  int i = nextIndex();
  if (i < 0) return;
  Record r = buf[i];
  String topic = String(TOPIC_ROOT) + "/" + NODE_ID + "/" +
                 (r.prio == 1 ? "alarm" : "telemetry");
  uint16_t pid = mqtt.publish(topic.c_str(), 1, false, r.payload.c_str());
  if (pid) { inflightPid = pid; inflightId = r.id; }
}

void onPublish(uint16_t pid) {  // PUBACK diterima -> hapus dari buffer
  if (pid != inflightPid) return;
  for (int i = 0; i < (int)buf.size(); i++)
    if (buf[i].id == inflightId) { buf.erase(buf.begin() + i); break; }
  persist();
  inflightPid = 0;
  inflightId = "";
  trySend();
}

void onConnect(bool sessionPresent) {
  mqttUp = true;
  trySend();
}

void onDisconnect(AsyncMqttClientDisconnectReason reason) {
  mqttUp = false;
  inflightPid = 0;  // belum ACK -> biarkan tetap di buffer untuk dikirim ulang
  inflightId = "";
}

void connectMqtt() {
  IPAddress ip;
  if (WiFi.hostByName(MQTT_HOST, ip)) mqtt.setServer(ip, MQTT_PORT);
  mqtt.connect();
}

void readAndPublish() {
  int raw = analogRead(PIN_POT);                 // 0..4095
  float cm = 380.0f + (raw / 4095.0f) * 140.0f;  // 380..520 cm
  if (digitalRead(PIN_BTN) == LOW) cm += 40;     // "surge"
  int level = alertLevel(cm);
  long seq = ++lastSeq;
  prefs.putLong("seq", lastSeq);

  bool alarm = level > 0;
  char seqbuf[8];
  snprintf(seqbuf, sizeof seqbuf, "%06ld", seq);
  String id = String(NODE_ID) + "-" + seqbuf;
  if (alarm) id += "-alarm";

  StaticJsonDocument<384> d;
  d["msg_id"] = id;
  d["node_id"] = NODE_ID;
  d["seq"] = seq;
  d["ts_utc"] = isoNow();
  d["type"] = alarm ? "alarm" : "telemetry";
  d["water_level_cm"] = round(cm * 10) / 10.0;
  d["battery_pct"] = 100;  // simulasi
  d["alert_level"] = level;
  d["simulated"] = true;
  String payload;
  serializeJson(d, payload);

  enqueue(id, alarm ? 1 : 0, seq, payload);
  if (alarm) { digitalWrite(PIN_LED, HIGH); tone(PIN_BUZZER, 2000); }
  else { digitalWrite(PIN_LED, LOW); noTone(PIN_BUZZER); }
  Serial.printf("[node] seq=%ld level=%d cm=%.1f alarm=%d\n", seq, level, cm, alarm);
  trySend();
}

void waitForWifi() {
  while (WiFi.status() != WL_CONNECTED) { delay(200); Serial.print("."); }
  Serial.println();
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BTN, INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  LittleFS.begin(true);
  prefs.begin("kapuas", false);
  lastSeq = prefs.getLong("seq", 0);
  loadBuf();
  configTime(0, 0, "pool.ntp.org", "time.google.com");

  mqtt.onConnect(onConnect);
  mqtt.onDisconnect(onDisconnect);
  mqtt.onPublish(onPublish);
  mqtt.setClientId("esp32-node01");
  mqtt.setKeepAlive(20);
  mqtt.setCleanSession(false);

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  waitForWifi();
  connectMqtt();
}

void loop() {
  static uint32_t lastRetry = 0;
  if (WiFi.status() == WL_CONNECTED && !mqtt.connected() &&
      millis() - lastRetry > 3000) {
    lastRetry = millis();
    connectMqtt();
  }
  if (lastRead == 0 || millis() - lastRead >= PERIOD_MS) {
    lastRead = millis();
    readAndPublish();
  }
  trySend();
  delay(50);
}
