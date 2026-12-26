# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Alkha
"""Konstanta bersama."""
from apd_i18n import tr


# Isi awal untuk sketch baru
def template_sketch():
    """Isi awal sketch baru (komentarnya mengikuti bahasa aplikasi)."""
    return tr("""void setup() {
  // kode yang berjalan sekali saat board menyala
}

void loop() {
  // kode yang berjalan berulang-ulang
}
""")
# Board yang sering dipakai, ditampilkan di grup "Populer"
POPULER = [
    "esp32:esp32:esp32", "esp32:esp32:esp32s3", "esp32:esp32:esp32c3",
    "esp32:esp32:esp32s2", "esp32:esp32:esp32c6",
    "arduino:avr:uno", "arduino:avr:nano", "arduino:avr:mega",
]
BAUD = ["300", "1200", "2400", "4800", "9600", "19200", "38400", "57600",
        "74880", "115200", "230400", "250000", "500000", "1000000", "2000000"]
AKHIRAN = {  # kunci tetap disimpan di config; tampilannya diterjemahkan lewat label_akhiran()
    "none": "",
    "lf": "\n",
    "cr": "\r",
    "crlf": "\r\n",
}
AKHIRAN_LAMA = {"Tanpa akhiran": "none", "Newline": "lf", "Carriage return": "cr", "Newline + Carriage return": "crlf"}
def label_akhiran(kunci):
    return {"none": tr("Tanpa akhiran"), "lf": "Newline", "cr": "Carriage return",
            "crlf": "Newline + Carriage return"}[kunci]
