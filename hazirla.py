#!/usr/bin/env python3
"""veri/ klasöründeki ham CSV'lerden asıl uygulamanın (algorithm/) girdisini hazırlar.

    python hazirla.py                       # her şeyi sorar
    python hazirla.py --trafik 30 --nufus 0 --trafo 10 --ceza 20 --kapsama 40

1. Yol grafını temizler: uzun edge'leri böler, en büyük SCC'yi tutar.
2. Her etkenin ham miktarını, bulunduğu yerdeki node'a yazar.
3. Grafı, etkenleri ve adayları uygulamanın okuduğu formatta dosyaya yazar.

Mesafeyle azalma, 0-1 arasına getirme ve yüzdelerle çarpma burada YAPILMAZ,
hepsi asıl uygulamanın işi. Script yalnızca "nerede ne kadar var" bilgisini verir.
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_array
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

KOK = Path(__file__).parent

L = 100  # m, en uzun edge
S = 300  # m, nüfus pikselini node'a bağlama sınırı

# Yol sınıfının trafik yoğunluğu. Ölçüm değil, birimsiz bir tahmin.
HACIM = {
    "motorway": 100, "trunk": 80, "primary": 60, "secondary": 35, "tertiary": 20,
    "unclassified": 10, "residential": 5, "living_street": 3, "service": 2,
}
ETKENLER = {
    "trafik": "Trafik",
    "nufus": "Nüfus",
    "trafo": "Trafoya yakınlık",
    "ceza": "Mevcut istasyonlara yakınlık cezası",
    "kapsama": "Kapsama (maximum coverage)",
}
# m, etkinin yarıya indiği mesafe. Kapsama, seçilen talebin mesafesini kullanır.
YARILANMA = {"trafik": 200, "nufus": 350, "trafo": 200, "ceza": 350}

CEZA_BIRIMLERI = ("istasyon", "soket")
TALEPLER = ("nufus", "trafik")


# ------------------------------------------------------------ kullanıcı girdisi

def yuzde(metin):
    x = float(metin.strip().strip("%").strip().replace(",", "."))
    if not 0 <= x <= 100:
        raise ValueError
    return x


def pozitif(metin):
    x = int(metin)
    if x < 1:
        raise ValueError
    return x


def toplam_100(yuzdeler):
    return abs(sum(yuzdeler.values()) - 100) < 1e-6


def yuzdeleri_sor():
    print("Etkenlerin yüzdelerini gir, toplamları 100 olmalı.")
    while True:
        yuzdeler = {}
        for ad, aciklama in ETKENLER.items():
            kalan = 100 - sum(yuzdeler.values())
            while ad not in yuzdeler:
                try:
                    yuzdeler[ad] = yuzde(input(f"  {aciklama} [kalan %{kalan:g}]: "))
                except ValueError:
                    print("    0 ile 100 arasında bir sayı gir.")
        if toplam_100(yuzdeler):
            return yuzdeler
        print(f"Toplam %{sum(yuzdeler.values()):g} oldu, 100 olmalı. Baştan girelim.")


def secenek_sor(soru, secenekler):
    """Boş bırakılırsa ilk seçenek."""
    while True:
        cevap = input(f"{soru} ({'/'.join(secenekler)}) [{secenekler[0]}]: ").strip().lower()
        if cevap in ("", *secenekler):
            return cevap or secenekler[0]


# ---------------------------------------------------------------------- graf

@dataclass
class Graf:
    """Edge'ler bölünmüş, yalnızca en büyük SCC kalmış, id'ler 0..N-1."""
    latlon: np.ndarray    # N x 2
    u: np.ndarray
    v: np.ndarray
    uzunluk: np.ndarray   # metre
    hacim: np.ndarray
    otoyol: np.ndarray    # edge otoyol mu

    @property
    def n(self):
        return len(self.latlon)


def metreye(latlon, merkez):
    fark = (np.asarray(latlon, dtype=float) - merkez) * 111_195
    return np.column_stack([fark[:, 1] * np.cos(np.radians(merkez[0])), fark[:, 0]])


def en_buyuk_scc(n, u, v):
    _, etiket = connected_components(
        csr_array((np.ones(len(u)), (u, v)), shape=(n, n)), connection="strong")
    return etiket == np.bincount(etiket).argmax()


def graf_kur(nodes, edges):
    latlon = nodes[["lat", "lon"]].to_numpy()
    print(f"  Bölmeden önce en büyük SCC: "
          f"{en_buyuk_scc(len(nodes), edges['from'], edges['to']).sum()} / {len(nodes)} node")

    # Bir yolun iki yönü aynı ara node'ları paylaşır.
    ara, yeni, satirlar = {}, [], []
    for u, v, uz, sinif in edges.itertuples(index=False):
        parca = int(np.ceil(uz / L))
        yol = [u, v]
        if parca > 1:
            anahtar = (min(u, v), max(u, v))
            if anahtar not in ara:
                a, b = latlon[anahtar[0]], latlon[anahtar[1]]
                ilk = len(latlon) + len(yeni)
                yeni += [a + (b - a) * k / parca for k in range(1, parca)]
                ara[anahtar] = list(range(ilk, ilk + parca - 1))
            ic = ara[anahtar]
            yol = [u, *(ic if u < v else ic[::-1]), v]
        uz_parca = uz / (len(yol) - 1)
        satirlar += [(a, b, uz_parca, HACIM[sinif], sinif == "motorway")
                     for a, b in zip(yol, yol[1:])]
    if yeni:
        latlon = np.vstack([latlon, yeni])
    u, v, uz, hacim, otoyol = map(np.array, zip(*satirlar))

    tut = en_buyuk_scc(len(latlon), u, v)
    yeni_id = np.cumsum(tut) - 1
    e = tut[u] & tut[v]
    g = Graf(latlon[tut], yeni_id[u[e]], yeni_id[v[e]], uz[e], hacim[e], otoyol[e])
    print(f"  Böldükten sonra: {g.n} node, {len(g.u)} edge")
    return g


# ------------------------------------------------------------------ etkenler

def bagla(g, noktalar):
    """Her nokta için (en yakın node, kuş uçuşu uzaklık). Otoyol node'ları sayılmaz,
    otoyolun kenarındaki bir yere otoyolun ortasından girilemez."""
    normal = np.zeros(g.n, bool)
    normal[g.u[~g.otoyol]] = normal[g.v[~g.otoyol]] = True
    normal = np.flatnonzero(normal)
    merkez = g.latlon.mean(axis=0)
    d, i = cKDTree(metreye(g.latlon[normal], merkez)).query(
        metreye(noktalar[["lat", "lon"]], merkez))
    return normal[i], d


def trafik_miktari(g):
    """Her edge'in hacim * km'sini iki ucuna yarı yarıya paylaştırır.

    Uzunlukla çarpıldığı için bir yolun toplamı, kaç parçaya bölündüğüne bağlı değildir."""
    yari = g.hacim * g.uzunluk / 1000 / 2
    return (np.bincount(g.u, weights=yari, minlength=g.n)
            + np.bincount(g.v, weights=yari, minlength=g.n))


def nufus_miktari(g, nufus):
    """Her pikselin nüfusunu en yakın node'a yazar, S'den uzaktakileri atar."""
    node, d = bagla(g, nufus)
    kisi = nufus["kisi"].to_numpy()
    yakin = d <= S
    print(f"  Node'a bağlanan nüfus: {kisi[yakin].sum():,.0f} / {kisi.sum():,.0f}")
    return np.bincount(node[yakin], weights=kisi[yakin], minlength=g.n)


def nokta_miktari(g, noktalar, agirlik=None):
    """Her noktayı en yakın node'a yazar: nokta sayısı ya da agirlik toplamı."""
    return np.bincount(bagla(g, noktalar)[0], weights=agirlik, minlength=g.n)


# --------------------------------------------------------------------- çıktı

def cikti_yaz(yol, g, etkenler, kapsama, adaylar, k):
    """algorithm/input.hpp'deki Input'un okuduğu format. Etken: (yarılanma, yüzde, miktarlar)

        node_sayisi edge_sayisi etken_sayisi aday_sayisi istasyon_sayisi
        yarilanma yuzde w_0 ... w_(n-1)      her etken için bir satır, ceza yüzdesi negatif
        yarilanma yuzde w_0 ... w_(n-1)      kapsama
        from to uzunluk                      her edge için bir satır
        aday_0 aday_1 ...
    """
    with open(yol, "w", encoding="utf-8") as f:
        f.write(f"{g.n} {len(g.u)} {len(etkenler)} {len(adaylar)} {k}\n")
        for yarilanma, yuzdesi, miktar in [*etkenler, kapsama]:
            f.write(f"{yarilanma} {yuzdesi!r} " + " ".join(f"{x:.8g}" for x in miktar) + "\n")
        f.writelines(f"{u} {v} {uz:.3f}\n" for u, v, uz in zip(g.u, g.v, g.uzunluk))
        f.write(" ".join(map(str, adaylar)) + "\n")


# ------------------------------------------------------------------------ ana

def secenekleri_ekle(p):
    """Modeli belirleyen seçenekler. duyarlilik.py de bunları kullanır."""
    for ad, aciklama in ETKENLER.items():
        p.add_argument(f"--{ad}", type=yuzde, metavar="YÜZDE", help=aciklama)
    p.add_argument("--ceza-birimi", choices=CEZA_BIRIMLERI,
                   help="ceza neye göre artsın (varsayılan: istasyon)")
    p.add_argument("--kapsama-talebi", choices=TALEPLER,
                   help="kapsanan şey ne olsun (varsayılan: nufus)")
    p.add_argument("--k", type=pozitif, default=1, help="yeni istasyon sayısı (varsayılan: 1)")
    p.add_argument("--veri", type=Path, default=KOK / "veri")


def secenekleri_tamamla(p, a):
    """Yüzdeleri döndürür. Hiçbiri verilmediyse sorar, hatalıysa programı bitirir."""
    yuzdeler = {ad: getattr(a, ad) for ad in ETKENLER}
    if all(y is None for y in yuzdeler.values()):
        yuzdeler = yuzdeleri_sor()
        if yuzdeler["ceza"] and not a.ceza_birimi:
            a.ceza_birimi = secenek_sor("Ceza neye göre artsın?", CEZA_BIRIMLERI)
        if yuzdeler["kapsama"] and not a.kapsama_talebi:
            a.kapsama_talebi = secenek_sor("Kapsanan şey ne olsun?", TALEPLER)
    elif None in yuzdeler.values():
        p.error("ya beş yüzdeyi de ver ya da hiçbirini verme")
    elif not toplam_100(yuzdeler):
        p.error(f"yüzdelerin toplamı {sum(yuzdeler.values()):g}, 100 olmalı")
    a.ceza_birimi = a.ceza_birimi or CEZA_BIRIMLERI[0]
    a.kapsama_talebi = a.kapsama_talebi or TALEPLER[0]
    return yuzdeler


def yukle(p, a):
    """CSV'leri okur. Döndürür: graf, aday node'ları, etkenlerin miktarları, otopark tablosu"""
    csv = {ad: pd.read_csv(a.veri / f"{ad}.csv")
           for ad in ("nodes", "edges", "otopark", "istasyon", "nufus", "trafo")}
    print("\nGraf")
    g = graf_kur(csv["nodes"], csv["edges"])

    # Aynı node'a düşen otoparklar tek aday olur.
    otopark = csv["otopark"].assign(node=bagla(g, csv["otopark"])[0])[["node", "lat", "lon"]]
    adaylar = np.unique(otopark["node"])
    print(f"  {len(otopark)} otopark, {len(adaylar)} aday")
    if a.k > len(adaylar):
        p.error(f"--k {a.k}, aday sayısından ({len(adaylar)}) büyük olamaz")

    miktar = {
        "trafik": trafik_miktari(g),
        "nufus": nufus_miktari(g, csv["nufus"]),
        "trafo": nokta_miktari(g, csv["trafo"]),
        "ceza": nokta_miktari(g, csv["istasyon"],
                              csv["istasyon"]["soket"] if a.ceza_birimi == "soket" else None),
    }
    return g, adaylar, miktar, otopark


def etkenleri_kur(miktar, yuzdeler, talep, yarilanma):
    """cikti_yaz'ın istediği (yarılanma, yüzde, miktarlar) üçlüleri: etkenler ve kapsama"""
    # Yüzdesi 0 olan etken puanı değiştirmez, uygulamayı boşuna yavaşlatmasın.
    etkenler = [(yarilanma[ad], -yuzdeler[ad] if ad == "ceza" else yuzdeler[ad], m)
                for ad, m in miktar.items() if yuzdeler[ad] > 0]
    return etkenler, (yarilanma[talep], yuzdeler["kapsama"], miktar[talep])


def main():
    p = argparse.ArgumentParser(
        description="Asıl uygulamanın girdisini hazırlar. Yüzde verilmezse hepsini sorar.")
    secenekleri_ekle(p)
    p.add_argument("--cikti", type=Path, default=KOK / "algorithm" / "izmit.in")
    a = p.parse_args()
    yuzdeler = secenekleri_tamamla(p, a)
    talep = a.kapsama_talebi
    g, adaylar, miktar, otopark = yukle(p, a)

    print("\nEtken       yüzde  yarılanma  toplam miktar")
    birim = {"trafik": "hacim*km", "nufus": "kişi", "trafo": "trafo", "ceza": a.ceza_birimi}
    for ad, m in miktar.items():
        print(f"  {ad:<9} {yuzdeler[ad]:>5g} {YARILANMA[ad]:>8} m  {m.sum():>12,.0f} {birim[ad]}")
    print(f"  {'kapsama':<9} {yuzdeler['kapsama']:>5g} {YARILANMA[talep]:>8} m  (talep: {talep})")

    cikti_yaz(a.cikti, g, *etkenleri_kur(miktar, yuzdeler, talep, YARILANMA), adaylar, a.k)

    # Uygulama node id verir, bu dosya onu haritadaki otoparka geri çevirir.
    aday_csv = a.cikti.with_name(a.cikti.stem + "_adaylar.csv")
    otopark.sort_values("node", kind="stable").to_csv(aday_csv, index=False, lineterminator="\n")
    print(f"\nYazıldı: {a.cikti}\n         {aday_csv}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nİptal edildi.")
