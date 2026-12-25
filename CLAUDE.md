# Şarj istasyonu yerleştirme

Bir şehir haritasında K yeni elektrikli araç şarj istasyonu için en iyi noktaları seçen heuristik.
İlk bölge İzmit merkez. Kod C++23, veri çekme Python. Kullanıcıyla Türkçe konuş.

Tek tek konumlara değil, **konfigürasyonlara** (K istasyonluk kümelere) puan veriyoruz.

## Çalışma şekli

- Algoritmayı kimin yazacağı kesinleşmedi. `F(S)`, greedy veya SA'yı yazmaya başlamadan önce sor:
  kullanıcı mı yazacak, sen mi, birlikte mi?
- Yardım beklenen yerler: brute force ile heuristiğin karşılaştırılması ve debug.
- Debug'da önce sebebi göster, sonra düzeltmeyi öner. Kullanıcının kodunu baştan yazma.
- Modeli (formüller, kısıtlar) sormadan değiştirme. Parametre değerleri değişebilir.
- Veri çekme, CSV okuma, test ve görselleştirme kodunu sormadan yazabilirsin.

## Veri

`veri_cek.py`, `veri/` klasörüne yazar (`--yaricap 2000` küçük deneme, varsayılan 5000 m):

| Dosya | Sütunlar |
|---|---|
| `nodes.csv` | id,lat,lon (id: 0..N-1) |
| `edges.csv` | from,to,uzunluk,sinif (yönlü, metre) |
| `otopark.csv` | lat,lon (adaylar) |
| `istasyon.csv` | lat,lon,soket (mevcut istasyonlar) |
| `trafo.csv` | lat,lon |
| `nufus.csv` | lat,lon,kisi (WorldPop pikselleri) |

Betik İzmit için gerçek veriyle çalıştırıldı (2026-12-24). Mevcut istasyonlar EPDK listesinden gelir
(yalnızca halka açık olanlar); EPDK alınamazsa OSM'ye düşer ve uyarır, o liste çok eksiktir.
Veri ham gelir: edge bölme, SCC ve node'a bağlama C++ tarafında.

## Algoritma

"istasyon" = adaylar (`0..A-1`, seçilebilir) + mevcutlar (`A..A+B-1`, hep açık).
`S` yalnızca adaylardan oluşur, |S| = K.

### 1. Hazırlık (bir kez, bu sırayla)

```
1. Yönlü yol grafını kur, L'den uzun edge'leri böl
2. En büyük SCC dışındakileri sil
3. hacim[e] = yol sınıfından
4. nufus[v]: her piksel en yakın node'a (motorway hariç, en fazla s uzakta)
5. dugum[i]: her otopark ve mevcut istasyon en yakın node'a

6. hissedilen[v] = max_e( hacim[e] * 2^(-d(e,v) / λ_t) )     // ileri graf, multi-source Dijkstra
7. erisim[i]     = ters grafta dugum[i]'den Dijkstra, R'de dur
                   -> (d, v) listesi, yakından uzağa

8. trafik[i]  = 2^(-((hissedilen[dugum[i]] - μ) / σ)^2)
   altyapi[i] = 2^(-d(i, en yakın trafo, kuş uçuşu) / λ_a)
   kalite[i]  = w_1*trafik[i] + w_2*altyapi[i]                // yalnızca adaylar
```

### 2. Puan

```
F(S):
    kalanN = nufus, kalanC = C, toplam = 0
    S ve mevcutların erisim listelerini mesafeye göre birleştir (heap)
    her (d, v, i):
        t = min(kalanN[v], kalanC[i])
        toplam += t * 2^(-d / λ_n)
        kalanN[v] -= t, kalanC[i] -= t
    return toplam + Σ kalite[i]      // i ∈ S
```

Yakından uzağa atama, gerçek optimum atamanın (min-cost flow) yaklaşık halidir.

### 3. Arama

Greedy ile K istasyon seç, sonra simulated annealing: birini çıkar, birini koy.
`Δ > 0` ise veya `e^(Δ/T)` olasılıkla kabul et, en iyiyi sakla.

## Parametreler (başlangıç tahminleri)

Hepsi tek yerde `constexpr` olsun.

| Sembol | Değer | Anlamı |
|---|---|---|
| λ_t, λ_n, λ_a | 200, 350, 200 m | etkinin yarıya indiği mesafe |
| μ, σ | 30, 17 | ideal trafik; puanı 0.5'e indiren sapma |
| w_1, w_2 | 500, 300 | kişi cinsinden değer |
| C | 7000 (yeni), soket * 1700 (mevcut) | kişi kapasitesi |
| K | 10 | yeni istasyon sayısı |
| T | 500 -> 10 | SA sıcaklığı |
| L, s, R | 100, 300, 2000 m | en uzun edge, piksel bağlama sınırı, erişim sınırı |

`hacim` birimsiz ve uydurma bir ölçektir, μ ve σ da aynı ölçektedir:
motorway 100, trunk 80, primary 60, secondary 35, tertiary 20, unclassified 10,
residential 5, living_street 3, service 2.

## Kararların sebepleri

- **Neden toplam değil `max`?** Bir yolun ardışık edge'lerinden aynı arabalar geçer; toplam onları
  tekrar sayar ve sonucu edge bölme uzunluğuna bağlar.
- **Neden kapasite?** Yakın istasyonlar aynı nüfusu paylaştığı için birbirini zayıflatır, ama çok
  yoğun yerde birden fazla istasyon yine anlamlı kalır. Ayrı bir minimum mesafe kısıtı yok.
- **Neden ters graf?** İnsanlar istasyona geliyor (v -> i).
- **Kuş uçuşu mesafe tehlikeli:** İzmit Körfezi'nin karşı kıyısı ve bölünmüş yolun karşısı yakın
  görünür. Yalnızca trafo mesafesinde ve node'a bağlarken kullanılıyor.
- **Park bir puan değil, aday olma şartı.** Otopark kapasitesi ve AC/DC ayrımı bilerek yok.

## Doğrulama

- En büyük SCC, node'ların en az %90'ı olmalı. Edge bölmeden önceki boyut, `veri_cek.py`'nin
  yazdırdığıyla aynı çıkmalı.
- `Σ nufus[v]`, `nufus.csv` toplamından en fazla bağlanamayan pikseller kadar az olmalı.
- 20 aday ve K = 3 ile 1140 konfigürasyonun hepsini dene; SA aynı sonucu bulmalı.
- Küçük örnekte `F`'nin atamasını gerçek min-cost flow ile karşılaştır, farkı raporla.
- Artımlı `Δ` yazılırsa her adımda baştan hesaplanan `F` ile karşılaştıran bir debug modu ekle.
- Parametreleri biraz oynat: seçilen noktalar tamamen değişiyorsa sonuç güvenilir değildir.

## Sona bırakılanlar

- Otoparkı en yakın node yerine gerçek girişlerine bağlamak (`girisler[i]`: poligona değen yollar,
  yaya yolları ve access=private/no hariç). Şimdilik en yakın node.
- Gerçek trafik verisi bulunursa yalnızca `hacim`, μ ve σ değişir.
