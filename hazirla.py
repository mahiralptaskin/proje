#!/usr/bin/env python3
"""Ham CSV'lerden node ağırlıklarını hesaplar, asıl uygulamanın girdisini hazırlar.

    python hazirla.py                                             # yüzdeleri sorar
    python hazirla.py --trafik 40 --nufus 20 --trafo 10 --kapsama 30

Etkenler yüzdedir, toplamları 100 olmalı. Her etken önce 0-1 arasına getirilir:

    agirlik[v] = (trafik% * trafik[v] + nufus% * nufus[v] + trafo% * trafo[v]) / 100

Kapsama yüzdesi burada hesaba katılmaz, asıl uygulamaya olduğu gibi aktarılır.
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_array
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

LAMBDA_T = 200  # m, trafik etkisinin yarıya indiği mesafe
LAMBDA_A = 200  # m, trafo etkisinin yarıya indiği mesafe
L = 100         # m, en uzun edge
S = 300         # m, nüfus pikselini node'a bağlama sınırı

HACIM = {
    "motorway": 100, "trunk": 80, "primary": 60, "secondary": 35, "tertiary": 20,
    "unclassified": 10, "residential": 5, "living_street": 3, "service": 2,
}
ETKENLER = {
    "trafik": "Trafik (yakındaki yolların yoğunluğu)",
    "nufus": "Nüfus",
    "trafo": "Trafoya yakınlık",
    "kapsama": "Kapsama (maximum coverage)",
}


# ------------------------------------------------------------------ yüzdeler

def yuzde(metin):
    x = float(metin.strip().strip("%").strip().replace(",", "."))
    if not 0 <= x <= 100:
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

def hissedilen_trafik(g):
    """max_e( hacim[e] * 2^(-d(e,v) / LAMBDA_T) ), ileri grafta."""
    kaynak = np.zeros(g.n)
    np.maximum.at(kaynak, g.u, g.hacim)
    np.maximum.at(kaynak, g.v, g.hacim)
    # max(hacim * 2^(-d/λ)) = en kısa yol: hacim farkı, sanal kaynaktan ek mesafe olur.
    # +1: sıfır ağırlıklı edge seyrek matriste kaybolmasın.
    ek = LAMBDA_T * np.log2(kaynak.max() / kaynak) + 1
    u = np.concatenate([g.u, np.full(g.n, g.n)])
    v = np.concatenate([g.v, np.arange(g.n)])
    m = csr_array((np.concatenate([g.uzunluk, ek]), (u, v)), shape=(g.n + 1, g.n + 1))
    d = dijkstra(m, indices=g.n)[:g.n] - 1
    return kaynak.max() * 2 ** (-d / LAMBDA_T)


def node_nufusu(g, xy, piksel_xy, kisi):
    normal = np.zeros(g.n, bool)  # otoyol dışında bir yola değen node'lar
    normal[g.u[~g.otoyol]] = normal[g.v[~g.otoyol]] = True
    aday = np.flatnonzero(normal)
    d, i = cKDTree(xy[aday]).query(piksel_xy)
    yakin = d <= S
    print(f"  Node'a bağlanan nüfus: {kisi[yakin].sum():,.0f} / {kisi.sum():,.0f}")
    return np.bincount(aday[i[yakin]], weights=kisi[yakin], minlength=g.n)


def etkenleri_hesapla(g, nufus, trafo):
    """Her etken için N uzunluğunda, 0-1 arası bir dizi."""
    merkez = g.latlon.mean(axis=0)
    xy = metreye(g.latlon, merkez)
    kisi = node_nufusu(g, xy, metreye(nufus[["lat", "lon"]], merkez),
                       nufus["kisi"].to_numpy())
    d_trafo, _ = cKDTree(metreye(trafo[["lat", "lon"]], merkez)).query(xy)
    return {
        "trafik": hissedilen_trafik(g) / max(HACIM.values()),
        "nufus": kisi / kisi.max(),
        "trafo": 2 ** (-d_trafo / LAMBDA_A),
    }


def agirliklari_hesapla(etkenler, yuzdeler):
    return sum(yuzdeler[ad] * deger for ad, deger in etkenler.items()) / 100


def en_yakin_node(g, noktalar):
    merkez = g.latlon.mean(axis=0)
    _, i = cKDTree(metreye(g.latlon, merkez)).query(
        metreye(noktalar[["lat", "lon"]], merkez))
    return i


# --------------------------------------------------------------------- çıktı

def cikti_yaz(g, agirlik, yuzdeler, otopark_node, istasyon_node, soket):
    """TODO: asıl uygulamanın girdi formatı belli olunca yazılacak."""
    print("\nÇıktı yazılmadı: asıl uygulamanın girdi formatı henüz belli değil.")


def main():
    p = argparse.ArgumentParser(description="Node ağırlıklarını hesaplar.")
    p.add_argument("--veri", type=Path, default=Path(__file__).parent / "veri")
    for ad, aciklama in ETKENLER.items():
        p.add_argument(f"--{ad}", type=yuzde, metavar="YÜZDE", help=aciklama)
    a = p.parse_args()

    yuzdeler = {ad: getattr(a, ad) for ad in ETKENLER}
    if all(y is None for y in yuzdeler.values()):
        yuzdeler = yuzdeleri_sor()
    elif None in yuzdeler.values():
        p.error("ya dört yüzdeyi de ver ya da hiçbirini verme")
    elif not toplam_100(yuzdeler):
        p.error(f"yüzdelerin toplamı {sum(yuzdeler.values()):g}, 100 olmalı")

    csv = {ad: pd.read_csv(a.veri / f"{ad}.csv")
           for ad in ("nodes", "edges", "otopark", "istasyon", "nufus", "trafo")}

    print("\nGraf")
    g = graf_kur(csv["nodes"], csv["edges"])
    etkenler = etkenleri_hesapla(g, csv["nufus"], csv["trafo"])
    agirlik = agirliklari_hesapla(etkenler, yuzdeler)
    otopark_node = en_yakin_node(g, csv["otopark"])
    istasyon_node = en_yakin_node(g, csv["istasyon"])

    print("\nAdayların değerleri (0-1)    ortanca    en büyük")
    for ad, deger in [*etkenler.items(), ("agirlik", agirlik)]:
        d = deger[otopark_node]
        print(f"  {ad:<24} {np.median(d):>10.3f} {d.max():>11.3f}")
    print(f"  kapsama: %{yuzdeler['kapsama']:g}, asıl uygulamaya aktarılacak")

    cikti_yaz(g, agirlik, yuzdeler, otopark_node, istasyon_node,
              csv["istasyon"]["soket"].to_numpy())


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nİptal edildi.")
