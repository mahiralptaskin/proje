# Şarj istasyonu yerleştirme

Bir şehir haritasında K yeni elektrikli araç şarj istasyonu için en iyi noktaları seçen heuristik.
İlk bölge İzmit merkez. Kod C++23, veri çekme Python. Kullanıcıyla Türkçe konuş.

Tek tek konumlara değil, **konfigürasyonlara** (K istasyonluk kümelere) puan veriyoruz.

## Çalışma şekli

- `algorithm/` altındaki C++ kodunu kullanıcı yazar, istemedikçe değiştirme.
  Python betikleri (`veri_cek.py`, `hazirla.py`, `haritala.py`, `duyarlilik.py`) sende.
- `.gitignore` bilerek yok, ekip her şeyi görsün diye. Ekleme.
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

`hazirla.py` bu CSV'lerden C++ uygulamasının girdisini üretir: `algorithm/izmit.in` ve node id'lerini
otoparklara geri çeviren `algorithm/izmit_adaylar.csv`. Girdi formatı `cikti_yaz()`'da yazılı,
`algorithm/input.hpp` ile aynı kalmalı.

`haritala.py` seçilen node'ları HTML haritada gösterir. `duyarlilik.py` λ ve `hacim` tahminlerini oynatıp
seçilme sıklığını sayar. Modelin, teorinin ve sonuçların tamamı `DOKUMANTASYON.md`'de; model değişirse güncelle.

## Algoritma

`S`, adaylardan (otoparklar) seçilen K istasyon. Mevcut istasyonlar seçilemez, yalnızca ceza etkenidir.

### 1. Hazırlık (`hazirla.py`)

```
1. Yönlü yol grafını kur, L'den uzun edge'leri böl, en büyük SCC'yi tut
2. Her etkenin ham miktarını node'lara yaz (w[v]):
     trafik : her edge'in hacim * km'si, yarısı bir ucuna yarısı diğerine
     nufus  : her piksel en yakın node'a (en fazla s uzakta)
     trafo  : en yakın node'a, trafo sayısı
     ceza   : mevcut istasyonlar en yakın node'a, istasyon ya da soket sayısı
3. Otoparkları en yakın node'a bağla, tekrarları sil
```

"En yakın node" kuş uçuşudur, yalnızca otoyola değen node'lar sayılmaz.

### 2. Puan (`algorithm/`, 0-100 arası)

```
ham_k(i)  = Σ_v w_k[v] * 2^(-d(v,i) / λ_k)                      // d: yol mesafesi, ters grafta Dijkstra
x_k(i)    = ham_k(i) / max_aday ham_k
puan(i)   = Σ_k yuzde_k * x_k(i)                                 // cezada x yerine 1 - x
kapsam(S) = Σ_v w[v] * 2^(-min_{i∈S} d(v,i) / λ)                 // her node bir kez, en yakın istasyonla
F(S)      = ortalama_{i∈S} puan(i) + yuzde_kapsama * kapsam(S) / (tek başına en iyi K adayın kapsam toplamı)
```

Yüzdeleri kullanıcı verir, toplamları 100'dür. Girdi dosyasında ceza yüzdesi negatif yazılır.

### 3. Arama

K = 1 için bütün adaylar denenir (`Solution_k1`). K > 1 için simulated annealing (`SolutionGeneral`):
ilk K adaydan başlar, birini çıkarıp birini koyar, T 3 -> 0.001, gördüğü en iyiyi döndürür. Greedy yok.

## Parametreler (başlangıç tahminleri, `hazirla.py`'nin başında)

| Sembol | Değer | Anlamı |
|---|---|---|
| λ | trafik 200, nufus 350, trafo 200, ceza 350 m | etkinin yarıya indiği mesafe |
| L, s | 100, 300 m | en uzun edge, piksel bağlama sınırı |

Kapsama, seçilen talebin ağırlığını ve λ'sını kullanır. Varsayılan nüfus, `--kapsama-talebi trafik` ile değişir.

`hacim` birimsiz ve uydurma bir ölçektir:
motorway 100, trunk 80, primary 60, secondary 35, tertiary 20, unclassified 10,
residential 5, living_street 3, service 2.

## Kararların sebepleri

- **Trafik neden uzunlukla çarpılıyor?** Uygulama node'ları topluyor. Çarpılmasaydı sonuç, bir yolun
  kaç node'a bölündüğüne bağlı olurdu.
- **Neden 0-1'e getirme node'larda değil adaylarda?** Etkenlerin toplamları çok farklı. Node'larda
  yapılırsa eşit yüzdede bile biri diğerini ezer.
- **Neden kapsama?** Yakın istasyonlar aynı talebi paylaştığı için birbirini zayıflatır. Ayrı bir
  minimum mesafe kısıtı yok.
- **Neden kapsama talebi nüfus, trafik değil?** Nüfus paylaşılır: iki yakın istasyon aynı insanları
  böler. Trafiğin çok olduğu yerde durmak ise her istasyon için ayrı ayrı avantajdır.
- **Neden ceza ayrı bir etken?** Talep yeterince yüksekse mevcut istasyonun yakını da seçilebilsin.
- **Neden ters graf?** İnsanlar istasyona geliyor (v -> i).
- **Kuş uçuşu mesafe tehlikeli:** İzmit Körfezi'nin karşı kıyısı ve bölünmüş yolun karşısı yakın
  görünür. Yalnızca node'a bağlarken kullanılıyor.
- **Park bir puan değil, aday olma şartı.** Otopark kapasitesi ve AC/DC ayrımı bilerek yok.

## Doğrulama

- En büyük SCC, node'ların en az %90'ı olmalı. Edge bölmeden önceki boyut, `veri_cek.py`'nin
  yazdırdığıyla aynı çıkmalı.
- `Σ nufus[v]`, `nufus.csv` toplamından en fazla bağlanamayan pikseller kadar az olmalı.
- 20 aday ve K = 3 ile 1140 konfigürasyonun hepsini dene; SA aynı sonucu bulmalı.
- `calculate_score_fast`, yavaş ama basit `calculate_score` ile aynı sonucu vermeli.
- Artımlı `Δ` yazılırsa her adımda baştan hesaplanan `F` ile karşılaştıran bir debug modu ekle.
- `duyarlilik.py` ile λ ve `hacim` tahminlerini ±%5 (ve ±%20) oynat. Yüzdeleri oynatma, onlar
  kullanıcının tercihi.

## Sona bırakılanlar

- Otoparkı en yakın node yerine gerçek girişlerine bağlamak (`girisler[i]`: poligona değen yollar,
  yaya yolları ve access=private/no hariç). Şimdilik en yakın node.
- Gerçek trafik verisi bulunursa yalnızca `hacim` değişir.
