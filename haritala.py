#!/usr/bin/env python3
"""Seçilen istasyonları gerçek harita üzerinde gösteren bir HTML dosyası üretir.

    python haritala.py 1821 16820 31937
    python haritala.py --adaylar algorithm/izmit_adaylar.csv 1821 16820 31937

Node id'leri, asıl uygulamanın verdiği id'lerdir. Adaylar dosyası, o girdiyle birlikte
hazirla.py'nin yazdığı dosya olmalı. Haritanın açılması için internet gerekir.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

KOK = Path(__file__).parent

SAYFA = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Seçilen şarj istasyonları</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html, body, #harita { height: 100%; margin: 0; }
  .secilen {
    background: #c2185b; color: #fff; border: 2px solid #fff; border-radius: 50%;
    font: bold 14px/26px system-ui, sans-serif; text-align: center;
    box-shadow: 0 1px 5px rgba(0, 0, 0, .5);
  }
  .leaflet-tile-pane { filter: grayscale(.75) brightness(1.05); }  /* işaretler öne çıksın */
  .leaflet-popup-content { font: 14px/1.5 system-ui, sans-serif; }
  .leaflet-control-layers { font: 14px/1.7 system-ui, sans-serif; }
  .nokta { display: inline-block; width: 11px; height: 11px; border-radius: 50%; }
</style>
</head>
<body>
<div id="harita"></div>
<script>
const veri = __VERI__;
const harita = L.map("harita", { preferCanvas: true });
// İkisi de anahtar istemez. Biri açılmazsa sağ üstten diğerine geçilir.
const zemin = (adres, kaynak) => L.tileLayer(adres, {
  maxNativeZoom: 18, maxZoom: 20,
  attribution: `&copy; OpenStreetMap katkıcıları, ${kaynak} | İstasyonlar: EPDK`,
});
const zeminler = {
  "Harita": zemin("https://tile.openstreetmap.de/{z}/{x}/{y}.png", "openstreetmap.de"),
  "Yedek harita": zemin("https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png", "HOT / OSM France"),
};
zeminler["Harita"].addTo(harita);
L.control.scale({ imperial: false }).addTo(harita);

const daireler = (noktalar, renk, yaricap, yazi) => L.layerGroup(noktalar.map(n =>
  L.circleMarker([n.lat, n.lon], {
    radius: yaricap, color: "#fff", weight: 1, fillColor: renk, fillOpacity: .9,
  }).bindPopup(yazi(n))));

const adaylar = daireler(veri.adaylar, "#757575", 4, n => `Aday otopark<br>node ${n.node}`);
const mevcut = daireler(veri.mevcut, "#1565c0", 6, n => `Mevcut istasyon<br>${n.soket} soket`);
const secilen = L.layerGroup(veri.secilen.map((n, i) =>
  L.marker([n.lat, n.lon], {
    icon: L.divIcon({ className: "secilen", html: i + 1, iconSize: [30, 30] }),
    zIndexOffset: 1000,
  }).bindPopup(`<b>Seçilen istasyon ${i + 1}</b><br>node ${n.node}<br>${n.lat}, ${n.lon}<br>` +
    `<a href="https://www.openstreetmap.org/?mlat=${n.lat}&mlon=${n.lon}#map=18/${n.lat}/${n.lon}"` +
    ` target="_blank" rel="noopener">OpenStreetMap'te aç</a>`)));

mevcut.addTo(harita);
secilen.addTo(harita);
const ad = (renk, yazi, sayi) => `<span class="nokta" style="background:${renk}"></span> ${yazi} (${sayi})`;
L.control.layers(zeminler, {
  [ad("#c2185b", "Seçilen", veri.secilen.length)]: secilen,
  [ad("#1565c0", "Mevcut istasyon", veri.mevcut.length)]: mevcut,
  [ad("#757575", "Diğer aday", veri.adaylar.length)]: adaylar,
}, { collapsed: false }).addTo(harita);
harita.fitBounds(veri.secilen.map(n => [n.lat, n.lon]), { padding: [60, 60], maxZoom: 16 });
</script>
</body>
</html>
"""


def main():
    p = argparse.ArgumentParser(description="Seçilen istasyonları haritada gösterir.")
    p.add_argument("node", type=int, nargs="+", help="seçilen node id'leri")
    p.add_argument("--adaylar", type=Path, default=KOK / "algorithm" / "izmit_adaylar.csv")
    p.add_argument("--istasyon", type=Path, default=KOK / "veri" / "istasyon.csv")
    p.add_argument("--cikti", type=Path, default=KOK / "harita.html")
    a = p.parse_args()

    # Aynı node'a birden fazla otopark düşebilir, ilki gösterilir.
    adaylar = pd.read_csv(a.adaylar).drop_duplicates("node")
    bilinmeyen = sorted(set(a.node) - set(adaylar["node"]))
    if bilinmeyen:
        p.error(f"bu node'lar {a.adaylar.name} içinde yok: {bilinmeyen}")

    secili = adaylar["node"].isin(a.node)
    veri = {
        # kuzeyden güneye numaralanır
        "secilen": adaylar[secili].sort_values("lat", ascending=False).to_dict("records"),
        "adaylar": adaylar[~secili].to_dict("records"),
        "mevcut": pd.read_csv(a.istasyon).to_dict("records"),
    }
    a.cikti.write_text(SAYFA.replace("__VERI__", json.dumps(veri)), encoding="utf-8")
    print(f"Yazıldı: {a.cikti}")


if __name__ == "__main__":
    main()
