// Firmware node simulasi (ESP32) untuk Wokwi -- cermin edge/node.py.
// Kontrak pesan sama; dikirim ke broker publik dengan awalan topik <TOPIC_ROOT>.
// Bridge di edge/mosquitto/mosquitto.conf membuang awalan itu lalu meneruskan ke mosquitto lokal.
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
#include <esp_sntp.h>
#include <math.h>
#include <vector>

// ---- konfigurasi (samakan TOPIC_ROOT dengan prefix bridge di mosquitto.conf) ----
static const char *WIFI_SSID = "Wokwi-GUEST";
static const char *WIFI_PASS = "";
static const char *MQTT_HOST = "broker.hivemq.com";
static const uint16_t MQTT_PORT = 1883;
static const char *TOPIC_ROOT = "kapuas-demo-7f3a";  // <-- ganti agar unik
// node01 = node yang sama dengan edge/node.py. seq ESP mulai dari 1 tiap run Wokwi, jadi
// jangan jalankan node.py bersamaan dan kosongkan readings node01 sebelum demo; msg_id lama
// yang sama akan dibuang diam-diam oleh ON CONFLICT.
static const char *NODE_ID = "node01";

static const int PIN_POT = 34;     // potensiometer = sensor muka air
static const int PIN_BTN = 4;      // tombol = surge on/off (INPUT_PULLUP, aktif LOW)
static const int PIN_LED = 2;      // LED = alarm lokal (Waspada ke atas)
static const int PIN_BUZZER = 15;  // buzzer = alarm lokal (Siaga ke atas, berbunyi putus-putus)
// Kontrak: 1 pesan/menit (60000). Demo dipercepat ke 5 dtk -- WAJIB dicatat di laporan/B5.
static const uint32_t PERIOD_MS = 5000;
static const uint32_t SAMPLE_MS = 200;    // sensor & alarm lokal dievaluasi terus, bukan hanya saat kirim
static const float LEVEL_MIN_CM = 200.0f, LEVEL_MAX_CM = 550.0f, SURGE_CM = 60.0f;
static const int MAX_BUFFER = 5000;
static const int TH_WASPADA = 400, TH_SIAGA = 450, TH_AWAS = 500;  // asumsi prototipe (SIMULASI)
static const uint32_t BACKOFF_MIN_MS = 1000, BACKOFF_MAX_MS = 30000;

AsyncMqttClient mqtt;
Preferences prefs;

struct Record {
  String id;
  uint8_t prio;  // 1 = alarm, 0 = telemetri
  long seq;
  String payload;
};
std::vector<Record> buf;

// Callback AsyncMqttClient berjalan di task async_tcp; ia hanya menyetel flag ini.
// Semua perubahan buffer/file dilakukan di loop() agar tidak ada race.
volatile bool evConnected = false, evDisconnected = false;
volatile uint16_t evAckPid = 0;

bool mqttUp = false, connecting = false;
uint32_t connectStart = 0, nextRetry = 0, backoffMs = BACKOFF_MIN_MS;
uint16_t inflightPid = 0;
String inflightId = "";
long lastSeq = 0;
uint32_t lastSend = 0, lastSample = 0;
bool surge = false, lastBtn = HIGH;
float levelCm = 0;
int level = 0;
char clientId[64];

bool timeValid() { return time(nullptr) > 1700000000; }  // sudah sinkron NTP (> Nov 2023)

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
  long bestSeq = -1;  // lalu telemetri terbaru, baru riwayat
  for (int i = 0; i < (int)buf.size(); i++)
    if (buf[i].prio == 0 && buf[i].seq > bestSeq) { bestSeq = buf[i].seq; best = i; }
  return best;
}

void trySend() {
  if (!mqttUp || inflightPid != 0 || buf.empty()) return;
  int i = nextIndex();
  if (i < 0) return;
  const Record &r = buf[i];
  String topic = String(TOPIC_ROOT) + "/" + NODE_ID + "/" +
                 (r.prio == 1 ? "alarm" : "telemetry");
  uint16_t pid = mqtt.publish(topic.c_str(), 1, false, r.payload.c_str());
  if (pid) { inflightPid = pid; inflightId = r.id; }
}

// ---- callback (task async_tcp): hanya menyetel flag ----
void onConnect(bool) { evConnected = true; }
void onDisconnect(AsyncMqttClientDisconnectReason) { evDisconnected = true; }
void onPublish(uint16_t pid) { evAckPid = pid; }  // hanya 1 in-flight, cukup satu slot

void handleMqttEvents() {
  if (evConnected) {
    evConnected = false;
    mqttUp = true;
    connecting = false;
    backoffMs = BACKOFF_MIN_MS;
    Serial.printf("[mqtt] tersambung ke %s, buffer=%u\n", MQTT_HOST, (unsigned)buf.size());
  }
  if (evDisconnected) {
    evDisconnected = false;
    mqttUp = false;
    connecting = false;
    inflightPid = 0;  // belum ACK -> tetap di buffer untuk dikirim ulang
    inflightId = "";
    nextRetry = millis() + backoffMs;
    Serial.printf("[mqtt] terputus; coba lagi dalam %lu ms\n", (unsigned long)backoffMs);
    backoffMs = min(backoffMs * 2, BACKOFF_MAX_MS);  // exponential backoff
  }
  uint16_t ack = evAckPid;
  if (ack != 0) {
    evAckPid = 0;
    if (ack == inflightPid) {  // PUBACK -> baru dihapus dari buffer
      for (int i = 0; i < (int)buf.size(); i++)
        if (buf[i].id == inflightId) { buf.erase(buf.begin() + i); break; }
      persist();
      Serial.printf("[mqtt] ACK %s, sisa buffer=%u\n", inflightId.c_str(), (unsigned)buf.size());
      inflightPid = 0;
      inflightId = "";
    }
  }
}

void maintainMqtt() {
  uint32_t now = millis();
  if (connecting && now - connectStart > 20000) connecting = false;  // jaga-jaga callback tak datang
  if (WiFi.status() != WL_CONNECTED || mqttUp || connecting || (int32_t)(now - nextRetry) < 0) return;
  IPAddress ip;
  if (!WiFi.hostByName(MQTT_HOST, ip)) {
    nextRetry = now + backoffMs;
    backoffMs = min(backoffMs * 2, BACKOFF_MAX_MS);
    return;
  }
  mqtt.setServer(ip, MQTT_PORT);
  connecting = true;
  connectStart = now;
  mqtt.connect();
}

// Alarm lokal: dievaluasi terus dari sensor, tidak bergantung broker/cloud.
void sampleAndAlarm() {
  bool btn = digitalRead(PIN_BTN);
  if (lastBtn == HIGH && btn == LOW) {
    surge = !surge;
    Serial.printf("[node] surge %s\n", surge ? "ON (+60 cm)" : "OFF");
  }
  lastBtn = btn;

  int raw = analogRead(PIN_POT);  // 0..4095
  levelCm = LEVEL_MIN_CM + (raw / 4095.0f) * (LEVEL_MAX_CM - LEVEL_MIN_CM) + (surge ? SURGE_CM : 0);
  level = alertLevel(levelCm);

  digitalWrite(PIN_LED, level >= 1 ? HIGH : LOW);
  uint32_t beepPeriod = level >= 3 ? 250 : 600;  // Awas berbunyi lebih cepat
  if (level >= 2 && (millis() / beepPeriod) % 2 == 0) tone(PIN_BUZZER, 2000);
  else noTone(PIN_BUZZER);
}

void readAndEnqueue() {
  if (!timeValid()) {  // tanpa RTC, ts_utc baru benar setelah NTP; alarm lokal tetap jalan
    Serial.printf("[node] waktu belum sinkron NTP; cm=%.1f level=%d (alarm lokal aktif, belum dicatat)\n",
                  levelCm, level);
    return;
  }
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
  d["water_level_cm"] = round(levelCm * 10) / 10.0;
  d["battery_pct"] = max(5.0, round((100.0 - seq * 0.05) * 10) / 10.0);  // SIMULASI, turun 0,05%/pesan
  d["alert_level"] = level;
  d["simulated"] = true;
  String payload;
  serializeJson(d, payload);

  enqueue(id, alarm ? 1 : 0, seq, payload);
  Serial.printf("[node] seq=%ld level=%d cm=%.1f %s buffer=%u mqtt=%s\n", seq, level, levelCm,
                alarm ? "ALARM" : "telemetri", (unsigned)buf.size(), mqttUp ? "up" : "down");
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BTN, INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  // Wokwi web tidak punya partisi "spiffs": buffer jatuh ke RAM saja (hilang saat reset).
  // ESP32 fisik dengan skema partisi default punya partisi ini, jadi buffer persisten di sana.
  if (!LittleFS.begin(true)) Serial.println("[node] PERINGATAN: LittleFS gagal; buffer hanya di RAM");
  prefs.begin("kapuas", false);
  lastSeq = prefs.getLong("seq", 0);
  loadBuf();
  Serial.printf("[node] mulai: seq=%ld, buffer dari flash=%u\n", lastSeq, (unsigned)buf.size());

  // Client ID unik per prefix: ID sama di broker publik saling menendang (putus-sambung).
  snprintf(clientId, sizeof clientId, "esp32-%s-%s", TOPIC_ROOT, NODE_ID);
  mqtt.onConnect(onConnect);
  mqtt.onDisconnect(onDisconnect);
  mqtt.onPublish(onPublish);
  mqtt.setClientId(clientId);
  mqtt.setKeepAlive(20);
  mqtt.setCleanSession(false);

  WiFi.begin(WIFI_SSID, WIFI_PASS, 6);  // kanal 6 = Wokwi-GUEST; tidak diblokir: node tetap membaca & alarm walau WiFi mati
  sampleAndAlarm();  // levelCm terisi sebelum pembacaan pertama
}

void loop() {
  static bool wifiUp = false;
  bool w = WiFi.status() == WL_CONNECTED;
  if (w != wifiUp) {
    wifiUp = w;
    Serial.printf("[wifi] %s\n", w ? WiFi.localIP().toString().c_str() : "terputus");
    if (w) {
      // Jam simulasi Wokwi tertinggal tiap kali jaringan tersendat; sinkron ulang tiap 15 dtk (minimum SNTP) agar ts_utc tidak mundur.
      sntp_set_sync_interval(15000);
      configTime(0, 0, "pool.ntp.org", "time.google.com");  // NTP setelah jaringan siap
    }
  }
  uint32_t now = millis();
  if (now - lastSample >= SAMPLE_MS) {
    lastSample = now;
    sampleAndAlarm();
  }
  if (lastSend == 0 || now - lastSend >= PERIOD_MS) {
    lastSend = now ? now : 1;
    readAndEnqueue();
  }
  handleMqttEvents();
  maintainMqtt();
  trySend();
  delay(10);
}
