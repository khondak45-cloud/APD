# SPDX-License-Identifier: GPL-3.0-or-later
"""Contoh program bawaan."""
import os
import tkinter as tk

from apd_i18n import tr

LED = "#ifndef LED_BUILTIN\n#define LED_BUILTIN 2  // sesuaikan dengan board\n#endif\n\n"
WIFI = 'const char* SSID = "nama_wifi";\nconst char* SANDI = "sandi_wifi";\n\n'

CONTOH = {
    "Blink": LED + """void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
}

void loop() {
  digitalWrite(LED_BUILTIN, HIGH);
  delay(500);
  digitalWrite(LED_BUILTIN, LOW);
  delay(500);
}
""",
    "HaloSerial": """void setup() {
  Serial.begin(115200);
}

void loop() {
  Serial.println("Halo dari APD");
  delay(1000);
}
""",
    "PindaiWiFi": """#include <WiFi.h>  // ESP32

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
}

void loop() {
  int n = WiFi.scanNetworks();
  for (int i = 0; i < n; i++) {
    Serial.println(WiFi.SSID(i));
  }
  delay(5000);
}
""",
    "DasarOTA": """#include <WiFi.h>  // ESP32
#include <ArduinoOTA.h>

""" + WIFI + """void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  WiFi.begin(SSID, SANDI);
  while (WiFi.status() != WL_CONNECTED) delay(300);
  Serial.println(WiFi.localIP());
  ArduinoOTA.setPassword("ganti_sandi_ini");
  ArduinoOTA.onError([](ota_error_t e) { Serial.printf("Error OTA %u\\n", e); });
  ArduinoOTA.begin();
}

void loop() {
  ArduinoOTA.handle();
}
""",
}


def salin_contoh(nama, induk):
    """Tulis contoh ke folder sketch baru; tidak menimpa yang sudah ada."""
    folder, n = os.path.join(induk, nama), 2
    while os.path.exists(folder):
        folder, n = os.path.join(induk, f"{nama}_{n}"), n + 1
    os.makedirs(folder)
    path = os.path.join(folder, os.path.basename(folder) + ".ino")
    with open(path, "w", encoding="utf-8") as f:
        f.write(CONTOH[nama])
    return path


def menu_contoh(app):
    m = tk.Menu(app, tearoff=0)
    for nama in CONTOH:
        m.add_command(label=nama, command=lambda n=nama: app.buka_path(
            salin_contoh(n, os.path.join(os.path.expanduser("~"), "Arduino"))))
    m.tk_popup(*app.winfo_pointerxy())
