#!/usr/bin/env python3
"""Tahminlerimiz biraz yanlış olsaydı yine aynı istasyonlar mı seçilirdi?

    python duyarlilik.py --trafik 20 --nufus 0 --trafo 5 --ceza 15 --kapsama 60 --k 10
    python duyarlilik.py ... --oran 20 --deneme 100

Her denemede tahminlerimizi rastgele +-%oran oynatır, uygulamayı baştan çalıştırır ve her
otoparkın kaç kez seçildiğini sayar. Oynatılanlar:

    - yarılanma mesafeleri (her etkeninki ayrı ayrı)
    - yol sınıflarının trafik yoğunluğu (her sınıfınki ayrı ayrı)

Kullanıcının verdiği yüzdeler oynatılmaz: onlar tahmin değil, tercihtir.
Koordinatların ortalaması alınmaz, iki iyi yerin ortası kötü bir yer olabilir.
"""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path

import numpy as np

import hazirla as h

YAKIN = 250  # m, kuş uçuşu. Bu kadar yakındaki bir otopark "aynı bölge" sayılır.

# algorithm/test.cpp'ye bağlı kalmamak için kendi giriş noktası.
PROGRAM = """
#include "algorithm.hpp"
#include <iomanip>
int main() {
    auto result = SolutionGeneral(Input());
    std::cout << std::setprecision(10) << result.best.score << "\\n";
    for (int node : result.best.chosen) std::cout << node << " ";
    std::cout << "\\n";
}
"""


def derle(klasor):
    kaynak, program = klasor / "duyarlilik.cpp", klasor / "duyarlilik"
    kaynak.write_text(PROGRAM, encoding="utf-8")
    r = subprocess.run(["g++", "-std=c++23", "-O2", f"-I{h.KOK / 'algorithm'}",
                        str(kaynak), "-o", str(program)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"algorithm/ derlenemedi:\n{r.stderr}")
    return program


def oynat(rng, oran, g, miktar):
    """Tahminlerin rastgele oynatılmış hali: (yarılanma mesafeleri, miktarlar)"""
    carpan = lambda n: rng.uniform(1 - oran, 1 + oran, n)
    yarilanma = {ad: float(m * c)
                 for (ad, m), c in zip(h.YARILANMA.items(), carpan(len(h.YARILANMA)))}
    # Her yol sınıfının hacmi farklı olduğu için hacim, sınıfı belirler.
    siniflar, sinif = np.unique(g.hacim, return_inverse=True)
    hacim = (siniflar * carpan(len(siniflar)))[sinif]
    return yarilanma, {**miktar, "trafik": h.trafik_miktari(replace(g, hacim=hacim))}


def calistir(program, girdi, k):
    """Uygulamayı çalıştırır, girdi dosyasını siler. Döndürür: (puan, seçilen node'lar)"""
    try:
        with open(girdi, encoding="utf-8") as f:
            r = subprocess.run([str(program)], stdin=f, capture_output=True, text=True,
                               preexec_fn=lambda: os.nice(10))
    finally:
        girdi.unlink()
    satirlar = r.stdout.splitlines()
    if r.returncode or len(satirlar) != 2 or len(satirlar[1].split()) != k:
        raise RuntimeError(f"uygulama beklenen çıktıyı vermedi (kod {r.returncode}):\n{r.stderr}")
    return float(satirlar[0]), [int(x) for x in satirlar[1].split()]


def rapor(asil, denemeler, otopark, cikti):
    n = len(denemeler)
    sayi = Counter(node for secilen in denemeler for node in secilen)
    yer = otopark.drop_duplicates("node").set_index("node")[["lat", "lon"]]
    xy = dict(zip(yer.index, h.metreye(yer.to_numpy(), yer.to_numpy().mean(axis=0))))

    def bolgede(node):
        """Kaç denemede bu otopark ya da YAKIN metre içindeki bir başkası seçildi?"""
        return sum(any(np.hypot(*(xy[node] - xy[x])) <= YAKIN for x in secilen)
                   for secilen in denemeler)

    tablo = yer.loc[sorted(sayi.keys() | set(asil), key=lambda x: (-sayi[x], x))].reset_index()
    tablo["asil_secim"] = tablo["node"].isin(asil).astype(int)
    tablo["secilme_yuzdesi"] = [round(100 * sayi[x] / n, 1) for x in tablo["node"]]
    tablo["bolge_yuzdesi"] = [round(100 * bolgede(x) / n, 1) for x in tablo["node"]]
    tablo.to_csv(cikti, index=False, lineterminator="\n")

    print(f"\n{'node':>7} {'lat':>11} {'lon':>11}  asıl  seçilme  {YAKIN} m içinde")
    for s in tablo.itertuples():
        print(f"{s.node:>7} {s.lat:>11.6f} {s.lon:>11.6f}  {'*' if s.asil_secim else ' ':^4}"
              f"  %{s.secilme_yuzdesi:<6g}  %{s.bolge_yuzdesi:g}")
    ortak = np.mean([len(set(asil) & set(s)) for s in denemeler])
    print(f"\nBir denemede asıl seçimin ortalama {ortak:.1f} / {len(asil)} istasyonu korunuyor.")
    print(f"Yazıldı: {cikti}")


def main():
    p = argparse.ArgumentParser(description="Seçimin, tahminlerimize ne kadar duyarlı olduğunu ölçer.")
    h.secenekleri_ekle(p)
    p.add_argument("--oran", type=h.yuzde, default=5.0, help="en fazla oynatma, yüzde (varsayılan: 5)")
    p.add_argument("--deneme", type=h.pozitif, default=40, help="deneme sayısı (varsayılan: 40)")
    p.add_argument("--isci", type=h.pozitif, default=4,
                   help="aynı anda çalışan deneme, her biri ~0,3 GB bellek ister (varsayılan: 4)")
    p.add_argument("--tohum", type=int, default=1, help="oynatmaların rastgelelik tohumu")
    p.add_argument("--cikti", type=Path, default=h.KOK / "duyarlilik.csv")
    a = p.parse_args()
    yuzdeler = h.secenekleri_tamamla(p, a)
    if a.oran >= 100:
        p.error("--oran 100'den küçük olmalı")
    g, adaylar, miktar, otopark = h.yukle(p, a)
    rng = np.random.default_rng(a.tohum)
    # Tahminler sırayla üretilir ki sonuç, denemelerin bitiş sırasına bağlı olmasın.
    tohumlar = rng.integers(2**63, size=a.deneme)

    with tempfile.TemporaryDirectory() as gecici:
        gecici = Path(gecici)
        program = derle(gecici)

        def dene(i):  # 0: tahminler oynatılmadan
            yarilanma, m = (h.YARILANMA, miktar) if i == 0 else oynat(
                np.random.default_rng(tohumlar[i - 1]), a.oran / 100, g, miktar)
            girdi = gecici / f"{i}.in"
            h.cikti_yaz(girdi, g, *h.etkenleri_kur(m, yuzdeler, a.kapsama_talebi, yarilanma),
                        adaylar, a.k)
            return calistir(program, girdi, a.k)

        print(f"\n±%{a.oran:g}, {a.deneme} deneme + 1 asıl çalıştırma, aynı anda {a.isci}")
        sonuc, basla = {}, time.monotonic()
        with ThreadPoolExecutor(a.isci) as havuz:
            isler = {havuz.submit(dene, i): i for i in range(a.deneme + 1)}
            try:
                for is_ in as_completed(isler):
                    sonuc[isler[is_]] = is_.result()
                    gecen = time.monotonic() - basla
                    kalan = gecen / len(sonuc) * (len(isler) - len(sonuc))
                    print(f"  {len(sonuc)}/{len(isler)} bitti, yaklaşık {kalan / 60:.0f} dk kaldı",
                          flush=True)
            except BaseException:
                havuz.shutdown(cancel_futures=True)
                raise

    print(f"\nAsıl seçimin puanı: {sonuc[0][0]:.4f}")
    rapor(sonuc[0][1], [sonuc[i][1] for i in range(1, a.deneme + 1)], otopark, a.cikti)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as hata:
        sys.exit(f"\nHata: {hata}")
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nİptal edildi.")
