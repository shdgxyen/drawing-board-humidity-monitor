#include <string.h>
#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <esp_timer.h>

#include "web_ui.h"
#include "secrets.h"

/*
  XIAO ESP32C3 三路电容式画板湿度检测 + 单路加热膜控制
  开发环境：Arduino IDE / PlatformIO

  接线：
  Sensor1 AO -> A0 / D0
  Sensor2 AO -> A1 / D1
  Sensor3 AO -> A2 / D2
  Sensor VCC -> 3V3
  Sensor GND -> GND

  AOD4184 模块：
  D3 -> PWM
  XIAO GND -> 控制侧 GND
  升压 5V+ -> 模块 +，升压 5V- -> 模块 -
  加热膜接在模块 + 与 LOAD 之间
*/

const int SENSOR_COUNT = 3;

// XIAO ESP32C3 推荐直接使用 A0/A1/A2 这种 Arduino 引脚名
const int sensorPins[SENSOR_COUNT] = {A0, A1, A2};

// 需要你后面根据实际画板状态校准
// 通常电容式湿度传感器：越干 RAW 越大，越湿 RAW 越小
int dryValue[SENSOR_COUNT] = {3000, 3000, 3000};
int wetValue[SENSOR_COUNT] = {1400, 1400, 1400};

float smoothMoisture[SENSOR_COUNT] = {0, 0, 0};
bool moistureInitialized[SENSOR_COUNT] = {false, false, false};

const float alpha = 0.2f;

// ---------- 加热膜参数 ----------
const int HEATER_PIN = D3;

// 常见 AOD4184 低边开关模块为高电平开启。
// 如果你的模块实测为低电平开启，把它改为 false。
const bool HEATER_ACTIVE_HIGH = true;

// 自动加热已启用；dryValue / wetValue 必须按实际三路传感器标定。
const bool AUTO_HEATING_ENABLED = true;

// 三路中最湿区域达到 60% 时开启；全部降到 45% 以下时关闭。
const float HEATER_ON_MOISTURE = 60.0f;
const float HEATER_OFF_MOISTURE = 45.0f;
const int REQUIRED_STABLE_READINGS = 3;

// 软件保护：单次最多加热 10 分钟，停止后冷却 1 分钟。
const unsigned long MAX_HEATING_TIME_MS = 10UL * 60UL * 1000UL;
const unsigned long COOLDOWN_TIME_MS = 60UL * 1000UL;

// 串口 on 命令只允许短时硬件测试，超时后强制关闭。
const unsigned long MANUAL_HEATING_TEST_MS = 30UL * 1000UL;
const unsigned long SENSOR_UPDATE_INTERVAL_MS = 1000UL;

// 电容式传感器正常值通常不会紧贴 ADC 两端。
// 连续平均值落入这些区域时按传感器/接线故障处理。
const int ADC_FAULT_LOW = 50;
const int ADC_FAULT_HIGH = 4045;
const int MIN_CALIBRATION_SPAN = 200;

enum HeaterState {
  HEATER_IDLE,
  HEATER_HEATING,
  HEATER_MANUAL_TEST,
  HEATER_COOLDOWN,
  HEATER_FAULT
};

HeaterState heaterState = HEATER_IDLE;
volatile bool heaterOutputOn = false;
unsigned long heatingStartedAt = 0;
unsigned long cooldownStartedAt = 0;
int wetStableReadings = 0;
int dryStableReadings = 0;
const char *heaterFaultReason = "none";

bool manualHeaterTestActive = false;
unsigned long manualHeaterStartedAt = 0;

// 独立于网页处理的硬截止定时器。即使遇到很慢的 HTTP 客户端，
// 30 秒手动测试和 10 分钟自动加热上限也能直接拉低 D3。
esp_timer_handle_t heaterSafetyTimer = nullptr;
volatile bool heaterHardCutoffTriggered = false;

const int SERIAL_COMMAND_BUFFER_SIZE = 24;
char serialCommandBuffer[SERIAL_COMMAND_BUFFER_SIZE];
int serialCommandLength = 0;
bool serialCommandOverflow = false;

unsigned long lastSensorUpdateAt = 0;
bool firstSensorUpdate = true;

// ---------- Wi-Fi 路由器与网页监控 ----------
// 请替换为你的 2.4GHz Wi-Fi 名称和密码。ESP32-C3 不支持 5GHz Wi-Fi。
const char *WIFI_SSID = WIFI_SSID_VALUE;
const char *WIFI_PASSWORD = WIFI_PASSWORD_VALUE;
const char *WIFI_HOSTNAME = "huaban-moisture";
const unsigned long WIFI_RECONNECT_INTERVAL_MS = 10UL * 1000UL;
const unsigned long WIFI_STARTUP_TIMEOUT_MS = 30UL * 1000UL;

WebServer webServer(80);
bool webServerReady = false;
bool wifiWasConnected = false;
bool mdnsStarted = false;
unsigned long lastWiFiReconnectAttemptAt = 0;

struct SensorSnapshot {
  int raw;
  float voltage;
  float moisture;
  bool valid;
};

SensorSnapshot latestSensors[SENSOR_COUNT] = {};
bool latestSensorDataReady = false;
bool latestAllSensorsValid = false;
float latestMaxMoisture = 0.0f;
int latestWettestSensor = -1;
unsigned long latestSensorSampleAt = 0;

void serviceSerialAndManualSafety();
void serviceHeaterHardCutoff();
void printWiFiAddress();
void serviceWiFiConnection();
void serviceWebServer();

void printWiFiAddress() {
  Serial.println();
  Serial.println("========================================");
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[WIFI] 当前未连接路由器，尚无网页 IP 地址");
    Serial.println("========================================");
    Serial.println();
    return;
  }

  Serial.println("[WIFI] 路由器连接成功");
  Serial.print("[WEB]  网页地址: http://");
  Serial.println(WiFi.localIP());
  if (mdnsStarted) {
    Serial.print("[WEB]  便捷地址: http://");
    Serial.print(WIFI_HOSTNAME);
    Serial.println(".local");
  }
  Serial.println("[WEB]  以后在串口输入 ip 可随时重新显示地址");
  Serial.println("========================================");
  Serial.println();
}

void serviceWiFiConnection() {
  bool connected = WiFi.status() == WL_CONNECTED;

  if (connected) {
    if (!wifiWasConnected) {
      wifiWasConnected = true;

      if (!webServerReady) {
        webServer.begin();
        webServerReady = true;
      }

      if (!mdnsStarted && MDNS.begin(WIFI_HOSTNAME)) {
        MDNS.addService("http", "tcp", 80);
        mdnsStarted = true;
      }

      printWiFiAddress();
    }
    return;
  }

  if (wifiWasConnected) {
    wifiWasConnected = false;
    if (mdnsStarted) {
      MDNS.end();
      mdnsStarted = false;
    }
    Serial.println("[WIFI] 路由器连接中断，本地湿度控制不受影响");
  }

  unsigned long now = millis();
  if ((unsigned long)(now - lastWiFiReconnectAttemptAt) >= WIFI_RECONNECT_INTERVAL_MS) {
    lastWiFiReconnectAttemptAt = now;
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial.println("[WIFI] 正在重连路由器…");
  }
}

void serviceWebServer() {
  serviceWiFiConnection();
  if (webServerReady && WiFi.status() == WL_CONNECTED) {
    webServer.handleClient();
  }
}

int readAverageADC(int pin, int samples = 30) {
  long sum = 0;

  for (int i = 0; i < samples; i++) {
    sum += analogRead(pin);
    delay(3);
    serviceSerialAndManualSafety();
  }

  return sum / samples;
}

float adcToMoisturePercent(int raw, int dry, int wet) {
  if (dry <= wet) return 0.0f;

  float percent = (float)(dry - raw) * 100.0 / (float)(dry - wet);

  if (percent < 0) percent = 0;
  if (percent > 100) percent = 100;

  return percent;
}

bool isCalibrationValid(int dry, int wet) {
  return dry > wet && (dry - wet) >= MIN_CALIBRATION_SPAN;
}

bool isRawReadingValid(int raw) {
  return raw > ADC_FAULT_LOW && raw < ADC_FAULT_HIGH;
}

void onHeaterSafetyTimer(void *arg) {
  (void)arg;

  // esp_timer 默认在系统定时器任务中回调，不依赖 loop() 是否正处理网页。
  int offLevel = HEATER_ACTIVE_HIGH ? LOW : HIGH;
  digitalWrite(HEATER_PIN, offLevel);
  heaterOutputOn = false;
  heaterHardCutoffTriggered = true;
}

void stopHeaterSafetyTimer() {
  if (heaterSafetyTimer != nullptr && esp_timer_is_active(heaterSafetyTimer)) {
    esp_timer_stop(heaterSafetyTimer);
  }
}

void armHeaterSafetyTimer(unsigned long durationMs) {
  if (heaterSafetyTimer == nullptr) return;

  stopHeaterSafetyTimer();
  esp_err_t result = esp_timer_start_once(
    heaterSafetyTimer,
    static_cast<uint64_t>(durationMs) * 1000ULL
  );
  if (result != ESP_OK) {
    Serial.println("[SAFETY] 独立加热截止定时器启动失败，保留 loop 软件超时保护");
  }
}

void setHeaterOutput(bool turnOn) {
  if (!turnOn) stopHeaterSafetyTimer();
  heaterOutputOn = turnOn;
  int outputLevel = (turnOn == HEATER_ACTIVE_HIGH) ? HIGH : LOW;
  digitalWrite(HEATER_PIN, outputLevel);
}

void enterHeaterCooldown() {
  manualHeaterTestActive = false;
  setHeaterOutput(false);
  heaterState = HEATER_COOLDOWN;
  cooldownStartedAt = millis();
  wetStableReadings = 0;
  dryStableReadings = 0;
}

void enterHeaterFault(const char *reason) {
  manualHeaterTestActive = false;
  setHeaterOutput(false);
  heaterState = HEATER_FAULT;
  heaterFaultReason = reason;
  wetStableReadings = 0;
  dryStableReadings = 0;
}

void serviceHeaterHardCutoff() {
  if (!heaterHardCutoffTriggered) return;

  heaterHardCutoffTriggered = false;
  bool wasManual = manualHeaterTestActive || heaterState == HEATER_MANUAL_TEST;
  bool wasAutomatic = heaterState == HEATER_HEATING;

  // 若定时器与正常关断恰好同时发生，正常关断已经完成，不重复改状态。
  if (!wasManual && !wasAutomatic) return;

  enterHeaterCooldown();
  if (wasManual) {
    Serial.println("[SAFETY] 手动加热达到 30 秒硬上限，已自动关闭");
  } else {
    Serial.println("[SAFETY] 自动加热达到 10 分钟硬上限，已自动关闭");
  }
  Serial.println("[SAFETY] 已进入 60 秒冷却，结束后恢复自动湿度判断");
}

const char *heaterStateName() {
  switch (heaterState) {
    case HEATER_IDLE:
      return "IDLE";
    case HEATER_HEATING:
      return "HEATING";
    case HEATER_MANUAL_TEST:
      return "MANUAL_TEST";
    case HEATER_COOLDOWN:
      return "COOLDOWN";
    case HEATER_FAULT:
      return "FAULT";
  }

  return "UNKNOWN";
}

void handleWebRoot() {
  webServer.sendHeader("Cache-Control", "no-store");
  webServer.send_P(200, "text/html; charset=utf-8", WEB_PAGE);
}

void handleWebStatus() {
  unsigned long now = millis();
  unsigned long cooldownRemainingSec = 0;
  unsigned long manualRemainingSec = 0;

  if (heaterState == HEATER_COOLDOWN) {
    unsigned long elapsed = (unsigned long)(now - cooldownStartedAt);
    if (elapsed < COOLDOWN_TIME_MS) {
      cooldownRemainingSec = (COOLDOWN_TIME_MS - elapsed + 999UL) / 1000UL;
    }
  }

  if (manualHeaterTestActive) {
    unsigned long elapsed = (unsigned long)(now - manualHeaterStartedAt);
    if (elapsed < MANUAL_HEATING_TEST_MS) {
      manualRemainingSec = (MANUAL_HEATING_TEST_MS - elapsed + 999UL) / 1000UL;
    }
  }

  String json;
  json.reserve(1200);
  json += F("{\"heaterOn\":");
  json += (heaterOutputOn ? "true" : "false");
  json += F(",\"gpioLevel\":");
  json += digitalRead(HEATER_PIN);
  json += F(",\"state\":\"");
  json += heaterStateName();
  json += F("\",\"autoEnabled\":");
  json += (AUTO_HEATING_ENABLED ? "true" : "false");
  json += F(",\"fault\":\"");
  json += heaterFaultReason;
  json += F("\",\"dataReady\":");
  json += (latestSensorDataReady ? "true" : "false");
  json += F(",\"allSensorsValid\":");
  json += (latestAllSensorsValid ? "true" : "false");
  json += F(",\"maxMoisture\":");
  if (latestSensorDataReady && latestAllSensorsValid && latestWettestSensor >= 0) {
    json += String(latestMaxMoisture, 1);
  } else {
    json += F("null");
  }
  json += F(",\"wettestSensor\":");
  json += ((latestAllSensorsValid && latestWettestSensor >= 0) ? latestWettestSensor + 1 : 0);
  json += F(",\"thresholdOn\":");
  json += String(HEATER_ON_MOISTURE, 1);
  json += F(",\"thresholdOff\":");
  json += String(HEATER_OFF_MOISTURE, 1);
  json += F(",\"stableReadings\":");
  json += REQUIRED_STABLE_READINGS;
  json += F(",\"cooldownRemainingSec\":");
  json += cooldownRemainingSec;
  json += F(",\"manualRemainingSec\":");
  json += manualRemainingSec;
  json += F(",\"sampleAgeMs\":");
  if (latestSensorDataReady) {
    json += (unsigned long)(now - latestSensorSampleAt);
  } else {
    json += F("null");
  }
  json += F(",\"uptimeSec\":");
  json += now / 1000UL;
  json += F(",\"wifiConnected\":");
  json += (WiFi.status() == WL_CONNECTED ? "true" : "false");
  json += F(",\"wifiRssi\":");
  json += (WiFi.status() == WL_CONNECTED ? WiFi.RSSI() : 0);
  json += F(",\"ip\":\"");
  if (WiFi.status() == WL_CONNECTED) json += WiFi.localIP().toString();
  json += F("\",\"sensors\":[");

  for (int i = 0; i < SENSOR_COUNT; i++) {
    if (i > 0) json += ',';
    json += F("{\"valid\":");
    json += (latestSensorDataReady && latestSensors[i].valid ? "true" : "false");
    json += F(",\"raw\":");
    if (latestSensorDataReady) {
      json += latestSensors[i].raw;
    } else {
      json += F("null");
    }
    json += F(",\"voltage\":");
    if (latestSensorDataReady) {
      json += String(latestSensors[i].voltage, 2);
    } else {
      json += F("null");
    }
    json += F(",\"moisture\":");
    if (latestSensorDataReady && latestSensors[i].valid) {
      json += String(latestSensors[i].moisture, 1);
    } else {
      json += F("null");
    }
    json += '}';
  }

  json += F("]}");
  webServer.sendHeader("Cache-Control", "no-store");
  webServer.send(200, "application/json; charset=utf-8", json);
}

void setupWiFiWebServer() {
  webServer.on("/", HTTP_GET, handleWebRoot);
  webServer.on("/api/status", HTTP_GET, handleWebStatus);
  webServer.on("/favicon.ico", HTTP_GET, []() {
    webServer.send(204, "text/plain", "");
  });
  webServer.onNotFound([]() {
    webServer.send(404, "text/plain; charset=utf-8", "Not found");
  });
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(WIFI_HOSTNAME);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWiFiReconnectAttemptAt = millis();

  Serial.print("[WIFI] 正在连接路由器: ");
  Serial.println(WIFI_SSID);
  Serial.println("[WIFI] 先等待路由器连接，加热输出保持关闭…");

  unsigned long startedAt = millis();
  unsigned long lastProgressAt = startedAt;
  while (WiFi.status() != WL_CONNECTED &&
         (unsigned long)(millis() - startedAt) < WIFI_STARTUP_TIMEOUT_MS) {
    setHeaterOutput(false);
    delay(50);

    unsigned long now = millis();
    if ((unsigned long)(now - lastProgressAt) >= 1000UL) {
      lastProgressAt = now;
      Serial.print('.');
    }
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    // 这里会启动网页服务器、mDNS，并在湿度日志开始前醒目打印 IP。
    serviceWiFiConnection();
    Serial.println("[SYSTEM] Wi-Fi 已就绪，现在开始湿度检测");
    delay(1500);
  } else {
    Serial.println("[WIFI] 启动等待 30 秒仍未连接");
    Serial.println("[WIFI] 为保证本地检测继续运行，程序将后台重连；输入 ip 可查询状态");
  }
}

void printSerialHelp() {
  Serial.println("串口调试命令（115200 波特率）：");
  Serial.println("  on / 1     - 手动开启加热膜，最多 30 秒");
  Serial.println("  off / 0    - 立即关闭加热膜并进入 60 秒冷却");
  Serial.println("  status     - 查看加热状态");
  Serial.println("  ip         - 重新显示网页 IP 地址");
  Serial.println("  help / ?   - 显示命令帮助");
  Serial.println("注意：手动测试不依据湿度启停，请有人看守");
  Serial.println("串口监视器行尾请选择 Newline 或 Both NL & CR");
}

void printHeaterStatus() {
  Serial.print("Heater: ");
  Serial.print(heaterOutputOn ? "ON" : "OFF");
  Serial.print(" | State: ");
  Serial.print(heaterStateName());
  Serial.print(" | Auto: ");
  Serial.print(AUTO_HEATING_ENABLED ? "ENABLED" : "LOCKED");

  if (manualHeaterTestActive) {
    unsigned long elapsed = (unsigned long)(millis() - manualHeaterStartedAt);
    unsigned long remaining = elapsed >= MANUAL_HEATING_TEST_MS
                                ? 0
                                : MANUAL_HEATING_TEST_MS - elapsed;
    Serial.print(" | Manual remaining: ");
    Serial.print((remaining + 999UL) / 1000UL);
    Serial.print(" s");
  }

  if (heaterState == HEATER_COOLDOWN) {
    unsigned long elapsed = (unsigned long)(millis() - cooldownStartedAt);
    unsigned long remaining = elapsed >= COOLDOWN_TIME_MS
                                ? 0
                                : COOLDOWN_TIME_MS - elapsed;
    Serial.print(" | Cooldown remaining: ");
    Serial.print((remaining + 999UL) / 1000UL);
    Serial.print(" s");
  }

  if (heaterState == HEATER_FAULT) {
    Serial.print(" | Reason: ");
    Serial.print(heaterFaultReason);
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print(" | IP: ");
    Serial.print(WiFi.localIP());
  }

  Serial.println();
}

void stopHeatingFromSerial() {
  setHeaterOutput(false);
  manualHeaterTestActive = false;

  if (heaterState == HEATER_FAULT) {
    Serial.println("[SERIAL] 加热膜已关闭；FAULT 状态保持");
    return;
  }

  // 每次 off 都重新计算完整 60 秒冷却，避免湿度仍高时过早重启。
  enterHeaterCooldown();

  Serial.println("[SERIAL] 加热膜已关闭");
  Serial.println("[SAFETY] 已进入 60 秒冷却，结束后恢复自动湿度判断");
}

void startManualHeaterTest() {
  if (heaterState == HEATER_FAULT) {
    Serial.println("[SERIAL] 拒绝开启：系统处于 FAULT，请排除故障后复位");
    return;
  }

  if (manualHeaterTestActive) {
    unsigned long elapsed = (unsigned long)(millis() - manualHeaterStartedAt);
    unsigned long remaining = elapsed >= MANUAL_HEATING_TEST_MS
                                ? 0
                                : MANUAL_HEATING_TEST_MS - elapsed;
    Serial.print("[SERIAL] 加热膜已经开启，重复 on 不会延长计时；剩余 ");
    Serial.print((remaining + 999UL) / 1000UL);
    Serial.println(" 秒");
    return;
  }

  if (heaterState == HEATER_COOLDOWN) {
    unsigned long elapsed = (unsigned long)(millis() - cooldownStartedAt);
    unsigned long remaining = elapsed >= COOLDOWN_TIME_MS
                                ? 0
                                : COOLDOWN_TIME_MS - elapsed;
    Serial.print("[SERIAL] 拒绝开启：正在冷却，剩余 ");
    Serial.print((remaining + 999UL) / 1000UL);
    Serial.println(" 秒");
    return;
  }

  if (heaterOutputOn) {
    Serial.println("[SERIAL] 拒绝开启：加热输出已由其他模式占用");
    return;
  }

  manualHeaterTestActive = true;
  manualHeaterStartedAt = millis();
  wetStableReadings = 0;
  dryStableReadings = 0;
  heaterState = HEATER_MANUAL_TEST;
  setHeaterOutput(true);
  armHeaterSafetyTimer(MANUAL_HEATING_TEST_MS);

  Serial.println("[SERIAL] 加热膜手动开启，30 秒后自动关闭；输入 off 可立即关闭");
}

void updateManualHeaterTestTimeout() {
  if (!manualHeaterTestActive) return;

  unsigned long now = millis();
  if ((unsigned long)(now - manualHeaterStartedAt) < MANUAL_HEATING_TEST_MS) {
    return;
  }

  enterHeaterCooldown();
  Serial.println("[SAFETY] 手动加热达到 30 秒上限，已自动关闭");
  Serial.println("[SAFETY] 已进入 60 秒冷却，结束后恢复自动湿度判断");
}

void processSerialCommand(char *command) {
  int startIndex = 0;
  int endIndex = (int)strlen(command);
  int writeIndex = 0;

  // 只去除首尾空白；命令内部出现空格时应判定为无效。
  while (startIndex < endIndex &&
         (command[startIndex] == ' ' || command[startIndex] == '\t')) {
    startIndex++;
  }
  while (endIndex > startIndex &&
         (command[endIndex - 1] == ' ' || command[endIndex - 1] == '\t')) {
    endIndex--;
  }

  for (int readIndex = startIndex; readIndex < endIndex; readIndex++) {
    char value = command[readIndex];
    if (value >= 'A' && value <= 'Z') value = value - 'A' + 'a';
    command[writeIndex++] = value;
  }
  command[writeIndex] = '\0';

  if (strcmp(command, "on") == 0 || strcmp(command, "1") == 0) {
    startManualHeaterTest();
  } else if (strcmp(command, "off") == 0 || strcmp(command, "0") == 0) {
    stopHeatingFromSerial();
  } else if (strcmp(command, "status") == 0) {
    printHeaterStatus();
  } else if (strcmp(command, "ip") == 0) {
    printWiFiAddress();
  } else if (strcmp(command, "help") == 0 || strcmp(command, "?") == 0) {
    printSerialHelp();
  } else if (command[0] != '\0') {
    Serial.print("[SERIAL] 未知命令：");
    Serial.println(command);
    Serial.println("输入 help 查看可用命令");
  }
}

void readSerialCommands() {
  while (Serial.available() > 0) {
    char value = (char)Serial.read();

    if (value == '\r' || value == '\n') {
      if (serialCommandOverflow) {
        Serial.println("[SERIAL] 命令过长，已丢弃");
      } else if (serialCommandLength > 0) {
        serialCommandBuffer[serialCommandLength] = '\0';
        processSerialCommand(serialCommandBuffer);
      }

      serialCommandLength = 0;
      serialCommandOverflow = false;
      continue;
    }

    if (serialCommandOverflow) continue;

    if (serialCommandLength < SERIAL_COMMAND_BUFFER_SIZE - 1) {
      serialCommandBuffer[serialCommandLength++] = value;
    } else {
      serialCommandOverflow = true;
    }
  }
}

void serviceSerialAndManualSafety() {
  serviceHeaterHardCutoff();
  updateManualHeaterTestTimeout();
  readSerialCommands();
  serviceHeaterHardCutoff();
  updateManualHeaterTestTimeout();
}

void updateHeaterControl(bool allSensorsValid, float maxMoisture) {
  unsigned long now = millis();

  // 故障锁存优先级最高，串口命令也不能绕过。
  if (heaterState == HEATER_FAULT) {
    manualHeaterTestActive = false;
    setHeaterOutput(false);
    return;
  }

  // 手动调试绕过湿度阈值，但受 30 秒独立超时限制。
  if (manualHeaterTestActive) {
    heaterState = HEATER_MANUAL_TEST;
    setHeaterOutput(true);
    return;
  }

  if (!AUTO_HEATING_ENABLED) {
    setHeaterOutput(false);
    heaterState = HEATER_IDLE;
    wetStableReadings = 0;
    dryStableReadings = 0;
    return;
  }

  if (!allSensorsValid) {
    enterHeaterFault("sensor_or_calibration");
    return;
  }

  if (heaterState == HEATER_HEATING &&
      (unsigned long)(now - heatingStartedAt) >= MAX_HEATING_TIME_MS) {
    enterHeaterCooldown();
    Serial.println("[SAFETY] 自动加热达到 10 分钟上限，已关闭并冷却 60 秒");
    return;
  }

  switch (heaterState) {
    case HEATER_IDLE:
      setHeaterOutput(false);
      dryStableReadings = 0;

      if (maxMoisture >= HEATER_ON_MOISTURE) {
        if (wetStableReadings < REQUIRED_STABLE_READINGS) {
          wetStableReadings++;
        }
      } else {
        wetStableReadings = 0;
      }

      if (wetStableReadings >= REQUIRED_STABLE_READINGS) {
        wetStableReadings = 0;
        heatingStartedAt = now;
        heaterState = HEATER_HEATING;
        setHeaterOutput(true);
        armHeaterSafetyTimer(MAX_HEATING_TIME_MS);
        Serial.println("[AUTO] 最湿区域连续 3 次达到 60%，加热膜已开启");
      }
      break;

    case HEATER_HEATING:
      setHeaterOutput(true);
      wetStableReadings = 0;

      if (maxMoisture <= HEATER_OFF_MOISTURE) {
        if (dryStableReadings < REQUIRED_STABLE_READINGS) {
          dryStableReadings++;
        }
      } else {
        dryStableReadings = 0;
      }

      if (dryStableReadings >= REQUIRED_STABLE_READINGS) {
        enterHeaterCooldown();
        Serial.println("[AUTO] 三个区域连续 3 次降到 45% 以下，加热膜已关闭");
      }
      break;

    case HEATER_MANUAL_TEST:
      // 正常情况下会在上方的手动分支处理；这里是失配保护。
      setHeaterOutput(false);
      heaterState = HEATER_IDLE;
      break;

    case HEATER_COOLDOWN:
      setHeaterOutput(false);
      wetStableReadings = 0;
      dryStableReadings = 0;

      if ((unsigned long)(now - cooldownStartedAt) >= COOLDOWN_TIME_MS) {
        heaterState = HEATER_IDLE;
        Serial.println("[CONTROL] 60 秒冷却结束，恢复自动湿度判断");
      }
      break;

    case HEATER_FAULT:
      setHeaterOutput(false);
      break;
  }
}

void setup() {
  // 在串口初始化和延时之前先锁定加热输出为关闭。
  digitalWrite(HEATER_PIN, HEATER_ACTIVE_HIGH ? LOW : HIGH);
  pinMode(HEATER_PIN, OUTPUT);
  setHeaterOutput(false);

  esp_timer_create_args_t heaterTimerArgs = {};
  heaterTimerArgs.callback = &onHeaterSafetyTimer;
  heaterTimerArgs.arg = nullptr;
  heaterTimerArgs.dispatch_method = ESP_TIMER_TASK;
  heaterTimerArgs.name = "heater_cutoff";
  if (esp_timer_create(&heaterTimerArgs, &heaterSafetyTimer) != ESP_OK) {
    heaterSafetyTimer = nullptr;
  }

  Serial.begin(115200);
  delay(1000);

  if (heaterSafetyTimer == nullptr) {
    Serial.println("[SAFETY] 独立加热截止定时器创建失败，使用 loop 软件超时保护");
  }

  analogReadResolution(12);  // 0~4095

  // 按启动顺序先连接路由器并打印网页地址，再启动湿度日志。
  setupWiFiWebServer();

  Serial.println();
  Serial.println("XIAO ESP32C3 三路画板湿度检测 + 加热控制启动");
  Serial.println("湿度引脚：A0, A1, A2 | 加热控制：D3");
  Serial.println("请先观察干燥状态和潮湿状态 RAW 值，再修改 dryValue / wetValue");
  if (AUTO_HEATING_ENABLED) {
    Serial.println("自动加热：ENABLED");
    Serial.println("自动规则：最湿区域 >= 60% 连续 3 次开启，三区域 <= 45% 连续 3 次关闭");
  } else {
    Serial.println("自动加热：LOCKED（完成三路校准后将 AUTO_HEATING_ENABLED 改为 true）");
  }
  Serial.println();
  printSerialHelp();
  Serial.println();
}

void loop() {
  serviceSerialAndManualSafety();
  serviceWebServer();
  serviceSerialAndManualSafety();

  unsigned long now = millis();
  if (!firstSensorUpdate &&
      (unsigned long)(now - lastSensorUpdateAt) < SENSOR_UPDATE_INTERVAL_MS) {
    delay(2);
    return;
  }

  firstSensorUpdate = false;
  lastSensorUpdateAt = now;

  Serial.println("========== Board Moisture ==========");

  bool allSensorsValid = true;
  float maxMoisture = 0.0f;
  int wettestSensor = -1;
  SensorSnapshot nextSensors[SENSOR_COUNT] = {};

  for (int i = 0; i < SENSOR_COUNT; i++) {
    int raw = readAverageADC(sensorPins[i]);
    float voltage = raw * 3.3f / 4095.0f;
    bool calibrationValid = isCalibrationValid(dryValue[i], wetValue[i]);
    bool rawValid = isRawReadingValid(raw);
    bool sensorValid = calibrationValid && rawValid;

    nextSensors[i].raw = raw;
    nextSensors[i].voltage = voltage;
    nextSensors[i].valid = sensorValid;

    Serial.print("S");
    Serial.print(i + 1);
    Serial.print(" | Pin: A");
    Serial.print(i);
    Serial.print(" | RAW: ");
    Serial.print(raw);
    Serial.print(" | Voltage: ");
    Serial.print(voltage, 2);
    Serial.print(" V | ");

    if (!sensorValid) {
      allSensorsValid = false;
      Serial.print("Moisture: INVALID | Fault: ");
      Serial.println(calibrationValid ? "ADC_RANGE" : "CALIBRATION");
      continue;
    }

    float moisture = adcToMoisturePercent(raw, dryValue[i], wetValue[i]);

    if (!moistureInitialized[i]) {
      smoothMoisture[i] = moisture;
      moistureInitialized[i] = true;
    } else {
      smoothMoisture[i] = alpha * moisture + (1.0f - alpha) * smoothMoisture[i];
    }

    nextSensors[i].moisture = smoothMoisture[i];

    if (wettestSensor < 0 || smoothMoisture[i] > maxMoisture) {
      maxMoisture = smoothMoisture[i];
      wettestSensor = i;
    }

    Serial.print("Moisture: ");
    Serial.print(smoothMoisture[i], 1);
    Serial.println(" % | Status: OK");
  }

  // 采样约需 270 ms；采样期间收到的 off 命令在控制决策前优先处理。
  serviceSerialAndManualSafety();
  updateHeaterControl(allSensorsValid, maxMoisture);

  // 三路全部采样和状态更新完成后，再一次性发布给网页。
  for (int i = 0; i < SENSOR_COUNT; i++) {
    latestSensors[i] = nextSensors[i];
  }
  latestAllSensorsValid = allSensorsValid;
  latestMaxMoisture = maxMoisture;
  latestWettestSensor = wettestSensor;
  latestSensorSampleAt = millis();
  latestSensorDataReady = true;

  if (allSensorsValid && wettestSensor >= 0) {
    Serial.print("Wettest: S");
    Serial.print(wettestSensor + 1);
    Serial.print(" | Max moisture: ");
    Serial.print(maxMoisture, 1);
    Serial.println(" %");
  } else {
    Serial.println("Wettest: unavailable (sensor/calibration fault)");
  }

  printHeaterStatus();

  Serial.println();
  serviceWebServer();
  serviceSerialAndManualSafety();
}
