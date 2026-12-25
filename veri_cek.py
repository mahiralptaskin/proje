#!/usr/bin/env python3
"""Şarj istasyonu problemi için ham veriyi çeker, C++ tarafına CSV olarak yazar.

    python veri_cek.py                          # İzmit merkez, 5 km
    python veri_cek.py --yaricap 2000           # daha küçük deneme
    python veri_cek.py --merkez 40.80 29.43     # başka bir yer (Gebze)

Çıktı (veri/ klasörü):
    nodes.csv     id,lat,lon              id: 0..N-1
    edges.csv     from,to,uzunluk,sinif   yönlü, metre
    otopark.csv   lat,lon                 aday noktalar
    istasyon.csv  lat,lon,soket           mevcut şarj istasyonları
    trafo.csv     lat,lon
    nufus.csv     lat,lon,kisi            WorldPop pikselleri

Bu betik bilerek ham veri verir. 100 m'den uzun edge'leri bölmek, en büyük
SCC'yi tutmak ve noktaları node'lara bağlamak C++ tarafının işi.

Kaynaklar: OpenStreetMap katkıcıları (ODbL), WorldPop R2025A (CC BY 4.0),
EPDK lisanslı şarj istasyonları listesi. EPDK'ya ulaşılamazsa istasyonlar
OpenStreetMap'ten ve (OCM_KEY tanımlıysa) Open Charge Map'ten alınır.
"""

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import osmnx as ox
import rasterio
import requests
from rasterio.windows import from_bounds
from scipy.spatial import cKDTree

IZMIT = (40.7656, 29.9406)

NUFUS_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/"
    "TUR/v1/100m/constrained/tur_pop_2025_CN_100m_R2025A_v1.tif"
)
EPDK_URL = "https://apigateway.epdk.gov.tr/sarjIstasyonlari/"
OCM_URL = "https://api.openchargemap.io/v3/poi"

SINIFLAR = (
    "motorway|trunk|primary|secondary|tertiary|unclassified|"
    "residential|living_street|service"
)
# Otopark içi yollar (parking_aisle) bilerek dahil: otoparkın kendi yoluna
# bağlanmasını sağlıyorlar.
YOL_FILTRESI = (
    f'["highway"~"^({SINIFLAR})(_link)?$"]'
    '["area"!~"yes"]["access"!~"^(private|no)$"]'
    '["motor_vehicle"!~"^(private|no)$"]["motorcar"!~"^(private|no)$"]'
    '["service"!~"emergency_access"]'
)
KAPALI = {"private", "no"}
VARSAYILAN_SOKET = 2


def yaz(yol, basliklar, satirlar):
    with open(yol, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(basliklar)
        w.writerows(satirlar)
    print(f"  {yol.name:<13} {len(satirlar):>7} satır")


def metreye(latlon, merkez):
    """Küçük bir bölge için yeterli: enlem/boylamı yerel metreye çevirir."""
    a = np.asarray(latlon, dtype=float).reshape(-1, 2)
    y = (a[:, 0] - merkez[0]) * 111_195
    x = (a[:, 1] - merkez[1]) * 111_195 * np.cos(np.radians(merkez[0]))
    return np.column_stack([x, y])


def kutuda(noktalar, merkez, mesafe):
    """Merkezin çevresindeki karenin (yarı kenar: mesafe) içindekiler."""
    if not noktalar:
        return []
    icerde = (np.abs(metreye([n[:2] for n in noktalar], merkez)) <= mesafe).all(axis=1)
    return [n for n, i in zip(noktalar, icerde) if i]


# --------------------------------------------------------------- yol grafı

def yollari_cek(merkez, mesafe):
    # simplify=False: yolun kıvrımlarındaki noktalar da node olarak kalır.
    G = ox.graph_from_point(
        merkez, dist=mesafe, custom_filter=YOL_FILTRESI,
        simplify=False, retain_all=True,
    )
    sira = {osm: i for i, osm in enumerate(sorted(G.nodes))}
    nodes = [
        (i, f"{G.nodes[o]['y']:.7f}", f"{G.nodes[o]['x']:.7f}")
        for o, i in sira.items()
    ]
    # Aynı (u,v) için birden fazla edge varsa en kısası yeter.
    en_iyi = {}
    for u, v, d in G.edges(data=True):
        if u == v:
            continue
        sinif = d["highway"].removesuffix("_link")
        anahtar = (sira[u], sira[v])
        if anahtar not in en_iyi or d["length"] < en_iyi[anahtar][0]:
            en_iyi[anahtar] = (d["length"], sinif)
    edges = [
        (u, v, f"{uz:.2f}", s) for (u, v), (uz, s) in sorted(en_iyi.items())
    ]
    return nodes, edges


# ------------------------------------------------------------- OSM noktaları

def osm_noktalari(merkez, mesafe, tags, kapali_at=True):
    """[(lat, lon, etiketler)] döndürür. Alanlar içlerindeki bir noktaya iner.

    kapali_at: access=private/no olanları at. Trafolarda kapatılır; halka kapalı
    olmaları normaldir."""
    try:
        g = ox.features_from_point(merkez, tags, dist=mesafe)
    except ox._errors.InsufficientResponseError:
        return []
    sonuc = []
    for geom, (_, satir) in zip(g.geometry.representative_point(), g.iterrows()):
        etiket = {
            k: v for k, v in satir.items() if k != "geometry" and isinstance(v, str)
        }
        if kapali_at and etiket.get("access") in KAPALI:
            continue
        sonuc.append((geom.y, geom.x, etiket))
    return sonuc


def sayi(metin):
    m = re.match(r"\s*(\d+)", str(metin))
    return int(m.group(1)) if m else 0


def osm_soket(etiket):
    """capacity varsa o, yoksa socket:<tip> sayılarının toplamı, yoksa 0."""
    if sayi(etiket.get("capacity", "")):
        return sayi(etiket["capacity"])
    return sum(
        sayi(v) for k, v in etiket.items() if re.fullmatch(r"socket:[^:]+", k)
    )


# ----------------------------------------------------------------------- EPDK

def epdk_listesi(onbellek):
    """Türkiye'deki bütün lisanslı istasyonlar. Bir kez iner; yenilemek için dosyayı sil."""
    if onbellek.exists():
        return json.loads(onbellek.read_text(encoding="utf-8"))
    r = requests.get(EPDK_URL, json={}, timeout=120)
    if r.status_code == 429:
        raise RuntimeError("istek kotası doldu, birkaç dakika sonra tekrar dene")
    r.raise_for_status()
    kayitlar = r.json().get("data")
    if not kayitlar:
        raise RuntimeError("boş yanıt geldi")
    onbellek.parent.mkdir(parents=True, exist_ok=True)
    onbellek.write_text(json.dumps(kayitlar, ensure_ascii=False), encoding="utf-8")
    return kayitlar


def epdk_istasyonlari(kayitlar, merkez, mesafe):
    """Bölgedeki halka açık istasyonlar: [(lat, lon, soket)]"""
    return kutuda([
        (float(k["enlem"]), float(k["boylam"]), len(k.get("soketler") or []))
        for k in kayitlar
        if k.get("enlem") and k.get("boylam") and k.get("hizmetSekli") == "HALKA_ACIK"
    ], merkez, mesafe)


# ------------------------------------------------------------ Open Charge Map

def ocm_istasyonlari(merkez, mesafe, anahtar):
    r = requests.get(
        OCM_URL,
        params={
            "latitude": merkez[0], "longitude": merkez[1],
            # kare bölgenin köşelerini de kapsasın
            "distance": mesafe * 2**0.5 / 1000, "distanceunit": "km",
            "maxresults": 5000, "compact": "true", "verbose": "false",
        },
        headers={"X-API-Key": anahtar, "User-Agent": "sarj-heuristik"},
        timeout=60,
    )
    r.raise_for_status()
    sonuc = []
    for p in r.json():
        a = p["AddressInfo"]
        soket = p.get("NumberOfPoints") or sum(
            c.get("Quantity") or 1 for c in p.get("Connections") or []
        )
        sonuc.append((a["Latitude"], a["Longitude"], soket))
    return kutuda(sonuc, merkez, mesafe)  # daire, karenin dışına taşıyor


def birlestir(kaynaklar, merkez, esik=50):
    """Birbirine 50 m'den yakın kayıtları tek istasyon say.

    Aynı kaynağın yakın kayıtları ayrı cihazlardır, soketleri toplanır. Farklı
    kaynaklar aynı cihazları anlatır, en büyük toplam alınır. Soketi bilinmeyen
    kayıt 1 sayılır, hiçbir kaydı bilinmeyen istasyon en az VARSAYILAN_SOKET olur.
    Döndürür: [(lat, lon, soket, soket_biliniyor_mu)]"""
    kayitlar = [(*k, no) for no, liste in enumerate(kaynaklar) for k in liste]
    kumeler = []
    for k in sorted(kayitlar, key=lambda t: -t[2]):
        if kumeler:
            fark = metreye([c[0][:2] for c in kumeler], merkez) - metreye([k[:2]], merkez)
            uzaklik = np.hypot(*fark.T)
            if uzaklik.min() < esik:
                kumeler[int(uzaklik.argmin())].append(k)
                continue
        kumeler.append([k])
    sonuc = []
    for c in kumeler:
        toplam = {}
        for *_, s, no in c:
            toplam[no] = toplam.get(no, 0) + (s or 1)
        biliniyor = any(s for *_, s, _ in c)
        soket = max(toplam.values())
        sonuc.append((*c[0][:2], soket if biliniyor else max(soket, VARSAYILAN_SOKET),
                      biliniyor))
    return sonuc


# -------------------------------------------------------------------- nüfus

def nufus_dosyasi(hedef):
    if hedef.exists():
        return hedef
    print(f"  WorldPop indiriliyor (tüm Türkiye, bir kez): {NUFUS_URL}")
    gecici = hedef.with_suffix(".part")
    with requests.get(NUFUS_URL, stream=True, timeout=60) as r:
        r.raise_for_status()
        toplam = int(r.headers.get("content-length", 0))
        inen = 0
        with open(gecici, "wb") as f:
            for parca in r.iter_content(1 << 20):
                f.write(parca)
                inen += len(parca)
                oran = f" / {toplam / 1e6:.0f}" if toplam else ""
                print(f"\r  {inen / 1e6:.0f}{oran} MB", end="", flush=True)
    print()
    if toplam and inen != toplam:
        sys.exit("İndirme yarım kaldı, tekrar çalıştır.")
    gecici.rename(hedef)
    return hedef


def nufus_oku(tif, kutu):
    bati, guney, dogu, kuzey = kutu
    with rasterio.open(tif) as src:
        w = from_bounds(bati, guney, dogu, kuzey, src.transform)
        w = w.round_offsets().round_lengths()
        veri = src.read(1, window=w, masked=True).filled(0)
        T = src.window_transform(w)
    veri = np.where(np.isfinite(veri), veri, 0)
    satir, sutun = np.nonzero(veri > 0)
    lon = T.c + (sutun + 0.5) * T.a
    lat = T.f + (satir + 0.5) * T.e
    return list(zip(lat, lon, veri[satir, sutun]))


# ---------------------------------------------------------------------- ana

def main():
    p = argparse.ArgumentParser(description="Şarj istasyonu problemi için veri çeker.")
    p.add_argument("--merkez", type=float, nargs=2, default=IZMIT, metavar=("LAT", "LON"))
    p.add_argument("--yaricap", type=float, default=5000,
                   help="adayların arandığı karenin yarı kenarı, metre")
    p.add_argument("--pay", type=float, default=2000,
                   help="yol, nüfus, istasyon ve trafo için ek kenar payı, metre")
    p.add_argument("--cikti", type=Path, default=Path("veri"))
    p.add_argument("--nufus-tif", type=Path,
                   help="WorldPop GeoTIFF'ini elle indirdiysen yolu")
    a = p.parse_args()

    merkez, genis = tuple(a.merkez), a.yaricap + a.pay
    a.cikti.mkdir(parents=True, exist_ok=True)
    ox.settings.requests_timeout = 300
    ox.settings.cache_folder = a.cikti / "onbellek"

    print("Yollar")
    nodes, edges = yollari_cek(merkez, genis)
    yaz(a.cikti / "nodes.csv", ["id", "lat", "lon"], nodes)
    yaz(a.cikti / "edges.csv", ["from", "to", "uzunluk", "sinif"], edges)

    print("Otoparklar (adaylar)")
    otopark = osm_noktalari(merkez, a.yaricap, {"amenity": "parking"})
    yaz(a.cikti / "otopark.csv", ["lat", "lon"],
        [(f"{y:.7f}", f"{x:.7f}") for y, x, _ in otopark])

    print("Mevcut şarj istasyonları")
    try:
        kayitlar = epdk_listesi(a.cikti / "onbellek" / "epdk.json")
        kaynaklar = [epdk_istasyonlari(kayitlar, merkez, genis)]
        print(f"  EPDK: {len(kaynaklar[0])} halka açık kayıt")
    except (requests.RequestException, RuntimeError, ValueError) as h:
        print(f"  UYARI: EPDK listesi alınamadı ({h}).")
        print("  OSM kullanılıyor, liste büyük olasılıkla EKSİK.")
        kaynaklar = [[
            (y, x, osm_soket(e))
            for y, x, e in osm_noktalari(merkez, genis, {"amenity": "charging_station"})
        ]]
        print(f"  OSM: {len(kaynaklar[0])}")
        if os.environ.get("OCM_KEY"):
            kaynaklar.append(ocm_istasyonlari(merkez, genis, os.environ["OCM_KEY"]))
            print(f"  Open Charge Map: {len(kaynaklar[1])}")
        else:
            print("  Open Charge Map atlandı (OCM_KEY tanımlı değil)")
    istasyon = birlestir(kaynaklar, merkez)
    bilinmeyen = sum(not b for *_, b in istasyon)
    yaz(a.cikti / "istasyon.csv", ["lat", "lon", "soket"],
        [(f"{y:.7f}", f"{x:.7f}", s) for y, x, s, _ in istasyon])

    print("Trafolar")
    trafo = osm_noktalari(merkez, genis, {"power": ["substation", "transformer"]},
                          kapali_at=False)
    yaz(a.cikti / "trafo.csv", ["lat", "lon"],
        [(f"{y:.7f}", f"{x:.7f}") for y, x, _ in trafo])

    print("Nüfus")
    tif = a.nufus_tif or nufus_dosyasi(a.cikti / "turkiye_nufus_2025.tif")
    nufus = nufus_oku(tif, ox.utils_geo.bbox_from_point(merkez, genis))
    yaz(a.cikti / "nufus.csv", ["lat", "lon", "kisi"],
        [(f"{y:.6f}", f"{x:.6f}", f"{k:.3f}") for y, x, k in nufus])

    # ---- kontroller
    print("\nKontroller")
    G = nx.DiGraph()
    G.add_nodes_from(n[0] for n in nodes)
    G.add_edges_from((u, v) for u, v, *_ in edges)
    buyuk = max(nx.strongly_connected_components(G), key=len)
    oran = len(buyuk) / len(nodes)
    print(f"  En büyük SCC: {len(buyuk)} / {len(nodes)} node (%{100 * oran:.1f})"
          + ("" if oran >= 0.9 else "   <-- DÜŞÜK, haritaya bak"))
    print(f"  Toplam nüfus: {sum(k for *_, k in nufus):,.0f} kişi "
          f"({2 * genis / 1000:.0f} x {2 * genis / 1000:.0f} km)")
    print(f"  Soket sayısı bilinmeyen istasyon: {bilinmeyen} "
          f"(en az {VARSAYILAN_SOKET} varsayıldı)")
    if otopark:
        icerde = np.array([(float(n[1]), float(n[2])) for n in nodes if n[0] in buyuk])
        d, _ = cKDTree(metreye(icerde, merkez)).query(
            metreye([o[:2] for o in otopark], merkez))
        print(f"  Otopark -> en yakın node: ortanca {np.median(d):.0f} m, "
              f"100 m'den uzak {int((d > 100).sum())} / {len(d)}")
    if len(otopark) < 30:
        print("  UYARI: 30'dan az otopark var, --yaricap değerini büyüt.")
    print(f"\nBitti: {a.cikti.resolve()}")


if __name__ == "__main__":
    main()
